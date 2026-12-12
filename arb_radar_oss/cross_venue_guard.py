"""Pure-stdlib cross-venue YES_A + NO_B guard with UMA/CFTC/Manifold resolution locks."""

from __future__ import annotations

import math
from typing import Any

from arb_radar_oss import COMPLIANCE_META
from arb_radar_oss.vig_ranker import compute_half_kelly

PLAY_MONEY_VENUES: frozenset[str] = frozenset({"manifold"})
ORACLE_SETTLEMENT_MAP: dict[str, str] = {
    "polymarket": "UMA_OPTIMISTIC_ORACLE_POLYGON_USDC",
    "kalshi": "CFTC_REGULATED_US_USD",
    "manifold": "PLAY_MONEY_MANA_CREATOR_RESOLVED",
}


def guard_cross_venue_pair(
    venue_a: str,
    yes_a: float,
    venue_b: str,
    no_b: float,
    fee_a: float = 0.0,
    fee_b: float = 0.0,
    neg_risk_augmented: bool = False,
) -> dict[str, Any]:
    """Evaluate a cross-venue YES_A + NO_B pair with strict settlement & play-money locks."""
    va = str(venue_a).strip().lower()
    vb = str(venue_b).strip().lower()
    ya = float(yes_a)
    nb = float(no_b)
    fa = max(0.0, float(fee_a))
    fb = max(0.0, float(fee_b))
    if not (0.0 < ya < 1.0 and 0.0 < nb < 1.0):
        raise ValueError("yes_a and no_b must lie strictly inside (0, 1)")

    combined_cost = ya + nb
    gross_edge = 1.0 - combined_cost
    net_edge = gross_edge - fa - fb
    net_roi_pct = (net_edge / combined_cost) * 100.0 if combined_cost > 0 else 0.0

    flags: list[str] = []
    has_play_money = (va in PLAY_MONEY_VENUES) or (vb in PLAY_MONEY_VENUES)
    if has_play_money:
        flags.append("PLAY_MONEY_VENUE_EXCLUDED")
    if neg_risk_augmented:
        flags.append("NEGRISK_AUGMENTED_UNLISTED_OUTCOME_RISK")
    oracle_a = ORACLE_SETTLEMENT_MAP.get(va, "UNKNOWN_ORACLE")
    oracle_b = ORACLE_SETTLEMENT_MAP.get(vb, "UNKNOWN_ORACLE")
    if va != vb and oracle_a != oracle_b and not has_play_money:
        flags.append("RESOLUTION_ORACLE_MISMATCH_RISK")

    if has_play_money:
        classification = "PLAY_MONEY_BENCHMARK_ONLY"
        is_cash_arb_eligible = False
    elif neg_risk_augmented:
        classification = "HIGH_RISK_NEGRISK_AUGMENTED"
        is_cash_arb_eligible = False
    elif net_edge > 0.0:
        classification = "REAL_MONEY_PAPER_ARB_WITH_ORACLE_CHECK"
        is_cash_arb_eligible = True
    else:
        classification = "NO_POSITIVE_NET_SPREAD"
        is_cash_arb_eligible = False

    hk = compute_half_kelly(true_prob=min(0.999, 1.0 - fa - fb), cost_price=min(0.999, combined_cost)) if (
        is_cash_arb_eligible and math.isfinite(combined_cost) and combined_cost < 1.0
    ) else {"half_kelly_capped": 0.0}

    return {
        **COMPLIANCE_META,
        "venue_a": va,
        "venue_b": vb,
        "oracle_a": oracle_a,
        "oracle_b": oracle_b,
        "yes_a": round(ya, 6),
        "no_b": round(nb, 6),
        "combined_cost": round(combined_cost, 6),
        "gross_edge": round(gross_edge, 6),
        "net_edge": round(net_edge, 6),
        "net_roi_pct": round(net_roi_pct, 4),
        "half_kelly_fraction": float(hk["half_kelly_capped"]),
        "is_cash_arb_eligible": is_cash_arb_eligible,
        "classification": classification,
        "risk_flags": flags,
    }
