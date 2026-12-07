# Risk Regime Classification — ML Problem Definition

> **Revision note (2026-12-05).** The label changed from "realized vs ex-ante volatility direction" to **the rule-based market regime** produced by the sealed market-regime detector (v1.2). Every changed section is tagged **[CHANGED]**; sections tagged **[UNCHANGED]** are as before. The previous volatility-direction label is kept in the last section for reference and as an optional secondary comparison.

**Status: research target approved by the owner on 2026-12-05 (exploratory run only; not authorization for live trading).** Frozen choices: primary target = 5-class regime 21 sessions ahead; benchmark = persistence; inputs = the 10 features + today's regime + regime age. The frozen plan is `study_plan.yaml`; the test is `01_regime_next_month.ipynb`. The change flag is reported as a by-product (change recall and false-alarm rate) rather than as a separate model; the stress-flag target is deferred to keep the first run simple.

## Research question **[CHANGED]**

> Using information available today, can we predict which rule-based market regime the market will be in 21 trading days from now—more accurately than assuming it stays in today's regime?

Secondary questions, same data and models:

1. Will the regime **change** over the next 21 trading days? (binary: change / stay)
2. Will the detector's **stress flag** be on in 21 trading days? (binary: stressed / not stressed)

The first question is the main test. The second and third tie the work back to downside-risk management, which was the motivation for this study.

## What one observation means **[CHANGED]**

Each row is one trading day, with the forecast made just after the close.

| Part of the row | Contents |
|---|---|
| Inputs, known then | The 10 smoothed detector features, plus today's regime and how many sessions it has lasted |
| Target, observed later | The sealed detector's regime label 21 trading days later |
| Forecast | One predicted regime and preferably class probabilities |

Illustrative rows:

| Today's regime | Days in regime | Market indicators | Regime 21 days later | Target |
|---|---:|---|---|---|
| Goldilocks | 80 | Today's readings | Goldilocks | Goldilocks |
| Goldilocks | 12 | Today's readings | Early recession | Early recession |
| Late recession | 140 | Today's readings | Goldilocks | Goldilocks |

The future regime is used only to build the label. It must never enter the predictors.

## Where the labels come from **[CHANGED]**

- Source: the sealed market-regime run (`research/market_regime/actual_runs/20261125T231059Z-6fbd7372`) and its detector (`spec.py` v1.2, semantics 1.2-S1). **Read-only. No sealed file or hash-pinned code is edited.**
- The detector was never fitted to ETF returns or to this study's target, so the label is independent of the classifiers.
- **Use the stored point-in-time labels. Do not recompute them.** The detector is a state machine (dead-band, 5-session dwell, stress hysteresis), so a label depends on its own history.
- Keep only rows where `pit_reliable` is true. Drop `UNDEFINED` rows (warm-up of about 504 sessions and any invalid-input days) and rows with reconstructed inputs.
- The target uses the **confirmed** `regime` column, not `regime_raw`. `regime_raw` is the unsmoothed daily reading before the dwell rule.

Classes: GOLDILOCKS, OVERHEATING, STAGFLATION, EARLY_RECESSION, LATE_RECESSION. **Open check before modelling:** count the sessions and the episodes in each class. If a class has too few episodes (the study's existing rule uses 8), merge or report it separately; decide this before seeing any model results.

## Target definition **[CHANGED]**

```text
target(t) = regime(t + 21 trading days)       # primary, 5 classes
change(t) = 1 if regime(t + 21) != regime(t)  # secondary
stress(t) = stressed flag at t + 21           # secondary
```

The horizon stays at 21 trading days so the work stays comparable with the earlier HMM study. No class thresholds exist any more, so there is nothing to tune on the label.

## Input matrix **[CHANGED]**

Same 10 smoothed features as before, so the earlier study stays comparable:

```text
X = [
    S&P 500 trend, Nasdaq trend, cyclical/defensive, copper/gold,
    breakeven inflation, oil trend,
    VIX stress, interest-rate stress, oil-volatility stress, credit-spread stress,
    today's regime (one-hot, 5 columns),
    sessions since the last regime change
]
```

Why the change in the last two columns: the old label was relative to current volatility, so current variance was included. The new label is relative to today's regime, so today's regime and its age play the same role. Without them the model has to rediscover the regime from the features. With the old "current variance" column removed, the S&P 500 variance is not needed. It can be added back as an optional extra.

Today's regime and its age are computed only from information available at time t, so they do not leak the future.

## Benchmark **[CHANGED]**

- **Primary benchmark: persistence.** Predict that the regime in 21 days equals today's regime. It replaces "always stable".
- For the change flag, the benchmark is "always no change". For the stress flag, it is "stress stays as today".
- Expectation written before the run: persistence would be strong because of the 5-session dwell. **Observed in the first run: regimes switch about every 35 sessions on average, 45% of days have a different regime 21 sessions later, and persistence is right only about 54% of the time.** So the benchmark is weaker than assumed, and the models still did not beat it. A null result is a legitimate finding.
- Optional reference: a one-line rule model that uses only today's regime plus the G, I and S scores and how close they are to the dead-band. If the classifiers cannot beat this, they have learned nothing beyond the rule.
- The earlier three-state HMM has no named regimes, so it cannot be compared with this label directly. It stays as a historical reference only.

## Prediction each classifier produces **[CHANGED]**

```text
P(Goldilocks)      = 0.55
P(Overheating)     = 0.10
P(Stagflation)     = 0.05
P(Early recession) = 0.25
P(Late recession)  = 0.05

Predicted class = Goldilocks
```

The probabilities sum to one. The predicted class is the largest probability, with a fixed tie-breaking rule.

## First set of models **[UNCHANGED]**

| Model | What it tests |
|---|---|
| Multinomial logistic regression | Whether a simple linear combination of indicators is sufficient |
| Shallow decision tree | Whether a few understandable thresholds identify regime changes |
| Random forest | Whether nonlinear interactions improve prediction |
| Gradient-boosted trees | Whether combining successive small decision rules improves prediction |

One fixed, modest configuration per model. No large hyperparameter search.

## Training without looking ahead **[CHANGED]**

Chronological order only. No random train/test split. At each quarterly refit:

```text
1. Collect inputs available before the refit.
2. Keep training rows whose regime 21 days later has already been observed.
3. Keep only point-in-time-reliable, non-UNDEFINED rows.
4. Fit preprocessing on training data only.
5. Train every classifier on exactly the same eligible rows.
6. Predict the next quarter without retraining on those outcomes.
7. Move forward and repeat.
```

The 21-day label-availability rule is unchanged. Added: the label of a training row is the regime 21 days later, and that regime was itself decided by a trailing-window state machine, so use only labels in the stored run that were available at the refit date.

If we later tune parameters, tuning must happen inside earlier chronological training folds, with overlapping 21-day label windows excluded across the training/validation boundary.

## Primary performance measure **[CHANGED]**

```text
Classification loss:  0 = correct prediction, 1 = incorrect prediction
Daily difference:     model loss − persistence loss
```

For every model:

```text
H0: Expected difference >= 0   (does not improve on persistence)
H1: Expected difference < 0    (improves on persistence)
```

The paired block-bootstrap is unchanged: 6,000 resamples, primary block length 63 trading days, one-sided 5% level, fixed 21- and 126-day block sensitivities, Holm adjustment across classifiers.

**Added caveat:** regime changes are rare and come in a small number of episodes, so the effective sample size is closer to the number of episodes than the number of days. Report the number of regime changes and episodes in the test period next to every p-value. Report balanced accuracy or macro-F1 as well as accuracy, because accuracy alone is dominated by the long calm regimes.

## Final results table **[CHANGED]**

| Model | Accuracy | Balanced accuracy | Improvement over persistence | Adjusted p-value | Recall of changes | False-alarm rate |
|---|---:|---:|---:|---:|---:|---:|
| Persistence | … | … | — | — | 0% | 0% |
| Logistic regression | … | … | … | … | … | … |
| Decision tree | … | … | … | … | … | … |
| Random forest | … | … | … | … | … | … |
| Boosted trees | … | … | … | … | … | … |

Also show a per-class recall table and results by year, so one exceptional episode (for example 2008 or 2020) does not dominate the conclusion.

## Experiment definition **[CHANGED]**

One dataset, one horizon (21 days), one rule-based label from the sealed detector, four supervised classifiers, one primary benchmark (persistence).

This tests whether the next-month regime, and in particular a regime *change*, is predictable. It does not show that the detector's regimes are "true", and it does not by itself show a trading benefit. The later link to downside risk (do the warned regimes have worse drawdowns?) is a separate test. Because the history has already been examined, the comparison remains exploratory.

## Reuse-first record (AGENTS.md) **[ADDED]**

- **Reused:** sealed regime run labels (read-only), `research/market_regime/spec.py`, the HMM-study block bootstrap and Holm code, and the 10 smoothed features.
- **Data gaps to confirm** with `macrodb catalog-report` / `assess-data`: label coverage dates, share of `pit_reliable` rows, class and episode counts. No new data download is needed.
- **New:** the 21-day-ahead regime target, the regime-age feature and the persistence benchmark. Put them in a shared module with tests, and add a `research/studies.yaml` entry before any run.
- Freeze the hypothesis, label source and hash, feature order, seeds and refit schedule before looking at outcomes.

## Previous labeling (kept for reference) **[SUPERSEDED]**

Volatility direction: `ratio = future 21-day realized volatility / current 21-day realized volatility`; below 0.80 is DECREASE, 0.80 to 1.20 is STABLE, above 1.20 is INCREASE; benchmark "always stable". It remains available as an optional secondary label, since it measures risk more directly than the regime does.
