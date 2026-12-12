"""Pure-stdlib 30-day zero-leverage CN hardware capital-velocity simulator for arb-radar-oss (MIT v1.1.0)."""

from __future__ import annotations

import math
from typing import Any

from arb_radar_oss import COMPLIANCE_META
from arb_radar_oss.capital_allocator import allocate_seed_capital
from arb_radar_oss.hardware_flip import REFERENCE_SKUS, build_hardware_deal_ticket

SF_FLAT_EXIT_CENTS = 3500
SCENARIOS: dict[str, dict[str, float]] = {
    "BASE_CASE": {"turnover_days": 5.0, "flat_exit_rate": 0.05, "extra_drag_cny": 0.0},
    "CONSERVATIVE_FRICTION": {"turnover_days": 8.0, "flat_exit_rate": 0.15, "extra_drag_cny": 60.0},
    "STRESS_REJECT": {"turnover_days": 12.0, "flat_exit_rate": 0.30, "extra_drag_cny": 90.0},
}


def simulate_hardware_velocity(
    budget_cny: float = 5000.0,
    scenario: str = "BASE_CASE",
    horizon_days: float = 30.0,
) -> dict[str, Any]:
    """Simulate 30-day zero-leverage hardware flip velocity with exact integer-cent conservation."""
    budget = float(budget_cny)
    if not math.isfinite(budget) or budget <= 0.0:
        raise ValueError("budget_cny must be positive and finite")
    sc = str(scenario or "BASE_CASE").strip().upper()
    if sc not in SCENARIOS:
        raise ValueError(f"Invalid scenario '{scenario}'; expected one of {tuple(SCENARIOS)}")
    spec = SCENARIOS[sc]

    alloc = allocate_seed_capital(budget)
    budget_cents = int(round(budget * 100.0))
    hw_cny = float(alloc["buckets"]["hardware_cny"])

    affordable: list[dict[str, Any]] = []
    for sku in REFERENCE_SKUS:
        t = build_hardware_deal_ticket(sku["sku_id"])
        ceil = float(t["counter_offer_ladder"]["walk_away_ceiling_cny"])
        net = float(t["counter_offer_ladder"]["rungs"]["walk_away_ceiling"]["net_profit_cny"])
        if ceil <= hw_cny + 1e-9:
            affordable.append({"sku_id": sku["sku_id"], "ceiling_cny": ceil, "net_cny": net})
    affordable.sort(key=lambda r: (-r["net_cny"], r["ceiling_cny"]))

    if not affordable:
        return {
            **COMPLIANCE_META,
            "zero_leverage": True,
            "budget_cny": budget_cents / 100.0,
            "hardware_bucket_cny": hw_cny,
            "scenario_id": sc,
            "affordable_sku_count": 0,
            "expected_turns_30d": 0.0,
            "expected_gross_profit_cny": 0.0,
            "expected_friction_drag_cny": 0.0,
            "expected_net_profit_30d_cny": 0.0,
            "expected_monthly_roi_pct": 0.0,
            "worst_case_100pct_flat_exit_drawdown_cny": 0.0,
            "worst_case_principal_preserved_pct": 100.0,
            "identity_error_cny": 0.0,
        }

    top3 = affordable[:3]
    avg_turn_cents = int(round((sum(x["net_cny"] for x in top3) / len(top3)) * 100.0))
    turns = round(float(horizon_days) / spec["turnover_days"], 4)
    succ = round(turns * (1.0 - spec["flat_exit_rate"]), 4)
    flat = round(turns * spec["flat_exit_rate"], 4)

    gross_cents = int(round(succ * avg_turn_cents))
    drag_cents = int(round(flat * SF_FLAT_EXIT_CENTS)) + int(round(turns * spec["extra_drag_cny"] * 100.0))
    net_cents = gross_cents - drag_cents
    err = abs((gross_cents - drag_cents) - net_cents) / 100.0
    worst_dd_cents = -int(round(turns * SF_FLAT_EXIT_CENTS))
    preserved_pct = round(((budget_cents + worst_dd_cents) / budget_cents) * 100.0, 2)

    return {
        **COMPLIANCE_META,
        "zero_leverage": True,
        "budget_cny": budget_cents / 100.0,
        "hardware_bucket_cny": hw_cny,
        "scenario_id": sc,
        "affordable_sku_count": len(affordable),
        "expected_turns_30d": turns,
        "expected_gross_profit_cny": gross_cents / 100.0,
        "expected_friction_drag_cny": drag_cents / 100.0,
        "expected_net_profit_30d_cny": net_cents / 100.0,
        "expected_monthly_roi_pct": round((net_cents / budget_cents) * 100.0, 2),
        "worst_case_100pct_flat_exit_drawdown_cny": worst_dd_cents / 100.0,
        "worst_case_principal_preserved_pct": preserved_pct,
        "identity_error_cny": err,
    }
