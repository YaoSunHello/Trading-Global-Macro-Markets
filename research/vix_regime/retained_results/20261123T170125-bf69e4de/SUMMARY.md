# VIX maturity-slope long/cash comparison

Common sample: 2011-09-29–2026-11-20, 3809 completed sessions.

**Descriptive in-sample research with reconstructed availability; not validated predictive evidence.**

Previous-session VIX < VIX3M selects the candidate; VIX >= VIX3M selects cash. Missing/unpaired/stale inputs select cash. No eVRP, VIX ETN, short or VIX-dependent sizing is used.

Each ETF has an independent $100,000 portfolio, 98% fixed allocation with 2% cash reserve. Commission and slippage are each 5bp per side (illustrative, not calibrated to Trading 212). Sizing is on intent changes, with portfolio constraint overrides. Reductions complete before additions; switches can include an extra cash session. Cash earns zero.

| Candidate | Net total return | CAGR | Sharpe | Max drawdown | Asset buy-and-hold CAGR* |
|---|---:|---:|---:|---:|---:|
| XOP | -37.68% | -3.07% | 0.07 | -86.05% | 1.28% |
| XAR | 306.19% | 9.70% | 0.58 | -40.05% | 16.11% |
| XLV | 202.94% | 7.59% | 0.61 | -22.46% | 13.80% |
| XLY | 238.38% | 8.38% | 0.56 | -44.17% | 14.22% |
| XLP | 176.94% | 6.96% | 0.65 | -21.03% | 10.46% |
| IEF | -1.45% | -0.10% | 0.01 | -27.26% | 1.36% |

*Buy-and-hold comparators are frictionless, fully invested from the first close; they are context, not cost- or exposure-matched control portfolios.

## Signal information

21 sessions is the declared primary forward horizon; 1, 5 and 63 are exploratory. Labels start at the next open. `entry_long=true` on the candidate denotes contango; `entry_long=false` denotes backwardation or equality. Labels describe asset outcomes even if the signal changes during the horizon; they are not portfolio trades.

See `signal_comparison.csv` for conditional and unconditional means and continuous slopes. Overlapping labels and six candidate comparisons do not constitute independent tests. No confidence intervals or winner-selection claim are made.

| Candidate | Contango mean 21-session return | Backwardation/equality mean | Contango labels | Other labels |
|---|---:|---:|---:|---:|
| XOP | 0.23% | 6.51% | 3529 | 259 |
| XAR | 1.20% | 3.89% | 3529 | 259 |
| XLV | 1.05% | 2.59% | 3529 | 259 |
| XLY | 0.99% | 4.49% | 3529 | 259 |
| XLP | 0.81% | 1.79% | 3529 | 259 |
| IEF | 0.12% | 0.25% | 3529 | 259 |

These are overlapping gross forward outcomes, not compoundable portfolio returns.

## Data and reproducibility

XOP is oil/gas exploration and production equities, not crude oil; XAR includes aerospace and defense; IEF is a 7–10-year Treasury ETF, not an exact constant 10-year bond index.

Yahoo latest restated histories are stored centrally in MacroDB. All OHLC use one adj_close/close factor; volume uses its inverse. This embeds dividends in adjusted units and cannot recreate historical raw-share fills. VIX/VIX3M uses implied-volatility index maturities, not traded futures roll yield.

Index values are reconstructed as available at the following midnight ET. The rule requires the exact preceding XNYS session for both indices; no silent forward-filling is allowed. Original ingestion timestamps and lineage are retained. The exchange calendar includes early closes.

The user supplied the regime direction and asset list. This 21-session horizon, sizing, costs and timing were chosen as explicit implementation assumptions before this run, not optimized on outcomes. This run has no untouched holdout and does not establish profitability out of sample.

Per-asset directories contain frozen specifications, signals, labels, orders, fills, positions and performance. Existing research outputs were not overwritten.
