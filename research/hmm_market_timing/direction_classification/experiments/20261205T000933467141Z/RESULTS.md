# Next-month volatility direction: three-state HMM

Fixed labels: decrease below 0.8 times current volatility; increase above 1.2 times; otherwise stable. Smoothed-feature HMM, direct class probabilities from past state-conditional distributions.

| Method | Correct forecasts | Accuracy |
|---|---:|---:|
| Always stable | 1,033 / 2,653 | 38.94% |
| HMM direction | 1,269 / 2,653 | 47.83% |

Accuracy improvement: +8.90 percentage points.
Mean classification-loss difference (HMM minus stable): -0.08896.
One-sided 95% upper bound: -0.00421. Approximate p-value: 0.0430.

H0 rejected: directional accuracy beats always-stable in this exploratory sample.

Correct increase/decrease calls gained: 1,076. False change calls on genuinely stable windows: 840. Net gain: +236 correct forecasts.

## Actual label frequencies

- decrease: 808 (30.5%)
- stable: 1,033 (38.9%)
- increase: 812 (30.6%)

Read confusion_matrix.csv and class_metrics.csv for directional strengths and weaknesses. The primary bootstrap uses 6,000 draws and 63-day blocks; 21/126-day results are retained in significance.csv.

This tests a particular directional classifier against unchanged risk. It does not isolate HMM information from ordinary mean reversion, prove every risk change is detected, or establish trading profitability. Historical source and availability limitations remain.
