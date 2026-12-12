#!/usr/bin/env python3
"""Pure-stdlib CLI for arb-radar-oss (v1.0.0, read-only)."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from arb_radar_oss import COMPLIANCE_META, __version__
from arb_radar_oss.capital_allocator import allocate_seed_capital
from arb_radar_oss.cross_venue_guard import guard_cross_venue_pair
from arb_radar_oss.hardware_flip import REFERENCE_SKUS, build_hardware_deal_ticket
from arb_radar_oss.mcp_server import main as run_mcp_server
from arb_radar_oss.vig_ranker import compute_half_kelly, rank_real_money_vig


def run_self_test() -> dict[str, Any]:
    """Run fast deterministic mathematical oracle verification offline."""
    hk = compute_half_kelly(0.90, 0.50)
    assert hk["half_kelly_capped"] == 0.25 and hk["was_capped"] is True

    vig = rank_real_money_vig([
        {"market_id": "pm-1", "venue": "polymarket", "question": "A", "yes_ask": 0.505, "no_ask": 0.500, "liquidity_usd": 100000},
        {"market_id": "mn-1", "venue": "manifold", "question": "B", "yes_ask": 0.501, "no_ask": 0.501, "liquidity_usd": 50000},
    ])
    assert vig["summary"]["excluded_play_money"] == 1
    assert vig["summary"]["tight_vig_count"] == 1

    alloc = allocate_seed_capital(5000.0)
    assert alloc["buckets"]["sum_error_cny"] == 0.0

    guard = guard_cross_venue_pair("manifold", 0.40, "polymarket", 0.50)
    assert guard["classification"] == "PLAY_MONEY_BENCHMARK_ONLY"
    assert guard["is_cash_arb_eligible"] is False

    for sku in REFERENCE_SKUS:
        t = build_hardware_deal_ticket(sku["sku_id"])
        lad = t["counter_offer_ladder"]
        assert lad["opening_offer_cny"] < lad["target_offer_cny"] < lad["walk_away_ceiling_cny"] < t["expected_resale_cny"]
        for rk in ("opening", "target", "walk_away_ceiling"):
            assert lad["rungs"][rk]["identity_error_cny"] == 0.0

    return {
        **COMPLIANCE_META,
        "package": "arb-radar-oss",
        "version": __version__,
        "self_test": "PASS",
        "reference_skus_verified": len(REFERENCE_SKUS),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="arb-radar-oss", description="Read-only pure-stdlib spread & pricing CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("self-test", help="Run offline deterministic mathematical self-test")

    p_flip = sub.add_parser("score-flip", help="Build CN hardware deal ticket & optional ask-price verdict")
    p_flip.add_argument("--sku", required=True)
    p_flip.add_argument("--ask", type=float, default=None)
    p_flip.add_argument("--resale", type=float, default=None)

    p_alloc = sub.add_parser("allocate", help="Compute 4-bucket conserved CNY seed-capital plan")
    p_alloc.add_argument("--budget", type=float, required=True)

    p_guard = sub.add_parser("guard-pair", help="Guard a cross-venue YES_A + NO_B pair")
    p_guard.add_argument("--venue-a", required=True)
    p_guard.add_argument("--yes-a", type=float, required=True)
    p_guard.add_argument("--venue-b", required=True)
    p_guard.add_argument("--no-b", type=float, required=True)
    p_guard.add_argument("--augmented", action="store_true")

    sub.add_parser("mcp-serve", help="Run stdio JSON-RPC 2.0 MCP server (5 read-only tools)")

    args = parser.parse_args(argv)
    if args.cmd == "mcp-serve":
        return run_mcp_server()
    if args.cmd == "self-test":
        out = run_self_test()
    elif args.cmd == "score-flip":
        out = build_hardware_deal_ticket(args.sku, ask_price_cny=args.ask, expected_resale_cny=args.resale)
    elif args.cmd == "allocate":
        out = allocate_seed_capital(args.budget)
    elif args.cmd == "guard-pair":
        out = guard_cross_venue_pair(
            venue_a=args.venue_a,
            yes_a=args.yes_a,
            venue_b=args.venue_b,
            no_b=args.no_b,
            neg_risk_augmented=bool(args.augmented),
        )
    else:
        return 2

    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
