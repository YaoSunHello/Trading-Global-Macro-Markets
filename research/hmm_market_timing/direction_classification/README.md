# Next-month risk direction

Open [08_hmm_risk_direction.ipynb](../08_hmm_risk_direction.ipynb).

[Completed results](experiments/20261205T000933467141Z/RESULTS.md): 2,653 forecasts, three hidden states, existing smoothed features. Labels are decrease / stable / increase using the fixed 0.8–1.2 relative-volatility band. Only benchmark: always stable.

HMM accuracy is **47.83%**, versus **38.94%** for always stable: **+8.90 percentage points**, or 236 additional correct forecasts. The primary one-sided paired block-bootstrap test passes at 5%: p=0.0430, 63-day blocks. The result is **borderline and not robust to the longer block choice**: p=0.0742 with 126-day blocks (21-day sensitivity p=0.0268).

The model correctly calls 1,076 increase/decrease windows but falsely calls change in 840 actually stable windows. Stable recall is only 18.7%, versus 69.2% for decreases and 63.7% for increases. Read the confusion matrix alongside aggregate accuracy. These windows overlap and are not independent events.

This is a new direction-probability mapping, not a relabeling of the prior point forecast. For each original fit, it estimates the state-weighted empirical distribution of completed future variance, queries today's relative-volatility boundaries and blends by current filtered state probabilities. No HMM refitting or new source collection was needed.

Historical periods and earlier descriptive label tables have been inspected. The result is exploratory evidence against this narrow unchanged-risk benchmark, not proof of unique HMM information or a trading edge. No additional model/threshold search was run.

```sh
PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.direction_classification.run
```
