"""Pure-stdlib two-sided prediction market vig ranker & Half-Kelly sizing (read-only)."""

from __future__ import annotations

import math
from typing import Any

from arb_radar_oss import COMPLIANCE_META

HALF_KELLY_CAP = 0.25
PLAY_MONEY_VENUES: frozenset[str] = frozenset({"manifold"})


def compute_half_kelly(true_prob: float, cost_price: float, cap: float = HALF_KELLY_CAP) -> dict[str, Any]:
    """Compute binary Kelly & Half-Kelly fraction strictly capped at `<= cap` (default 0.25)."""
    p = float(true_prob)
    c = float(cost_price)
    if not (math.isfinite(p) and math.isfinite(c)) or c <= 0.0 or c >= 1.0 or p <= 0.0 or p >= 1.0:
        return {
            "true_prob": p if math.isfinite(p) else 0.0,
            "cost_price": c if math.isfinite(c) else 0.0,
            "edge": 0.0,
            "full_kelly": 0.0,
            "half_kelly_raw": 0.0,
            "half_kelly_capped": 0.0,
            "was_capped": False,
        }
    edge = p - c
    if edge <= 0.0:
        return {
            "true_prob": round(p, 6),
            "cost_price": round(c, 6),
            "edge": round(edge, 6),
            "full_kelly": 0.0,
            "half_kelly_raw": 0.0,
            "half_kelly_capped": 0.0,
            "was_capped": False,
        }
    full = edge / (1.0 - c)
    half_raw = 0.5 * full
    capped = min(half_raw, float(cap))
    return {
        "true_prob": round(p, 6),
        "cost_price": round(c, 6),
        "edge": round(edge, 6),
        "full_kelly": round(full, 6),
        "half_kelly_raw": round(half_raw, 6),
        "half_kelly_capped": round(capped, 6),
        "was_capped": half_raw > float(cap),
    }


def compute_two_sided_vig(yes_ask: float, no_ask: float, yes_bid: float | None = None) -> dict[str, float]:
    """Compute exact two-sided overround/vig and bid-ask spread in basis points (bps)."""
    ya = float(yes_ask)
    na = float(no_ask)
    if not (0.0 < ya < 1.0 and 0.0 < na < 1.0):
        raise ValueError("yes_ask and no_ask must lie strictly inside (0, 1)")
    sum_asks = ya + na
    vig_bps = (sum_asks - 1.0) * 10000.0
    if yes_bid is not None:
        yb = float(yes_bid)
        if not (0.0 <= yb <= ya):
            raise ValueError("yes_bid must satisfy 0 <= yes_bid <= yes_ask")
        spread_bps = (ya - yb) * 10000.0
    else:
        implied_bid = max(0.0, 1.0 - na)
        spread_bps = max(0.0, (ya - implied_bid) * 10000.0)
    return {
        "sum_asks": round(sum_asks, 8),
        "vig_bps": round(vig_bps, 4),
        "spread_bps": round(spread_bps, 4),
    }


def rank_real_money_vig(
    markets: list[dict[str, Any]],
    max_vig_bps: float = 150.0,
    min_maker_spread_bps: float = 300.0,
    limit: int = 15,
) -> dict[str, Any]:
    """Rank active two-sided real-money markets, strictly excluding play-money venues."""
    tight_candidates: list[dict[str, Any]] = []
    maker_candidates: list[dict[str, Any]] = []
    excluded_play_money = 0

    for m in markets:
        venue = str(m.get("venue") or "").strip().lower()
        if venue in PLAY_MONEY_VENUES or bool(m.get("is_play_money")):
            excluded_play_money += 1
            continue
        try:
            metrics = compute_two_sided_vig(
                yes_ask=float(m["yes_ask"]),
                no_ask=float(m["no_ask"]),
                yes_bid=float(m["yes_bid"]) if m.get("yes_bid") is not None else None,
            )
        except (KeyError, TypeError, ValueError):
            continue

        row = {
            "market_id": str(m.get("market_id") or ""),
            "venue": venue or "unknown",
            "question": str(m.get("question") or ""),
            "liquidity_usd": float(m.get("liquidity_usd") or 0.0),
            **metrics,
        }
        if 0.0 <= row["vig_bps"] <= float(max_vig_bps):
            tight_candidates.append(row)
        if row["spread_bps"] >= float(min_maker_spread_bps):
            maker_candidates.append(row)

    tight_candidates.sort(key=lambda r: (r["vig_bps"], -r["liquidity_usd"], r["market_id"]))
    maker_candidates.sort(key=lambda r: (-r["spread_bps"], -r["liquidity_usd"], r["market_id"]))

    return {
        **COMPLIANCE_META,
        "summary": {
            "markets_input": len(markets),
            "excluded_play_money": excluded_play_money,
            "tight_vig_count": len(tight_candidates),
            "wide_maker_count": len(maker_candidates),
        },
        "tightest_vig": tight_candidates[: max(1, int(limit))],
        "widest_maker": maker_candidates[: max(1, int(limit))],
    }
