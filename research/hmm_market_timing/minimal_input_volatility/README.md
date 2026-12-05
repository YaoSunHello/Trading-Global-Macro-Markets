# Daily market inputs versus unchanged volatility

Open [07_hmm_minimal_inputs_volatility.ipynb](../07_hmm_minimal_inputs_volatility.ipynb).

The only comparator is current 21-day variance carried forward. The three-state HMM receives seven daily log-return series, VIX level and three basis-point change series. Target and significance test are unchanged.

[Completed results](experiments/20261204T235532890716Z/RESULTS.md): 2,544 matched forecasts, June 16, 2016 through October 30, 2026, with target outcomes through December 1, 2026. Persistence average QLIKE is 0.69763; HMM is 0.64537. Approximate one-sided bootstrap p-value is 0.3641: H0 is not rejected at 5%.

No explicitly missing return/change inputs are filled. Initial training requires 1,260 complete rows, which determines the first eligible date; conservative gap screening removes additional rows. Both methods are scored on the same dates. The input calendar approximation, restated data and reconstructed release timing remain documented in the plan and artifacts.

Run a new experiment:

```sh
PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.minimal_input_volatility.run
```
