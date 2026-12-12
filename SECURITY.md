# Security Policy

## Scope & Hard Boundaries

`arb-radar-oss` is strictly a **read-only local calculation library and stdio MCP server**:

- `read_only: true`
- `auto_trade_enabled: false`
- `spend_cap_usd: 0.0`
- Zero third-party Python dependencies (pure Python standard library only)
- Zero wallet keys, zero private-key handling, zero exchange API keys, zero order placement
- Zero outbound HTTP `POST` calls or background telemetry

## Reporting a Vulnerability

If you identify a bug in financial arithmetic, JSON-RPC framing, input validation, or an unintended network/filesystem side effect:

1. Do not publish unverified exploit payloads targeting live third-party services.
2. Open a concise reproduction report with exact inputs, expected output, and actual output.
3. All mathematical invariants (integer-cent accounting conservation, Half-Kelly/Quarter-Kelly caps, and play-money locks) are treated as high-priority fixes.
