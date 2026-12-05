# Minimally transformed inputs: HMM versus persistence

Forecasts: 2,544. Three states. Target: next 21 trading days.

| Method | Average QLIKE loss |
|---|---:|
| Current volatility persists | 0.69763 |
| HMM with daily market movements | 0.64537 |

Mean difference: -0.05226.
One-sided 95% upper bound: +0.14947.
Approximate bootstrap p-value: 0.3641.

H0 not rejected: an HMM improvement over unchanged volatility is not established.

Inputs: seven native daily log-return series, VIX level, three yield/spread changes in basis points. No rolling indicators or additional forecasting regression.

Successful refits: 42. Failed refits: 0. Missing inputs/targets are excluded identically for both scores.

Primary bootstrap: 6,000 draws, 63-day blocks. Significance.csv retains the predeclared 21/126-day sensitivity checks.

Sources: exact retained Yahoo/FRED observations, original release clocks, after-close decisions. Revised history and reconstructed availability remain limitations. Gap handling is conservative; see transformation_audit.csv.
