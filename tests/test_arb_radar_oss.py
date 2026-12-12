"""Standalone isolated test suite for arb-radar-oss v1.1.0 (MIT, pure stdlib, 8/8 MCP)."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

OSS_ROOT = Path(__file__).resolve().parent.parent
if str(OSS_ROOT) not in sys.path:
    sys.path.insert(0, str(OSS_ROOT))

from arb_radar_oss import COMPLIANCE_META, __version__  # noqa: E402
from arb_radar_oss.capital_allocator import (  # noqa: E402
    QUARTER_KELLY_CAP,
    allocate_seed_capital,
    compute_quarter_kelly,
)
from arb_radar_oss.cross_venue_guard import guard_cross_venue_pair  # noqa: E402
from arb_radar_oss.exposure_guard import compute_hhi_and_neff, guard_portfolio_exposure  # noqa: E402
from arb_radar_oss.hardware_flip import (  # noqa: E402
    MIN_NET_PROFIT_CNY,
    REFERENCE_SKUS,
    build_hardware_deal_ticket,
    compute_rung_economics,
)
from arb_radar_oss.maker_taker_frontier import (  # noqa: E402
    analyze_maker_taker_market,
    compute_binary_ev_and_kelly_growth,
)
from arb_radar_oss.velocity_sim import simulate_hardware_velocity  # noqa: E402
from arb_radar_oss.vig_ranker import (  # noqa: E402
    HALF_KELLY_CAP,
    compute_half_kelly,
    compute_two_sided_vig,
    rank_real_money_vig,
)


def test_oss_pure_stdlib_ast_all_10_modules_zero_parent_leaks() -> None:
    """ALL 10/10 modules in arb_radar_oss/ must be pure stdlib with 0 parent leaks & 0 exec/wallet/POST."""
    stdlib = set(sys.stdlib_module_names)
    pkg_dir = OSS_ROOT / "arb_radar_oss"
    py_files = sorted(pkg_dir.glob("*.py"))
    assert len(py_files) == 10, f"Expected exact 10 OSS modules, got {len(py_files)}"

    violations: list[str] = []
    for py_file in py_files:
        src = py_file.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top not in stdlib and top != "arb_radar_oss":
                        violations.append(f"{py_file.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level > 0:
                    continue
                if node.module:
                    top = node.module.split(".")[0]
                    if top not in stdlib and top != "arb_radar_oss":
                        violations.append(f"{py_file.name}: from {node.module}")
        assert 'method="POST"' not in src and "method='POST'" not in src
        assert "private_key" not in src.lower()
        assert "c:\\001" not in src.lower() and "revenue-engine" not in src.lower()

    assert not violations, f"Non-stdlib or leaked imports: {violations}"
    assert __version__ == "1.1.0"
    assert COMPLIANCE_META["read_only"] is True
    assert COMPLIANCE_META["auto_trade_enabled"] is False
    assert COMPLIANCE_META["spend_cap_usd"] == 0.0


def test_oss_vig_ranker_and_half_kelly_oracles_exact() -> None:
    """Exact vig/spread bps oracles, Half-Kelly <= 0.25 cap, and strict play-money exclusion."""
    v = compute_two_sided_vig(yes_ask=0.51, no_ask=0.50, yes_bid=0.495)
    assert abs(v["sum_asks"] - 1.01) < 1e-12
    assert abs(v["vig_bps"] - 100.0) < 1e-9
    assert abs(v["spread_bps"] - 150.0) < 1e-9

    hk_mid = compute_half_kelly(0.60, 0.40)
    assert abs(hk_mid["full_kelly"] - round(1.0 / 3.0, 6)) < 1e-9
    assert abs(hk_mid["half_kelly_capped"] - round(1.0 / 6.0, 6)) < 1e-9
    assert hk_mid["was_capped"] is False

    hk_cap = compute_half_kelly(0.95, 0.50)
    assert hk_cap["half_kelly_capped"] == HALF_KELLY_CAP and hk_cap["was_capped"] is True

    ranked = rank_real_money_vig([
        {"market_id": "m-poly", "venue": "polymarket", "question": "Event A", "yes_ask": 0.504, "no_ask": 0.500, "liquidity_usd": 200000},
        {"market_id": "m-kalshi", "venue": "kalshi", "question": "Event B", "yes_ask": 0.55, "no_ask": 0.50, "liquidity_usd": 50000},
        {"market_id": "m-mani", "venue": "manifold", "question": "Play Money", "yes_ask": 0.501, "no_ask": 0.500, "liquidity_usd": 999999},
    ])
    assert ranked["summary"]["excluded_play_money"] == 1
    assert ranked["summary"]["tight_vig_count"] == 1
    assert ranked["tightest_vig"][0]["market_id"] == "m-poly"


def test_oss_capital_allocator_conservation_and_cross_venue_locks() -> None:
    """Exact 4-bucket integer-cent conservation (err == 0.0) and UMA/CFTC/Manifold risk locks."""
    qk = compute_quarter_kelly(0.90, 0.50)
    assert qk["quarter_kelly_capped"] == QUARTER_KELLY_CAP and qk["was_capped"] is True

    for budget in (500.0, 1999.0, 2000.0, 3333.33, 5000.0, 10000.0):
        plan = allocate_seed_capital(budget)
        b = plan["buckets"]
        assert b["sum_error_cny"] == 0.0
        total = b["hardware_cny"] + b["ad_test_cny"] + b["prediction_reserve_cny"] + b["cash_buffer_cny"]
        assert abs(total - plan["budget_cny"]) < 1e-9
        if budget < 2000.0:
            assert b["prediction_reserve_cny"] == 0.0

    g_mani = guard_cross_venue_pair("manifold", 0.40, "polymarket", 0.50)
    assert g_mani["classification"] == "PLAY_MONEY_BENCHMARK_ONLY" and g_mani["is_cash_arb_eligible"] is False
    g_real = guard_cross_venue_pair("polymarket", 0.44, "kalshi", 0.51, fee_a=0.005, fee_b=0.005)
    assert abs(g_real["net_edge"] - 0.04) < 1e-9 and g_real["is_cash_arb_eligible"] is True


def test_oss_hardware_flip_integer_cent_and_cli_self_test() -> None:
    """Exact integer-cent hardware ladder oracles + CLI self-test (rc=0, stderr='')."""
    assert len(REFERENCE_SKUS) == 15
    for sku in REFERENCE_SKUS:
        t = build_hardware_deal_ticket(sku["sku_id"])
        lad = t["counter_offer_ladder"]
        assert lad["opening_offer_cny"] < lad["target_offer_cny"] < lad["walk_away_ceiling_cny"] < t["expected_resale_cny"]
        for rk in ("opening", "target", "walk_away_ceiling"):
            assert lad["rungs"][rk]["identity_error_cny"] == 0.0
        assert lad["rungs"]["walk_away_ceiling"]["net_profit_cny"] >= MIN_NET_PROFIT_CNY

    mac_base = build_hardware_deal_ticket("mac_mini_m4_16_256")
    ceil = mac_base["counter_offer_ladder"]["walk_away_ceiling_cny"]
    assert build_hardware_deal_ticket("mac_mini_m4_16_256", ask_price_cny=ceil + 1.0)["verdict"] == "PASS_OR_HAGGLE"
    assert compute_rung_economics(2999.0, 3650.0)["identity_error_cny"] == 0.0

    cli_proc = subprocess.run(
        [sys.executable, "-m", "arb_radar_oss.cli", "self-test"],
        cwd=str(OSS_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert cli_proc.returncode == 0 and cli_proc.stderr == ""
    out = json.loads(cli_proc.stdout)
    assert out["self_test"] == "PASS" and out["version"] == "1.1.0" and out["mcp_tools_count"] == 8


def test_oss_v110_exposure_guard_exact_oracles() -> None:
    """Exact HHI=0.25/N_eff=4.0 and 5-in-1 15% auto-haircut oracles in arb_radar_oss.exposure_guard."""
    hhi, n_eff = compute_hhi_and_neff([0.25, 0.25, 0.25, 0.25])
    assert abs(hhi - 0.25) < 1e-12 and abs(n_eff - 4.0) < 1e-12

    five_fed = [{"venue": "polymarket", "title": f"Fed rate cut #{i}"} for i in range(5)]
    five_fed.append({"venue": "manifold", "is_play_money": True, "title": "Fed play money"})
    res = guard_portfolio_exposure(five_fed, budget_cny=10000.0, prediction_reserve_cny=1000.0)
    assert res["summary"]["real_money_tickets_evaluated"] == 5
    assert res["summary"]["skipped_traps"] == 1
    assert res["summary"]["cluster_haircut_applied"] is True
    assert res["summary"]["cluster_cap_breaches_after"] == 0
    assert res["summary"]["worst_case_correlated_cluster_loss_cny"] == 150.0
    assert res["summary"]["worst_case_correlated_cluster_loss_pct"] <= 15.0 + 1e-12


def test_oss_v110_maker_taker_and_velocity_sim_oracles() -> None:
    """Exact 0.0/70.0 bps Maker vs Taker oracles + zero-leverage 500 CNY lock & monotonic velocity sim."""
    z = analyze_maker_taker_market(bid=0.50, ask=0.50, venue="polymarket", taker_fee_bps=0.0, maker_fee_bps=0.0)
    assert abs(z["taker_breakeven_edge_bps"] - 0.0) < 1e-12
    assert abs(compute_binary_ev_and_kelly_growth(0.50, 0.50)["kelly_log_growth"] - 0.0) < 1e-12

    m100 = analyze_maker_taker_market(bid=0.495, ask=0.505, venue="polymarket", taker_fee_bps=20.0, maker_fee_bps=0.0)
    assert abs(m100["taker_breakeven_edge_bps"] - 70.0) < 1e-12
    assert compute_binary_ev_and_kelly_growth(0.505, 0.507)["quarter_kelly_f"] == 0.0

    v500 = simulate_hardware_velocity(500.0, "BASE_CASE")
    assert v500["affordable_sku_count"] == 0 and v500["expected_net_profit_30d_cny"] == 0.0 and v500["identity_error_cny"] == 0.0

    vb = simulate_hardware_velocity(5000.0, "BASE_CASE")
    vc = simulate_hardware_velocity(5000.0, "CONSERVATIVE_FRICTION")
    vs = simulate_hardware_velocity(5000.0, "STRESS_REJECT")
    for r in (vb, vc, vs):
        assert r["identity_error_cny"] == 0.0
        assert abs((r["expected_gross_profit_cny"] - r["expected_friction_drag_cny"]) - r["expected_net_profit_30d_cny"]) < 1e-9
    assert vb["expected_net_profit_30d_cny"] > vc["expected_net_profit_30d_cny"] > vs["expected_net_profit_30d_cny"]


def test_oss_v110_stdio_mcp_server_exact_8_of_8_tools_warm_under_5ms() -> None:
    """Live stdio JSON-RPC 2.0 MCP server subprocess: exact 8/8 tools, warm < 5 ms, rc=0, stderr=''."""
    proc = subprocess.Popen(
        [sys.executable, "-m", "arb_radar_oss.mcp_server"],
        cwd=str(OSS_ROOT),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert proc.stdin is not None and proc.stdout is not None and proc.stderr is not None

    def send_recv(payload: dict) -> tuple[dict, float]:
        t0 = time.perf_counter()
        proc.stdin.write(json.dumps(payload) + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert line, "EOF from arb-radar-oss-mcp"
        return json.loads(line), elapsed_ms

    try:
        r_init, _ = send_recv({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert r_init["result"]["serverInfo"]["name"] == "arb-radar-oss-mcp"
        assert r_init["result"]["serverInfo"]["version"] == "1.1.0"

        r_list, _ = send_recv({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = [t["name"] for t in r_list["result"]["tools"]]
        assert len(names) == 8
        assert names == [
            "rank_prediction_vig",
            "allocate_seed_capital",
            "guard_cross_venue_pair",
            "score_hardware_flip",
            "get_hardware_deal_ticket",
            "guard_portfolio_exposure",
            "analyze_maker_taker_frontier",
            "simulate_hardware_velocity",
        ]

        # Warm-up
        send_recv({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "simulate_hardware_velocity", "arguments": {"budget_cny": 5000, "scenario": "BASE_CASE"}},
        })
        # Timed warm calls on all 3 new v1.1.0 tools
        r6, ms6 = send_recv({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "guard_portfolio_exposure", "arguments": {"alerts": [{"venue": "polymarket", "title": "Fed cut"}], "budget_cny": 5000}},
        })
        r7, ms7 = send_recv({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "analyze_maker_taker_frontier", "arguments": {"bid": 0.495, "ask": 0.505, "venue": "polymarket", "taker_fee_bps": 20.0, "maker_fee_bps": 0.0}},
        })
        r8, ms8 = send_recv({
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "simulate_hardware_velocity", "arguments": {"budget_cny": 5000, "scenario": "CONSERVATIVE_FRICTION"}},
        })
        assert r6["result"]["isError"] is False and r6["result"]["structuredContent"]["summary"]["cluster_cap_breaches_after"] == 0
        assert r7["result"]["isError"] is False and abs(r7["result"]["structuredContent"]["taker_breakeven_edge_bps"] - 70.0) < 1e-12
        assert r8["result"]["isError"] is False and r8["result"]["structuredContent"]["identity_error_cny"] == 0.0
        assert max(ms6, ms7, ms8) < 5.0, f"OSS MCP warm latency >= 5ms: {(ms6, ms7, ms8)}"

        proc.stdin.close()
        err = proc.stderr.read()
        rc = proc.wait(timeout=5)
        assert rc == 0 and err == ""
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=3)
