# Three-state HMM volatility forecast

Forecasts: 2,653. Target: next 21 trading days.

| Method | Average QLIKE loss |
|---|---:|
| Current volatility persists | 0.68954 |
| Three-state HMM | 0.60639 |

Mean difference (HMM minus persistence): -0.08315.
One-sided 95% upper bound: +0.10699.
Approximate paired-block bootstrap p-value: 0.2665.

H0 not rejected: lower average forecasting loss has not been established.

Primary block length: 63 trading days; 6,000 draws. See significance.csv for the fixed 21/126-day sensitivity checks.

Forecasts are produced after close plus one minute; features preserve their original release lags. Current volatility includes the final observed close. Future targets use complete actual price windows.

Source: retained Yahoo/FRED history. Restated data and reconstructed availability remain limitations.
