# Three-state HMM volatility test

Open [the notebook](../06_hmm_three_state_volatility.ipynb).

[Latest result](experiments/20261204T234239795464Z/RESULTS.md): 2,653 forecasts; HMM QLIKE 0.60639 versus persistence 0.68954. The one-sided bootstrap p-value is 0.2665, so H0 is not rejected at 5%.

The notebook runs the test and shows current volatility, predicted volatility, actual following-month volatility, the loss comparison and increase/stable/decrease interpretation.

Reproduce from the repository root:

```sh
PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.three_state_volatility.run
```

The numerical protocol is in study_plan.yaml, implementation timing in execution_plan.yaml, and separate fitted artifacts and source hashes in each unique experiment directory.
