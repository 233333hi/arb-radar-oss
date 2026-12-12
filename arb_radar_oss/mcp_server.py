#!/usr/bin/env python3
"""Pure-stdlib read-only stdio JSON-RPC 2.0 MCP server for arb-radar-oss (5 tools)."""

from __future__ import annotations

import json
import sys
from typing import Any

from arb_radar_oss import COMPLIANCE_META, __version__
from arb_radar_oss.capital_allocator import allocate_seed_capital
from arb_radar_oss.cross_venue_guard import guard_cross_venue_pair
from arb_radar_oss.hardware_flip import build_hardware_deal_ticket, compute_rung_economics
from arb_radar_oss.vig_ranker import rank_real_money_vig

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "arb-radar-oss-mcp", "version": __version__}

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "rank_prediction_vig",
        "description": "Rank two-sided real-money prediction markets by vig/spread bps while strictly excluding play-money venues.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "markets": {"type": "array", "items": {"type": "object"}},
                "max_vig_bps": {"type": "number", "default": 150.0},
                "min_maker_spread_bps": {"type": "number", "default": 300.0},
                "limit": {"type": "integer", "default": 15},
            },
            "required": ["markets"],
        },
    },
    {
        "name": "allocate_seed_capital",
        "description": "Compute a 4-bucket integer-cent conserved CNY seed-capital allocation plan with Quarter-Kelly single-ticket cap.",
        "inputSchema": {
            "type": "object",
            "properties": {"budget_cny": {"type": "number"}},
            "required": ["budget_cny"],
        },
    },
    {
        "name": "guard_cross_venue_pair",
        "description": "Evaluate YES_A + NO_B cross-venue spread with UMA/CFTC oracle-mismatch, negRiskAugmented, and play-money locks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "venue_a": {"type": "string"},
                "yes_a": {"type": "number"},
                "venue_b": {"type": "string"},
                "no_b": {"type": "number"},
                "fee_a": {"type": "number", "default": 0.0},
                "fee_b": {"type": "number", "default": 0.0},
                "neg_risk_augmented": {"type": "boolean", "default": False},
            },
            "required": ["venue_a", "yes_a", "venue_b", "no_b"],
        },
    },
    {
        "name": "score_hardware_flip",
        "description": "Compute exact integer-cent CN hardware resale net profit under 0.6% Xianyu fee + 35 CNY SF + 3% haggle buffer.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "offer_cny": {"type": "number"},
                "expected_resale_cny": {"type": "number"},
            },
            "required": ["offer_cny", "expected_resale_cny"],
        },
    },
    {
        "name": "get_hardware_deal_ticket",
        "description": "Build a 3-tier CN hardware counter-offer ladder (opening < target < walk_away_ceiling) and ask-price verdict.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sku_query": {"type": "string"},
                "ask_price_cny": {"type": "number"},
                "expected_resale_cny": {"type": "number"},
            },
            "required": ["sku_query"],
        },
    },
]


def dispatch_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "rank_prediction_vig":
        return rank_real_money_vig(
            markets=list(arguments.get("markets") or []),
            max_vig_bps=float(arguments.get("max_vig_bps", 150.0)),
            min_maker_spread_bps=float(arguments.get("min_maker_spread_bps", 300.0)),
            limit=int(arguments.get("limit", 15)),
        )
    if name == "allocate_seed_capital":
        return allocate_seed_capital(float(arguments["budget_cny"]))
    if name == "guard_cross_venue_pair":
        return guard_cross_venue_pair(
            venue_a=str(arguments["venue_a"]),
            yes_a=float(arguments["yes_a"]),
            venue_b=str(arguments["venue_b"]),
            no_b=float(arguments["no_b"]),
            fee_a=float(arguments.get("fee_a", 0.0)),
            fee_b=float(arguments.get("fee_b", 0.0)),
            neg_risk_augmented=bool(arguments.get("neg_risk_augmented", False)),
        )
    if name == "score_hardware_flip":
        econ = compute_rung_economics(
            offer_cny=float(arguments["offer_cny"]),
            expected_resale_cny=float(arguments["expected_resale_cny"]),
        )
        return {**COMPLIANCE_META, **econ}
    if name == "get_hardware_deal_ticket":
        ask_val = arguments.get("ask_price_cny")
        resale_val = arguments.get("expected_resale_cny")
        return build_hardware_deal_ticket(
            sku_query=str(arguments["sku_query"]),
            ask_price_cny=float(ask_val) if ask_val is not None else None,
            expected_resale_cny=float(resale_val) if resale_val is not None else None,
        )
    raise ValueError(f"Unknown tool: {name}")


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    method = str(req.get("method") or "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": TOOLS_SPEC},
        }
    if method == "tools/call":
        tname = str(params.get("name") or "")
        targs = params.get("arguments") or {}
        try:
            out = dispatch_tool(tname, targs)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": False,
                    "content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}],
                    "structuredContent": out,
                },
            }
        except Exception as exc:
            err_payload = {**COMPLIANCE_META, "error": f"{type(exc).__name__}: {exc}"}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": json.dumps(err_payload, ensure_ascii=False)}],
                    "structuredContent": err_payload,
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        else:
            resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
