"""Pure-stdlib Quarter-Kelly sizing & exact 4-bucket seed-capital allocator (read-only)."""

from __future__ import annotations

import math
from typing import Any

from arb_radar_oss import COMPLIANCE_META

QUARTER_KELLY_CAP = 0.05
PREDICTION_UNLOCK_BUDGET_CNY = 2000.0
AD_TEST_MAX_RATIO = 0.10
AD_TEST_HARD_CAP_CNY = 200.0


def compute_quarter_kelly(true_prob: float, cost_price: float, cap: float = QUARTER_KELLY_CAP) -> dict[str, Any]:
    """Compute Quarter-Kelly binary stake fraction strictly capped at `<= 0.05`."""
    p = float(true_prob)
    c = float(cost_price)
    if not (math.isfinite(p) and math.isfinite(c)) or c <= 0.0 or c >= 1.0 or p <= 0.0 or p >= 1.0:
        return {
            "full_kelly": 0.0,
            "quarter_kelly_raw": 0.0,
            "quarter_kelly_capped": 0.0,
            "was_capped": False,
        }
    edge = p - c
    if edge <= 0.0:
        return {
            "full_kelly": 0.0,
            "quarter_kelly_raw": 0.0,
            "quarter_kelly_capped": 0.0,
            "was_capped": False,
        }
    full = edge / (1.0 - c)
    qk_raw = 0.25 * full
    qk_cap = min(qk_raw, float(cap))
    return {
        "full_kelly": round(full, 6),
        "quarter_kelly_raw": round(qk_raw, 6),
        "quarter_kelly_capped": round(qk_cap, 6),
        "was_capped": qk_raw > float(cap),
    }


def allocate_seed_capital(budget_cny: float) -> dict[str, Any]:
    """Allocate any CNY seed budget into 4 integer-cent conserved buckets (sum_error_cny == 0.0).

    Rules:
      - Zero leverage; sum of all 4 buckets equals budget_cny down to exact integer cents.
      - Micro ad-test bucket capped at <= min(10% of budget, 200.00 CNY).
      - Prediction observation reserve strictly locked at 0.00 CNY when budget < 2000.00 CNY.
      - Cash reserve buffer >= 15% of total budget.
    """
    budget = float(budget_cny)
    if not math.isfinite(budget) or budget <= 0.0:
        raise ValueError("budget_cny must be positive and finite")

    total_cents = int(round(budget * 100.0))
    if budget < PREDICTION_UNLOCK_BUDGET_CNY:
        tier_label = "MICRO_STARTER"
        ad_cents = min(int(round(total_cents * AD_TEST_MAX_RATIO)), int(AD_TEST_HARD_CAP_CNY * 100))
        pred_cents = 0
        cash_cents = int(round(total_cents * 0.25))
        hw_cents = total_cents - ad_cents - pred_cents - cash_cents
    elif budget < 5000.0:
        tier_label = "LIGHT_OPERATOR"
        ad_cents = min(int(round(total_cents * AD_TEST_MAX_RATIO)), int(AD_TEST_HARD_CAP_CNY * 100))
        pred_cents = int(round(total_cents * 0.10))
        cash_cents = int(round(total_cents * 0.20))
        hw_cents = total_cents - ad_cents - pred_cents - cash_cents
    elif budget < 10000.0:
        tier_label = "CORE_ROTATION"
        ad_cents = min(int(round(total_cents * 0.04)), int(AD_TEST_HARD_CAP_CNY * 100))
        pred_cents = int(round(total_cents * 0.12))
        cash_cents = int(round(total_cents * 0.18))
        hw_cents = total_cents - ad_cents - pred_cents - cash_cents
    else:
        tier_label = "MULTI_LINE_DESK"
        ad_cents = int(AD_TEST_HARD_CAP_CNY * 100)
        pred_cents = int(round(total_cents * 0.15))
        cash_cents = int(round(total_cents * 0.18))
        hw_cents = total_cents - ad_cents - pred_cents - cash_cents

    reconstructed_cents = hw_cents + ad_cents + pred_cents + cash_cents
    sum_error_cny = abs(reconstructed_cents - total_cents) / 100.0
    single_ticket_max_cny = round((pred_cents / 100.0) * QUARTER_KELLY_CAP, 2)

    return {
        **COMPLIANCE_META,
        "budget_cny": total_cents / 100.0,
        "tier_label": tier_label,
        "prediction_enabled": pred_cents > 0,
        "single_ticket_max_cny": single_ticket_max_cny,
        "buckets": {
            "hardware_cny": hw_cents / 100.0,
            "ad_test_cny": ad_cents / 100.0,
            "prediction_reserve_cny": pred_cents / 100.0,
            "cash_buffer_cny": cash_cents / 100.0,
            "sum_error_cny": sum_error_cny,
        },
    }
