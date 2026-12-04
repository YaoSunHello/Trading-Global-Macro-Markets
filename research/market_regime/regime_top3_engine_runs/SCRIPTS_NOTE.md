# Scripts used: quarterly regime Top-3 vs S&P 500 (2026-12-02)

Run from the repo root with `PYTHONPATH=src:.`. Order of use, what each did, and what it read and wrote.

## 1. Data collection (MacroDB, central, authorised)
| Step | Command / file | What it did |
|---|---|---|
| GBP/USD | edit `config/catalog.yaml` (series `FX.EURGBP.ECB_REF`), `config/reference.yaml` (unit `gbp_per_eur`), then `python -m macrodb.cli ingest --series FX.EURGBP.ECB_REF --full` and `build-silver` | Added the ECB EUR/GBP reference rate (1999-01-04 to 2026-12-01, 7,210 rows). GBP/USD = `FX.EURUSD.ECB_REF / FX.EURGBP.ECB_REF`. Reason for a full request: no earlier GBP/USD in the database. |
| ETF OHLCV | edit `config/catalog.yaml` (added `open, high, low, volume` to the `fields` of the ETF entries), then `python -m macrodb.cli ingest --series <210 series ids> --provider yahoo --include-disabled --full` and `build-silver` | Re-fetched full Yahoo history for the 35 verified ETFs (35 requests, 558,281 new bronze rows) so the engine has open/high/low/close/volume. Yahoo is a disabled provider, enabled for this one call on your authorisation. |

Side effect to know: the config edit added the new fields to all 38 `UCITS_ETF` catalogue entries, but only the 35 verified ETFs were fetched.

## 2. Study code (all new, in `research/market_regime/`; nothing in `src/` was changed)
| Script | Role |
|---|---|
| `regime_top3_engine_data.py` | Reads MacroDB (OHLCV, FX, SONIA) and the sealed regime run (read-only). Builds GBP back-adjusted OHLCV bars in the engine's `MarketData` format, the point-in-time adjusted-close versions, the SONIA accrual, regime labels, and a longer return history used only for ranking. Applies the data-cleaning rules (bad zero-volume bars, high/low envelope, calendar intersection, USDV quote-currency change). |
| `regime_top3_selection.py` | Pure functions, no engine. Quarterly decision dates (last London session on or before the 15th of Mar/Jun/Sep/Dec), the walk-forward ranking by annualised excess return or Sharpe (needs 126 same-regime sessions in at least 3 episodes), the static selection from the pre-start training window, and a look-ahead check. |
| `regime_top3_engine.py` | The runner. Defines `ScheduledWeightRule` (signal rule: score = target weight from the selection schedule) and `ScoreWeightSizer` (position sizer: floor(score x 95% x equity / price) whole units), then calls the engine's `run_pipeline` (Backtrader, market orders filled at the next session open, 10 bp commission + 10 bp slippage per side) for portfolios A, B, C, D and D2, each net and gross (0 bp). Writes `config.json`, `target_schedule.csv`, `ranking_audit.csv` and one engine folder per run (`A_net`, `A_gross`, ...). |
| `regime_top3_engine_report.py` | Reads the engine's output and computes the comparison table (Sharpe against SONIA), per-regime results, a block bootstrap, weights held, and a 40-draw random-pick placebo (each draw is a full engine run). Draws the charts. |
| `regime_top3_selection_skill.py` | Diagnostic on the schedule already used: rank correlation between each ETF's past same-regime statistic and its next-quarter return, selected-ETF percentile, quarter-by-quarter result against the S&P 500. Writes `8_*` files. |
| `regime_top3_charts.py` | Chart code from the first (superseded) version; not used for the engine run. |
| `regime_consolidated_report.py` | Builds the consolidated PDF (Parts 1 to 5). Part 2 reuses `regime_research_report.py` through new optional hooks (defaults unchanged); Part 4 reads this run's saved results. Output `research/market_regime/consolidated_report/<stamp>/`. |

## 3. Engine code used (unchanged)
`src/signal_backtest/pipeline.py` (`run_pipeline`), `execution.py` (`ExecutionSpec`, `run_portfolio`), `market.py` (`MarketData`, `PriceConvention`), `inputs.py` (`PointInTimeInputs`, `InputPolicy`, `Universe`), `signals.py` (`SignalDefinition`), `sizing.py` (`SizingSpec`, `validate_targets`), `evaluation.py` (`EvaluationSpec`, required by the pipeline), `reporting.py` (`ReportingSpec`).

## 4. Other repo pieces reused
Sealed run `research/market_regime/actual_runs/20261125T231059Z-6fbd7372` (regime labels in `inputs/historical_labels.parquet`, the 35-ETF identity list); `src/research_reporting` (theme, fonts, chart export); `research/studies.yaml` (study registered).

## 5. Superseded earlier work
`research/market_regime/regime_top3_backtest.py` and its output folder `regime_top3_backtest/20261202T145605Z/` (regime-change rebalancing, custom simulator). Kept unchanged; marked `SUPERSEDED.md`.

Note: the placebo and bootstrap figures in `9_notes.json` come from `regime_top3_engine_report.py`; the final run used 40 placebo draws.

## 6. To reproduce
```
PYTHONPATH=src:. python3 -m research.market_regime.regime_top3_engine            # writes regime_top3_engine_runs/<stamp>/
PYTHONPATH=src:. python3 -m research.market_regime.regime_top3_engine_report research/market_regime/regime_top3_engine_runs/<stamp> 40
```
```
PYTHONPATH=src:. python3 -m research.market_regime.regime_top3_selection_skill research/market_regime/regime_top3_engine_runs/<stamp>
PYTHONPATH=src:. .venv-monthly/bin/python -m research.market_regime.regime_consolidated_report
```
