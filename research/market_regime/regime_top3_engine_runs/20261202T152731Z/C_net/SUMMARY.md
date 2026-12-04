# Signal evaluation and portfolio simulation

**Implementation demonstration, not evidence of profitability.**

Frozen run: `a3702ef55810c9c1831e156db5ea4e12ff202ba3299d5318287614a29c5564e1`.
Primary-horizon coverage: 42/42 valid signals; 1 censored labels.

Signal estimates are descriptive. Overlapping session labels are not independent samples; no IID p-values are reported. Cycle intervals, when enabled, require the declared coverage gates.

Net total return: 68.481568%; maximum drawdown: -28.994460%.
Commission paid: 7524.843909; adverse slippage: 6561.075313; fills: 210; order failures: 0.
CAGR, volatility and Sharpe are null when their declared minimum samples are not met. See performance.json for sampling, benchmark and cost definitions.

## Assumptions and limitations

- Default signal timing is session close; market orders first execute at the next session open.
- Reductions and reversals close first; additions wait for their confirmed fills, potentially an extra session.
- Future execution prices can cause margin rejection or realized exposure drift despite feasible decision-time targets.
- Daily OHLC does not reveal intrabar paths, queue priority or market impact; per-order volume caps use total session volume, not verified liquidity at the opening instant.
- Uninvested cash earns zero; financing and stock-borrow charges are not modeled.
- The simulated broker makes sale proceeds available immediately; exchange settlement delays are not modeled.
- No terminal liquidation is forced; open positions and pending orders remain visible.
- Price basis: uniformly_adjusted_ohlc; corporate actions: uniform_back_adjustment; dividends: embedded_in_all_adjusted_prices.
- Yahoo restated history, GBP-converted at ECB daily reference rates; all OHLC scaled by adj_close/close; high/low widened to the open/close envelope; bad zero-volume bars and sessions missing for any ETF removed
- Universe: fixed; Fixed set of 33 verified London-listed ETFs with complete common-calendar bars.
- Reserved is not automatically a blind out-of-sample test
- Descriptive signal associations and a working simulator are not validated predictive evidence.
- Historical availability was reconstructed; this is not verified historical point-in-time evidence.
- Some decision inputs have ingestion-only availability or are estimates; see per-signal lineage.
- Back-adjusted OHLC simulates adjusted units, not historical share lots or raw executable quotations.

Signals, labels, requested targets, order lifecycle, fills and realized holdings are separate artifacts.
Specifications and input hashes were frozen before outcome calculation. Existing research artifacts were not modified.
