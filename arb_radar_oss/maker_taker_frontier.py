"""Pure-stdlib Maker vs Taker breakeven edge & Kelly log-growth analyzer for arb-radar-oss (MIT v1.1.0)."""

from __future__ import annotations

import math
from typing import Any

from arb_radar_oss import COMPLIANCE_META

QUARTER_KELLY_CAP = 0.05
MAKER_TICK_IMPROVEMENT = 0.005
VENUE_FEES_BPS: dict[str, dict[str, float]] = {
    "polymarket": {"taker_fee_bps": 15.0, "maker_fee_bps": 0.0},
    "kalshi": {"taker_fee_bps": 70.0, "maker_fee_bps": 17.5},
}


def compute_binary_ev_and_kelly_growth(p_true: float, cost: float, max_cap: float = QUARTER_KELLY_CAP) -> dict[str, float]:
    p = float(p_true)
    c = float(cost)
    if not (math.isfinite(p) and math.isfinite(c)) or c <= 0.0 or c >= 1.0 or p <= 0.0 or p >= 1.0:
        return {"ev_abs": 0.0, "ev_per_dollar": 0.0, "quarter_kelly_f": 0.0, "kelly_log_growth": 0.0, "kelly_log_growth_bps": 0.0}
    ev_abs = p - c
    ev_per_dollar = ev_abs / c
    if ev_abs <= 0.0:
        return {"ev_abs": ev_abs, "ev_per_dollar": ev_per_dollar, "quarter_kelly_f": 0.0, "kelly_log_growth": 0.0, "kelly_log_growth_bps": 0.0}
    qk_f = min(float(max_cap), 0.25 * (ev_abs / (1.0 - c)))
    r_win = (1.0 - c) / c
    log_g = p * math.log(1.0 + qk_f * r_win) + (1.0 - p) * math.log(1.0 - qk_f)
    return {
        "ev_abs": ev_abs,
        "ev_per_dollar": ev_per_dollar,
        "quarter_kelly_f": qk_f,
        "kelly_log_growth": log_g,
        "kelly_log_growth_bps": log_g * 10000.0,
    }


def analyze_maker_taker_market(
    bid: float,
    ask: float,
    venue: str = "polymarket",
    assumed_edge_bps: float = 250.0,
    taker_fee_bps: float | None = None,
    maker_fee_bps: float | None = None,
) -> dict[str, Any]:
    """Compute exact Taker vs Passive Maker breakeven edge (bps) and 5%-capped Quarter-Kelly log-growth."""
    b = float(bid)
    a = float(ask)
    if not (0.0 < b <= a < 1.0):
        raise ValueError("bid and ask must satisfy 0 < bid <= ask < 1")
    v = str(venue or "polymarket").strip().lower()
    if v == "manifold":
        raise ValueError("Play-money venue 'manifold' excluded from real-money execution frontier")
    sched = VENUE_FEES_BPS.get(v, {"taker_fee_bps": 20.0, "maker_fee_bps": 0.0})
    t_fee = float(sched["taker_fee_bps"]) if taker_fee_bps is None else max(0.0, float(taker_fee_bps))
    m_fee = float(sched["maker_fee_bps"]) if maker_fee_bps is None else max(0.0, float(maker_fee_bps))

    mid = 0.5 * (b + a)
    taker_cost = a + t_fee / 10000.0
    maker_cost = min(a, b + MAKER_TICK_IMPROVEMENT) + m_fee / 10000.0
    taker_be_bps = (taker_cost - mid) * 10000.0
    maker_be_bps = (maker_cost - mid) * 10000.0

    p_true = min(0.995, mid + float(assumed_edge_bps) / 10000.0)
    t_ev = compute_binary_ev_and_kelly_growth(p_true, taker_cost)
    m_ev = compute_binary_ev_and_kelly_growth(p_true, maker_cost)
    verdict = "TAKER_OR_MAKER_VIABLE" if t_ev["ev_abs"] > 0.0 else ("MAKER_ONLY_VIABLE" if m_ev["ev_abs"] > 0.0 else "NEGATIVE_EV_SKIP")

    return {
        **COMPLIANCE_META,
        "venue": v,
        "yes_bid": round(b, 6),
        "yes_ask": round(a, 6),
        "mid_price": round(mid, 6),
        "taker_cost": round(taker_cost, 6),
        "maker_cost": round(maker_cost, 6),
        "taker_breakeven_edge_bps": round(taker_be_bps, 6),
        "maker_breakeven_edge_bps": round(maker_be_bps, 6),
        "maker_advantage_bps": round(taker_be_bps - maker_be_bps, 6),
        "assumed_edge_bps": float(assumed_edge_bps),
        "taker_qk_f": round(t_ev["quarter_kelly_f"], 6),
        "maker_qk_f": round(m_ev["quarter_kelly_f"], 6),
        "taker_log_growth_bps": round(t_ev["kelly_log_growth_bps"], 4),
        "maker_log_growth_bps": round(m_ev["kelly_log_growth_bps"], 4),
        "execution_verdict": verdict,
    }
