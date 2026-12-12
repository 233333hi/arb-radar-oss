"""Pure-stdlib correlated event-cluster exposure & 15% cap guard for arb-radar-oss (MIT v1.1.0)."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from arb_radar_oss import COMPLIANCE_META
from arb_radar_oss.capital_allocator import allocate_seed_capital

MAX_SINGLE_TICKET_PCT = 0.05
MAX_CLUSTER_EXPOSURE_PCT = 0.15

CLUSTER_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("MACRO_FED_RATES", ("fed ", "fomc", "powell", "interest rate", "rate cut", "cpi", "inflation", "tariff", "recession")),
    ("GEOPOLITICS_CONFLICT", ("ukraine", "russia", "israel", "iran", "gaza", "taiwan", "nato", "ceasefire", "venezuela")),
    ("CRYPTO_PRICE_POLICY", ("bitcoin", "btc", "ethereum", "eth ", "solana", "crypto", "xrp", "doge", "satoshi")),
    ("US_POLITICS_ELECTION", ("presidential", "president", "trump", "biden", "democrat", "republican", "election", "senate", "nominee")),
    ("TECH_AI_EARNINGS", ("openai", "anthropic", "gemini", "nvidia", "apple", "tesla", "spacex", "musk", "tweets", "earnings")),
    ("SPORTS_ENTERTAINMENT", ("nba", "nfl", "uefa", "fifa", "premier league", "super bowl", "pgl", "movie", "champion", " vs ", "goals")),
)


def classify_macro_cluster(title: str, explicit_cluster: str | None = None) -> str:
    if explicit_cluster:
        return str(explicit_cluster).strip().upper()
    low = f" {str(title or '').lower()} "
    for cid, kws in CLUSTER_KEYWORDS:
        if any(kw in low for kw in kws):
            return cid
    return "OTHER_IDIOSYNCRATIC"


def compute_hhi_and_neff(weights: list[float]) -> tuple[float, float]:
    pos = [float(w) for w in weights if math.isfinite(float(w)) and float(w) > 0.0]
    total = sum(pos)
    if total <= 0.0:
        return 0.0, 0.0
    norm = [w / total for w in pos]
    hhi = min(1.0, max(0.0, sum(p * p for p in norm)))
    return hhi, (1.0 / hhi if hhi > 0.0 else 0.0)


def guard_portfolio_exposure(
    alerts: list[dict[str, Any]],
    budget_cny: float = 5000.0,
    prediction_reserve_cny: float | None = None,
) -> dict[str, Any]:
    """Enforce <=5% single-ticket & <=15% correlated cluster caps with integer-cent conservation."""
    budget = float(budget_cny)
    if not math.isfinite(budget) or budget <= 0.0:
        raise ValueError("budget_cny must be positive and finite")
    reserve = (
        max(0.0, float(prediction_reserve_cny))
        if prediction_reserve_cny is not None
        else float(allocate_seed_capital(budget)["buckets"]["prediction_reserve_cny"])
    )
    res_cents = int(round(reserve * 100.0))
    single_cap = int(math.floor(res_cents * MAX_SINGLE_TICKET_PCT + 1e-9))
    cluster_cap = int(math.floor(res_cents * MAX_CLUSTER_EXPOSURE_PCT + 1e-9))

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    skipped = 0
    for idx, a in enumerate(alerts):
        if bool(a.get("is_play_money")) or str(a.get("venue") or "").lower() == "manifold" or bool(a.get("neg_risk_augmented")):
            skipped += 1
            continue
        title = str(a.get("title") or a.get("question") or f"Ticket-{idx + 1}")
        cid = classify_macro_cluster(title, explicit_cluster=a.get("cluster_id"))
        raw_pct = min(MAX_SINGLE_TICKET_PCT, max(0.0, float(a.get("proposed_weight_pct", MAX_SINGLE_TICKET_PCT))))
        raw_cents = min(single_cap, int(round(res_cents * raw_pct))) if res_cents > 0 else 0
        grouped[cid].append({"title": title, "raw_cents": raw_cents, "raw_unit": raw_pct})

    clusters: list[dict[str, Any]] = []
    breaches_before = 0
    breaches_after = 0
    haircut_any = False
    weights_hhi: list[float] = []

    for cid in sorted(grouped.keys()):
        items = grouped[cid]
        raw_list = [x["raw_cents"] for x in items]
        raw_sum = sum(raw_list)
        if res_cents > 0 and raw_sum > cluster_cap:
            breaches_before += 1
            exact = [(c * cluster_cap) / raw_sum for c in raw_list]
            capped = [min(single_cap, int(math.floor(x))) for x in exact]
            rem = cluster_cap - sum(capped)
            for i in sorted(range(len(raw_list)), key=lambda k: (-(exact[k] - capped[k]), k)):
                if rem <= 0:
                    break
                if capped[i] + 1 <= single_cap:
                    capped[i] += 1
                    rem -= 1
            was_cut = True
            haircut_any = True
        else:
            capped = list(raw_list)
            was_cut = False

        cap_sum = sum(capped)
        if res_cents > 0 and cap_sum > cluster_cap:
            breaches_after += 1
        weights_hhi.append(float(cap_sum) if res_cents > 0 else float(sum(x["raw_unit"] for x in items)))
        clusters.append({
            "cluster_id": cid,
            "ticket_count": len(items),
            "raw_exposure_cny": raw_sum / 100.0,
            "capped_exposure_cny": cap_sum / 100.0,
            "haircut_cny": (raw_sum - cap_sum) / 100.0,
            "capped_exposure_pct": round((cap_sum / res_cents) * 100.0, 4) if res_cents > 0 else 0.0,
            "haircut_applied": was_cut,
            "identity_error_cny": abs(sum(capped) - cap_sum) / 100.0,
        })

    hhi, n_eff = compute_hhi_and_neff(weights_hhi)
    worst_loss = max((c["capped_exposure_cny"] for c in clusters), default=0.0)
    worst_pct = round((worst_loss / reserve) * 100.0, 4) if reserve > 0 else 0.0

    return {
        **COMPLIANCE_META,
        "budget_cny": round(budget, 2),
        "prediction_reserve_cny": res_cents / 100.0,
        "summary": {
            "real_money_tickets_evaluated": sum(c["ticket_count"] for c in clusters),
            "skipped_traps": skipped,
            "active_clusters_count": len(clusters),
            "cluster_haircut_applied": haircut_any,
            "cluster_cap_breaches_before": breaches_before,
            "cluster_cap_breaches_after": breaches_after,
            "hhi": round(hhi, 12),
            "n_eff": round(n_eff, 12),
            "worst_case_correlated_cluster_loss_cny": worst_loss,
            "worst_case_correlated_cluster_loss_pct": worst_pct,
        },
        "clusters": clusters,
    }
