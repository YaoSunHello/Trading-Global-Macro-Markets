# HMM input-market risk validation

Exploratory historical study; no portfolio trades or research approval.

The primary comparison uses exactly the same ten detector features, source assets, lookbacks, before-open availability and five SPX risk/trend controls. Only canonical causal HMM probabilities are added.

## Primary one-month forecast result

Lower loss is better. Differences are HMM-augmented minus all-input baseline; negative favors HMM. Adjusted intervals are 97.5% percentile paired block intervals (two co-primary tests), 6,000 draws, block 63.

| Loss | Origins | Baseline | HMM augmented | Difference | Adjusted interval |
|---|---:|---:|---:|---:|---|
| qlike | 2653 | 0.52145 | 0.45911 | -0.06235 | [-0.18939, +0.02095] |
| brier | 2653 | 0.14776 | 0.13528 | -0.01248 | [-0.03391, +0.00513] |

Joint primary criterion: **not passed; incremental forward-risk capability is not demonstrated jointly**. This does not establish economic usefulness or prospective reliability.

## One-week supporting comparison

| Loss | Baseline | HMM augmented | Difference |
|---|---:|---:|---:|
| qlike | 0.57434 | 0.54769 | -0.02665 |
| brier | 0.12143 | 0.11869 | -0.00274 |

## Warning recognition at the predeclared 80th-percentile threshold

Thresholds use prior genuinely OOS mature forecasts, minimum 126 rows; early periods unavailable. Event onset requires five sustained high-volatility observations, with first crossing retained retrospectively. Signals require three observations and never backdate. Threshold quantiles do not guarantee equal realized alarm occupancy; inspect all five trade-off points in warning_summary.csv before claiming timing superiority.

| Warning | Eligible events | Matched | Missed | Median lag, days | Alarm occupancy | Unmatched alarms/year |
|---|---:|---:|---:|---:|---:|---:|
| hmm | 8 | 6 | 2 | -15.0 | 26.5% | 1.72 |
| baseline | 8 | 7 | 1 | -11.0 | 24.6% | 1.52 |
| rv21 | 8 | 7 | 1 | -9.0 | 23.7% | 0.71 |
| below200 | 8 | 4 | 4 | -9.0 | 17.4% | 0.71 |
| ma50_below200 | 8 | 2 | 6 | 12.0 | 17.0% | 0.10 |

Negative lag denotes advance warning. Counts are small; medians omit missed events and must be read together with recall. The event definition favors rolling-volatility comparators. Refit-adjacent entries are flagged, not automatically attributed to genuine market shifts. No statistical timing-superiority claim is made from these point estimates.

## Integrity and robustness

- Original filtered probabilities replayed with maximum absolute error 0.
- State ordering uses mature training risk, deterministic emission-based ties and exact-tie pooling. Runtime permutation checks passed.
- Complete target windows and strictly mature training outcomes enforced. No target price filling; matched before-open SPX controls verified.
- Seed robustness failed refits: 0. All attempted seeds and failures retained; no performance-based selection.
- paired_scores.csv includes one-week results, all retained seed variants, and block lengths 21/63/126. scores_by_year.csv and leave_one_year_out.csv retain period concentration checks.
- Calibration bins, per-origin losses, separate fitted risk-calibration artifacts, event matches, warning ledgers and source/target exclusions remain in this experiment.
- supporting_input_separation.csv covers original price/rate/spread inputs using native observations and appropriate units. It is descriptive, not another set of primary significance tests.

## Limits and next decision

Historical periods have already been inspected in earlier studies; these results are exploratory OOS, not an untouched confirmatory test. Restated prices, reconstructed release clocks, missing original raw archives, source suspect flags, limited crises and overlapping targets constrain conclusions. Intervals condition on fitted predictions; they do not include full re-estimation uncertainty.

A result against the matched feature baseline tests the incremental representation in this HMM, not superiority over every non-HMM sequential model. No allocation alpha, bond diversification result or trading-cost improvement is established. Keep the later same-market exposure/cost test separate. The earlier 2/3-state model grid is not reoptimized here.

Reproduce: `PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.risk_filter_validation.run`

Source experiment: research/hmm_market_timing/experiments/20261204T105839062209Z
Run: research/hmm_market_timing/risk_filter_validation/experiments/20261204T160310832313Z
