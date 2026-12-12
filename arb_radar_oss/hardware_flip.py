"""Pure-stdlib CN Hardware Flip Ceiling & 3-Tier Counter-Offer Ladder Engine (read-only)."""

from __future__ import annotations

from typing import Any

from arb_radar_oss import COMPLIANCE_META

XIANYU_FEE_RATE = 0.006
SF_INSURED_SHIPPING_CENTS = 3500
HAGGLE_BUFFER_RATE = 0.03
MIN_NET_PROFIT_CNY = 150.0
MIN_NET_PROFIT_CENTS = 15000
MIN_DISCOUNT_PCT = 15.0
OPENING_RATIO = 0.92
TARGET_RATIO = 0.97

# Built-in 15-SKU 2026 liquid CN resale reference table (offline zero-dependency default)
REFERENCE_SKUS: tuple[dict[str, Any], ...] = (
    {"sku_id": "mac_mini_m4_16_256", "model_name": "Apple Mac mini M4 (16G+256G)", "xianyu_median_resale_cny": 3650.0, "xianyu_p25_resale_cny": 3500.0},
    {"sku_id": "macbook_pro_14_m4_pro", "model_name": "Apple MacBook Pro 14 M4 Pro (24G+512G)", "xianyu_median_resale_cny": 14200.0, "xianyu_p25_resale_cny": 13600.0},
    {"sku_id": "ipad_mini_7_128", "model_name": "Apple iPad mini 7 (A17 Pro 128G)", "xianyu_median_resale_cny": 3250.0, "xianyu_p25_resale_cny": 3080.0},
    {"sku_id": "airpods_pro_2_usbc", "model_name": "Apple AirPods Pro 2 USB-C", "xianyu_median_resale_cny": 1420.0, "xianyu_p25_resale_cny": 1320.0},
    {"sku_id": "rtx_5070_ti_16g", "model_name": "NVIDIA RTX 5070 Ti 16G", "xianyu_median_resale_cny": 6550.0, "xianyu_p25_resale_cny": 6250.0},
    {"sku_id": "rtx_5080_16g", "model_name": "NVIDIA RTX 5080 16G", "xianyu_median_resale_cny": 8850.0, "xianyu_p25_resale_cny": 8450.0},
    {"sku_id": "rx_9070_xt_16g", "model_name": "AMD Radeon RX 9070 XT 16G", "xianyu_median_resale_cny": 4950.0, "xianyu_p25_resale_cny": 4700.0},
    {"sku_id": "dji_osmo_pocket_3", "model_name": "DJI Osmo Pocket 3", "xianyu_median_resale_cny": 3380.0, "xianyu_p25_resale_cny": 3200.0},
    {"sku_id": "dji_mini_4_pro", "model_name": "DJI Mini 4 Pro", "xianyu_median_resale_cny": 4850.0, "xianyu_p25_resale_cny": 4600.0},
    {"sku_id": "insta360_x4_8k", "model_name": "Insta360 X4 8K", "xianyu_median_resale_cny": 2680.0, "xianyu_p25_resale_cny": 2520.0},
    {"sku_id": "sony_fe_35_f14_gm", "model_name": "Sony FE 35mm F1.4 GM", "xianyu_median_resale_cny": 8450.0, "xianyu_p25_resale_cny": 8050.0},
    {"sku_id": "steam_deck_oled_512", "model_name": "Valve Steam Deck OLED 512G", "xianyu_median_resale_cny": 3980.0, "xianyu_p25_resale_cny": 3780.0},
    {"sku_id": "ps5_pro_2tb", "model_name": "Sony PS5 Pro 2TB", "xianyu_median_resale_cny": 4880.0, "xianyu_p25_resale_cny": 4650.0},
    {"sku_id": "ugreen_dxp6800_pro_nas", "model_name": "UGREEN DXP6800 Pro 6-Bay NAS", "xianyu_median_resale_cny": 5480.0, "xianyu_p25_resale_cny": 5200.0},
    {"sku_id": "samsung_990_pro_4tb", "model_name": "Samsung 990 PRO 4TB NVMe SSD", "xianyu_median_resale_cny": 2080.0, "xianyu_p25_resale_cny": 1960.0},
)


def find_reference_sku(query: str) -> dict[str, Any] | None:
    q = str(query or "").strip().lower()
    if not q:
        return dict(REFERENCE_SKUS[0])
    for sku in REFERENCE_SKUS:
        if sku["sku_id"].lower() == q:
            return dict(sku)
    for sku in REFERENCE_SKUS:
        if q in sku["sku_id"].lower() or q in sku["model_name"].lower():
            return dict(sku)
    return None


def compute_rung_economics(offer_cny: float, expected_resale_cny: float) -> dict[str, Any]:
    """Exact integer-cent resale accounting under 0.6% fee + 35 CNY SF + 3% haggle buffer."""
    resale_cents = int(round(float(expected_resale_cny) * 100.0))
    offer_cents = int(round(float(offer_cny) * 100.0))
    if resale_cents <= 0 or offer_cents <= 0:
        raise ValueError("offer_cny and expected_resale_cny must be positive")

    fee_cents = int(round(resale_cents * XIANYU_FEE_RATE))
    ship_cents = SF_INSURED_SHIPPING_CENTS
    haggle_cents = int(round(resale_cents * HAGGLE_BUFFER_RATE))
    total_drag_cents = fee_cents + ship_cents + haggle_cents
    net_cents = resale_cents - offer_cents - total_drag_cents

    reconstructed = offer_cents + fee_cents + ship_cents + haggle_cents + net_cents
    identity_error_cny = abs(reconstructed - resale_cents) / 100.0
    roi_pct = round((net_cents / offer_cents) * 100.0, 2)
    discount_pct = round(((resale_cents - offer_cents) / resale_cents) * 100.0, 2)

    return {
        "offer_cny": offer_cents / 100.0,
        "expected_resale_cny": resale_cents / 100.0,
        "platform_fee_cny": fee_cents / 100.0,
        "sf_shipping_cny": ship_cents / 100.0,
        "haggle_buffer_cny": haggle_cents / 100.0,
        "total_drag_cny": total_drag_cents / 100.0,
        "net_profit_cny": net_cents / 100.0,
        "roi_pct": roi_pct,
        "discount_vs_resale_pct": discount_pct,
        "identity_error_cny": identity_error_cny,
    }


def compute_walk_away_ceiling_cny(expected_resale_cny: float) -> float:
    """Exact integer-CNY buy ceiling guaranteeing >= 150 CNY net & >= 15% discount."""
    resale_cents = int(round(float(expected_resale_cny) * 100.0))
    if resale_cents <= 0:
        raise ValueError("expected_resale_cny must be positive")
    fee_cents = int(round(resale_cents * XIANYU_FEE_RATE))
    haggle_cents = int(round(resale_cents * HAGGLE_BUFFER_RATE))
    total_drag_cents = fee_cents + SF_INSURED_SHIPPING_CENTS + haggle_cents
    max_for_150 = (resale_cents - total_drag_cents - MIN_NET_PROFIT_CENTS) // 100
    max_for_15pct = int(resale_cents * 0.85) // 100
    return float(max(1, min(max_for_150, max_for_15pct)))


def build_hardware_deal_ticket(
    sku_query: str,
    ask_price_cny: float | None = None,
    expected_resale_cny: float | None = None,
) -> dict[str, Any]:
    """Generate a deterministic 3-tier counter-offer ladder & verdict for a CN hardware SKU."""
    sku = find_reference_sku(sku_query)
    if sku is None:
        if expected_resale_cny is None:
            raise ValueError(f"Unknown SKU '{sku_query}'; pass expected_resale_cny for custom scoring")
        sku = {
            "sku_id": sku_query.strip().lower().replace(" ", "_"),
            "model_name": sku_query.strip(),
            "xianyu_median_resale_cny": float(expected_resale_cny),
            "xianyu_p25_resale_cny": round(float(expected_resale_cny) * 0.95, 2),
        }

    resale = float(expected_resale_cny) if expected_resale_cny is not None else float(sku["xianyu_median_resale_cny"])
    ceiling = compute_walk_away_ceiling_cny(resale)
    opening = float(round(OPENING_RATIO * ceiling))
    target = float(round(TARGET_RATIO * ceiling))
    if not (opening < target < ceiling < resale):
        opening = max(1.0, ceiling - 2.0)
        target = max(opening + 1.0, ceiling - 1.0)

    r_open = compute_rung_economics(opening, resale)
    r_target = compute_rung_economics(target, resale)
    r_ceil = compute_rung_economics(ceiling, resale)

    ask_eval: dict[str, Any] | None = None
    verdict = "REFERENCE_LADDER"
    if ask_price_cny is not None:
        ask = float(ask_price_cny)
        ask_econ = compute_rung_economics(ask, resale)
        over_ceiling = round(ask - ceiling, 2)
        if ask > ceiling or ask_econ["net_profit_cny"] < MIN_NET_PROFIT_CNY or ask_econ["discount_vs_resale_pct"] < MIN_DISCOUNT_PCT:
            verdict = "PASS_OR_HAGGLE"
        elif ask <= opening:
            verdict = "STRONG_BUY"
        else:
            verdict = "BUY"
        ask_eval = {
            "ask_price_cny": ask,
            "over_ceiling_cny": over_ceiling,
            "verdict": verdict,
            **ask_econ,
        }

    return {
        **COMPLIANCE_META,
        "sku_id": sku["sku_id"],
        "model_name": sku["model_name"],
        "expected_resale_cny": resale,
        "verdict": verdict,
        "counter_offer_ladder": {
            "opening_offer_cny": opening,
            "target_offer_cny": target,
            "walk_away_ceiling_cny": ceiling,
            "rungs": {
                "opening": r_open,
                "target": r_target,
                "walk_away_ceiling": r_ceil,
            },
        },
        "ask_evaluation": ask_eval,
    }
