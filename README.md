# arb-radar-oss (v1.1.0)

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-233333hi-arb-radar-oss-14777e39/badge.svg)](https://www.tensorblock.co/mcp/servers/github-233333hi-arb-radar-oss-14777e39)

Zero-dependency Python standard-library core for **read-only** market spread analytics, correlated macro-cluster exposure capping, Maker vs Taker breakeven edge simulation, zero-leverage CN hardware velocity stress-testing, and local stdio MCP serving (`8/8` tools).

> **Safety & Compliance Notice:** Strictly read-only research & local pricing math (`read_only: true`, `auto_trade_enabled: false`, `spend_cap_usd: 0.0`, `zero_leverage: true`, `not_financial_advice: true`). Zero wallet keys, zero order placement, zero outbound HTTP POST calls. Not financial or trading advice.

## Bilingual Overview / 中英文简介

`arb-radar-oss` (`v1.1.0`) provides 8 deterministic pure-Python mathematical engines with zero third-party packages (`dependencies = []`, Python 3.11+):

- **Vig Ranker (`arb_radar_oss.vig_ranker`)**: Two-sided overround/vig and bid-ask spread in bps, Half-Kelly sizing capped `<= 0.25`, strictly excluding play-money venues (Manifold).
- **Quarter-Kelly Seed-Capital Allocator (`arb_radar_oss.capital_allocator`)**: Exact 4-bucket integer-cent conservation (`sum_error_cny == 0.0`), locks prediction reserve to `¥0.00` under `¥2,000`, caps Quarter-Kelly at `<= 5%`.
- **Cross-Venue Resolution-Risk Guard (`arb_radar_oss.cross_venue_guard`)**: Audits `YES_A + NO_B < 1.0` with hard `PLAY_MONEY_BENCHMARK_ONLY`, `negRiskAugmented`, and Polymarket (UMA) vs Kalshi (CFTC) oracle locks.
- **CN Hardware Flip Ceiling & 3-Tier Ladder (`arb_radar_oss.hardware_flip`)**: Exact integer-cent accounting (`0.6%` fee + `¥35` SF + `3%` haggle buffer, `identity_error_cny == 0.0`) and strict `opening < target < walk_away_ceiling < expected_resale`.
- **Correlated Event-Cluster Exposure Guard (`arb_radar_oss.exposure_guard`, NEW in v1.1.0)**: Enforces `<= 5%` single-ticket and `<= 15%` correlated macro-cluster exposure caps with proportional integer-cent auto-haircutting, `HHI`, and `N_eff = 1/HHI`.
- **Maker vs Taker Breakeven Edge Frontier (`arb_radar_oss.maker_taker_frontier`, NEW in v1.1.0)**: Closed-form Taker vs Passive Maker breakeven edge hurdles (bps) and 5%-capped Quarter-Kelly expected log-growth `E[ln(1 + f*R)]`.
- **Hardware Capital-Velocity Simulator (`arb_radar_oss.velocity_sim`, NEW in v1.1.0)**: 30-day zero-leverage stress-testing (`BASE_CASE`, `CONSERVATIVE_FRICTION`, `STRESS_REJECT`) with honest `¥500 -> ¥0.00` lock and worst-case `-¥35 * turns` drawdown cushion.
- **Stdio MCP Server (`arb_radar_oss.mcp_server`)**: Exposes all **`8/8`** read-only engines over JSON-RPC 2.0 stdio (`< 5 ms` warm latency, zero dependencies).

**中文速览：** `arb-radar-oss v1.1.0` 仅依赖 Python 3.11+ 标准库（零第三方依赖、零私钥、零自动下单、零杠杆、不构成任何投资或交易建议），内置 8 个核心纯数学风控与定价引擎及 `8/8` 本地 stdio MCP 工具。访问完整 70 机型浏览器纯本地测算工具：[https://caliperdev.site/cn-tools/electronics_flip_cn.html](https://caliperdev.site/cn-tools/electronics_flip_cn.html) ；支持项目与获取更新请访问国内直连主页：[https://afdian.com/a/caliperdev](https://afdian.com/a/caliperdev) 。

## Quickstart / 快速上手

```bash
# 1. Run built-in deterministic self-test across all 8 engines
python -m arb_radar_oss.cli self-test

# 2. Score a CN hardware flip deal (Mac mini M4 at 2,999 CNY ask)
python -m arb_radar_oss.cli score-flip --sku mac_mini_m4_16_256 --ask 2999

# 3. Compute Maker vs Taker breakeven edge & Kelly log-growth
python -m arb_radar_oss.cli maker-frontier --bid 0.495 --ask 0.505 --venue polymarket --edge-bps 250

# 4. Run 30-day zero-leverage hardware velocity stress-test
python -m arb_radar_oss.cli velocity-sim --budget 5000 --scenario CONSERVATIVE_FRICTION

# 5. Start the read-only stdio MCP server (8/8 tools)
python -m arb_radar_oss.mcp_server
```

## Stdio MCP Tools (`8/8` Read-Only)

| # | Tool Name | Purpose |
|---|---|---|
| 1 | `rank_prediction_vig` | Rank two-sided markets by vig/spread bps (excluding play-money venues) |
| 2 | `allocate_seed_capital` | Compute 4-bucket integer-cent conserved seed-capital plan + Quarter-Kelly cap |
| 3 | `guard_cross_venue_pair` | Audit `YES_A + NO_B` cross-venue spread with UMA/CFTC/Manifold risk locks |
| 4 | `score_hardware_flip` | Compute exact integer-cent CN resale net profit, ROI, and drag breakdown |
| 5 | `get_hardware_deal_ticket` | Generate 3-tier counter-offer ladder (`opening < target < walk_away_ceiling`) |
| 6 | `guard_portfolio_exposure` | Enforce `<= 5%` single & `<= 15%` correlated macro-cluster caps (`HHI`, `N_eff`) |
| 7 | `analyze_maker_taker_frontier` | Compute Taker vs Passive Maker breakeven edge (bps) & Quarter-Kelly log-growth |
| 8 | `simulate_hardware_velocity` | Simulate 30-day zero-leverage hardware flip velocity & flat-exit cushion |

## Running Tests

```bash
pytest -v tests/
```

## Links & Disclaimer

- Browser-local zero-upload 70-SKU CN Hardware Flip Calculator: [https://caliperdev.site/cn-tools/electronics_flip_cn.html](https://caliperdev.site/cn-tools/electronics_flip_cn.html)
- Project updates & full offline pack (Domestic Direct / 国内直连): [https://afdian.com/a/caliperdev](https://afdian.com/a/caliperdev)
- License: MIT (`LICENSE`). Strictly read-only analytics; not financial advice.
