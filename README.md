# arb-radar-oss (v1.0.0)

Zero-dependency Python standard-library core for **read-only** market spread analytics, risk-tiered seed-capital budgeting, cross-venue resolution-risk guarding, CN hardware flip buy-ceiling calculation, and local stdio MCP serving.

> **Safety & Compliance Notice:** Strictly read-only research & local pricing math (`read_only: true`, `auto_trade_enabled: false`, `spend_cap_usd: 0.0`, `not_financial_advice: true`). Zero wallet keys, zero order placement, zero outbound HTTP POST calls. Not financial or trading advice.

## Bilingual Overview / 中英文简介

`arb-radar-oss` extracts the deterministic pure-Python mathematical core of **Arb Radar** with zero third-party packages (`dependencies = []`, Python 3.11+):

- **Vig Ranker (`arb_radar_oss.vig_ranker`)**: Computes exact two-sided overround/vig and bid-ask spread in basis points (`bps`), Half-Kelly sizing capped at `<= 0.25`, and filters out play-money venues (such as Manifold) from cash execution rankings.
- **Quarter-Kelly Seed-Capital Allocator (`arb_radar_oss.capital_allocator`)**: Splits any CNY seed budget into 4 exact integer-cent buckets (`hardware_cny + ad_test_cny + prediction_reserve_cny + cash_buffer_cny == budget_cny`, `sum_error_cny == 0.0`), locks prediction reserve to `¥0.00` under `¥2,000`, and caps single-ticket Quarter-Kelly size at `<= 5%`.
- **Cross-Venue Resolution-Risk Guard (`arb_radar_oss.cross_venue_guard`)**: Scores `YES_A + NO_B < 1.0` spreads while explicitly locking play-money pairs to `PLAY_MONEY_BENCHMARK_ONLY`, flagging `negRiskAugmented` hidden-outcome traps, and warning on Polymarket (UMA) vs Kalshi (CFTC) oracle settlement mismatches.
- **CN Hardware Flip Ceiling & 3-Tier Counter-Offer Ladder (`arb_radar_oss.hardware_flip`)**: Calculates exact integer-cent resale net profit (`resale - buy - 0.6% Xianyu fee - 35 CNY insured shipping - 3% haggle buffer`, `identity_error_cny == 0.0`), strict monotonic `opening < target < walk_away_ceiling < expected_resale` ladders, and `PASS_OR_HAGGLE` enforcement when seller ask exceeds walk-away ceiling.
- **Stdio MCP Server (`arb_radar_oss.mcp_server`)**: Exposes all 5 deterministic read-only engines over JSON-RPC 2.0 stdio (`< 5 ms` warm latency, zero external dependencies).

**中文速览：** 本开源核心包仅依赖 Python 3.11+ 标准库（零第三方依赖、零私钥、零自动下单、不构成任何投资或交易建议），内置预测盘口抽水排序、四桶资金守恒配置、跨平台结算口径风控、国内二手硬通货买入红线与三档砍价阶梯，以及本地 stdio MCP 服务。访问完整 70 机型浏览器纯本地测算工具：[https://caliperdev.site/cn-tools/electronics_flip_cn.html](https://caliperdev.site/cn-tools/electronics_flip_cn.html) ；支持项目与获取更新请访问国内直连主页：[https://afdian.com/a/caliperdev](https://afdian.com/a/caliperdev) 。

## Quickstart / 快速上手

```bash
# 1. Run built-in deterministic self-test (no network needed)
python -m arb_radar_oss.cli self-test

# 2. Score a CN hardware flip deal (Mac mini M4 at 2,999 CNY ask)
python -m arb_radar_oss.cli score-flip --sku mac_mini_m4_16_256 --ask 2999

# 3. Allocate a 5,000 CNY risk-tiered seed budget (exact 4-bucket conservation)
python -m arb_radar_oss.cli allocate --budget 5000

# 4. Guard a cross-venue pair against UMA/CFTC/play-money settlement traps
python -m arb_radar_oss.cli guard-pair --venue-a polymarket --yes-a 0.44 --venue-b kalshi --no-b 0.51

# 5. Start the read-only stdio MCP server (5 tools)
python -m arb_radar_oss.mcp_server
```

## Stdio MCP Tools (`5/5` Read-Only)

| # | Tool Name | Purpose |
|---|---|---|
| 1 | `rank_prediction_vig` | Rank two-sided markets by vig/spread bps (excluding play-money venues) |
| 2 | `allocate_seed_capital` | Compute 4-bucket integer-cent conserved seed-capital plan + Quarter-Kelly cap |
| 3 | `guard_cross_venue_pair` | Audit `YES_A + NO_B` cross-venue spread with UMA/CFTC/Manifold risk locks |
| 4 | `score_hardware_flip` | Compute exact integer-cent CN resale net profit, ROI, and BUY/WATCH/PASS verdict |
| 5 | `get_hardware_deal_ticket` | Generate 3-tier counter-offer ladder (`opening < target < walk_away_ceiling`) |

## Running Tests

```bash
pytest -v tests/
```

## Links & Disclaimer

- Browser-local zero-upload CN Hardware Flip Calculator: [https://caliperdev.site/cn-tools/electronics_flip_cn.html](https://caliperdev.site/cn-tools/electronics_flip_cn.html)
- Project updates & full 70-SKU offline pack (Domestic Direct / 国内直连): [https://afdian.com/a/caliperdev](https://afdian.com/a/caliperdev)
- License: MIT (`LICENSE`). Strictly read-only analytics; not financial advice.
