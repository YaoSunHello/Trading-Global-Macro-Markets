# HMM input-market risk validation

Implemented exploratory test of whether causal HMM probabilities add risk information beyond an all-input matched baseline. No new source collection, ETF universe or portfolio backtest.

- [Executed notebook](../05_hmm_input_risk_validation.ipynb)
- [Protocol](study_plan.yaml), [framework](FRAMEWORK.md) and [execution decisions](execution_plan.yaml)
- [Completed results](experiments/20261204T160310832313Z/RESULTS.md)
- [Primary score table](experiments/20261204T160310832313Z/paired_scores.csv)
- [Warning trade-offs](experiments/20261204T160310832313Z/warning_summary.csv)

The saved run contains 43 original fits, the likelihood-selected reference and all three seed sensitivities. Each variant is calibrated separately at every refit. Primary forecasts use 2,653 common eligible origins. The one-month HMM-augmented variance QLIKE is 0.45911 versus 0.52145 for the matched baseline; high-volatility-event Brier is 0.13528 versus 0.14776. Both adjusted difference intervals include zero: the predeclared joint primary criterion is not met. These are suggestive average improvements, not demonstrated incremental risk-filter reliability.

At the predeclared warning threshold, HMM matched 6 of 8 eligible sustained-risk episodes, versus 7 of 8 for the all-input baseline and rolling-volatility comparator. HMM warnings preceded matched onsets by a median 15 trading days, but had more unmatched alarms. Small event counts and unequal realized warning occupancy preclude a timing-superiority conclusion. The complete threshold curve and missed events matter more than the lag median alone.

Run a new frozen experiment from the repository root:

```sh
PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.risk_filter_validation.run
PYTHONPATH=src:. .venv-hmm312/bin/python -m pytest tests/test_hmm_risk_validation.py tests/test_hmm_research.py tests/test_hmm_horizons.py -q
```

`--reference-only` is an engineering diagnostic and omits seed robustness. The notebook defaults to inspecting the latest completed hash-verified experiment; set `RUN_NEW=True` to refit the full study. Each execution creates a unique directory; incomplete experiments are not treated as completed. Shared numerical contracts live in `src/research_library/risk_validation.py` and are registered in `research/components.yaml`. Frozen runs retain separate fitted calibrators, model posteriors/parameters, source identities, target maturity cutoffs, scores, warning/event ledgers and checksums. Presentation has its own source-bound manifest.

Limitations: historical periods already examined, restated prices, reconstructed availability, missing source archives, retained suspect observations, dependence/overlapping targets, few crises and early warning-threshold unavailability. Other-input tables are descriptive, with no bond-return or investment-performance claim. Numerical results do not constitute research approval. No prospective prediction-capture process or portfolio execution study has been added.
