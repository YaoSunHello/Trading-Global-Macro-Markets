# VIX regime rotation study

This study uses the reusable `signal_backtest` pipeline for six independent
candidate/SPY portfolios. It evaluates a user-specified cross-asset hypothesis;
it does not replicate the VIX ETN strategy in *The Volatility Edge*.

| Candidate | User-selected exposure |
|---|---|
| XOP | Oil and gas exploration and production equities, not crude oil |
| XAR | Aerospace and defense equities |
| XLV | Health care |
| XLY | Consumer discretionary |
| XLP | Consumer staples |
| IEF | 7–10-year Treasury ETF, not an exact 10-year bond index |

## Frozen baseline

- Signal score: `VIX3M / VIX - 1`, a fractional maturity-slope proxy.
- `VIX < VIX3M`: hold SPY (S&P 500 ETF).
- `VIX > VIX3M`: candidate long.
- Exact equality selects the candidate; invalid, missing, nonpositive or stale inputs select cash.
- Both indices must match the immediately preceding exchange session. No forward filling.
- The screenshot reversed contango/backwardation names. This study uses the standard upward/downward maturity convention and records the inequalities explicitly. The indices are not traded futures, and their spread is not futures roll yield.
- eVRP, the 10-day realized-volatility calculation and VIX-dependent sizing are not included in this first test. They require a separate declared configuration.

Each ETF portfolio starts with $100,000. The fixed allocation is 98%, with 2% reserved
cash, no shorts or leverage. Commission is 5bp and slippage 5bp per side;
these are illustrative assumptions, not estimates of Trading 212 execution.
Sizing follows intent changes; the existing portfolio limits may trim drift.
The engine confirms reductions before adding the new asset, so switches can
include an extra cash session. Cash earns zero. Orders do not fill at the
decision close.

Signal labels use next-open entry, with 21 sessions as primary and 1/5/63 as
exploratory. All six pairs use the same completed sample, bounded by the
latest inception and earliest last complete data across the six candidates plus SPY.
No thresholds, instruments or outcomes are searched for the best performer.
There is no untouched holdout claim. Results are descriptive; overlapping
labels and multiple candidate comparisons do not establish significance.

## Availability and price basis

Yahoo data enters MacroDB centrally via its existing adapter, raw archive,
Bronze and Silver. No rule downloads its own data. Yahoo does not provide the
original daily vintage archive: this study explicitly reconstructs availability
from current restated histories and retains original ingestion timestamps.

Final daily VIX values can arrive after the equity close. An index observation
is assumed usable at the next calendar midnight ET. The decision at an actual
ETF close therefore uses the preceding session's values. Execution occurs at a
later open. This is a conservative daily implementation, not an intraday
replication or a verified historical publication-clock archive.

XNYS calendars supply actual opens, closes, holidays and early closes. Missing
ETF sessions fail rather than being removed or interpolated. Incomplete current
sessions and Yahoo's empty non-session holiday rows are excluded. Missing values
on actual index sessions remain invalid. Each ETF uses one `adj_close / close` factor for all OHLC
and the inverse for volume. Dividends are embedded in adjusted units; fills do
not reproduce historical raw-share lots or actual dividend cash payments.

## Running

```bash
python3 -m pip install -e '.[dev,vix-study]'

# Full history is needed when OHLC fields are first added to existing ETFs.
PYTHONPATH=src python3 -c 'from macrodb.cli import main; fields=("open","high","low","close","adj_close","volume"); series=[f"{s}.{f}" for s in ("XOP","XAR","XLV","XLY","XLP","IEF","SPY") for f in fields]+["VIX.close","VIX3M.close"]; raise SystemExit(main(["ingest","--provider","yahoo","--full","--series",*series]))'
PYTHONPATH=src python3 -m macrodb.cli build-silver

PYTHONPATH=src:. python3 -m research.vix_regime --reconstruct-market-availability
PYTHONPATH=src:. python3 -m pytest -q tests/test_vix_regime.py tests/test_signal_pipeline.py
```

The runner supports `--start`, `--end`, `--out` and `--signal-mode incremental`.
Every output directory must be new. Configurations and source identities freeze
before outcomes. Do not edit code during a run or overwrite prior outputs.

## Reading results

New wealth charts and notebook drawdown charts share the renderer derived from
[Yao's Secret](../yao-secret-theme.md). Sources, dates, palette and export
formats are centralized; missing brand fonts are disclosed rather than
silently treated as compliant. See [style adoption and remaining work](REPORTING_STYLE.md).
Historical images and frozen numerical results are not overwritten.

Repeated historical contango/cash runs have been reduced to
[compact retained evidence](../research/vix_regime/retained_results/INDEX.md).
Complete representatives of the distinct historical methods and the current
ETF/SPY rotation remain under `research/vix_regime/runs/`; the index explains
which payloads were shared. These methods must not be conflated.

Open the new run's `SUMMARY.md` and `comparison.png`. `comparison.csv` compares
net portfolio outcomes; `primary_signal_summary.csv` shows the primary
conditional signal outcomes. `signal_comparison.csv` retains all declared
horizons and analyses. Per-asset directories contain the normal pipeline's
signals, labels, orders, fills, positions, frozen specifications and reports.

Buy-and-hold comparisons are frictionless and fully invested from the first
close. They are context, not cost- or exposure-matched control strategies.
Slippage is embedded in fill prices; do not deduct it twice. Outperformance
within this sample is not independent evidence that a regime rule generalizes.

## Sources

- [Cboe VIX historical data](https://www.cboe.com/tradable_products/vix/vix_historical_data)
- [Cboe VIX3M daily history](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX3M_History.csv)
- [State Street XOP](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-oil-gas-exploration-production-etf-xop)
- [State Street XAR](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-aerospace-defense-etf-xar)
- [Exchange calendar implementation](https://github.com/gerrymanoim/exchange_calendars)

Market observations in this run come from Yahoo's configured chart adapter;
issuer and Cboe links identify the instruments and index concepts, not an
independently ingested second dataset.

## Notebook

Open `research/vix_regime/vix_regime.ipynb` for executed data previews, complete rule source, backtests, paired wealth/drawdown plots and portfolio statistics versus each ETF’s own buy-and-hold. Rerunning creates a new immutable run under `research/vix_regime/runs/`, including full input data snapshots and execution artifacts.

Every strategy is compared with S&P 500 (SPY) buy-and-hold as well as its own ETF buy-and-hold, over identical dates. Statistics include return/CAGR differences versus SPY, volatility, Sharpe and drawdown; wealth and drawdown plots show both benchmarks.
