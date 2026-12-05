# Risk Regime Classification — ML Problem Definition

## Research question

> Using information available today, can we predict whether S&P 500 volatility over the next month will increase, decrease or remain broadly stable—more accurately than always predicting stable?

## What one observation means

Each row represents one trading day, with the forecast made just after the market close.

| Part of the row | Contents |
|---|---|
| Inputs, known then | Cross-market indicators and current S&P 500 volatility |
| Target, observed later | Increase, stable or decrease over the following 21 trading days |
| Forecast | One predicted class and preferably three class probabilities |

Illustrative rows:

| Current volatility | Market indicators | Future volatility | Target |
|---:|---|---:|---|
| 12% | Today’s equity, credit, inflation and stress readings | 18% | Increase |
| 20% | Today’s readings | 21% | Stable |
| 25% | Today’s readings | 15% | Decrease |

The future-volatility column is used to construct the label. It must never enter the predictors.

## Target definition

We keep the existing calculation:

```text
Current variance:
    Annualized sum of squared returns over the previous 21 trading days.

Future variance:
    Annualized sum of squared returns over the following 21 trading days.

Volatility:
    Square root of variance.
```

Then:

```text
ratio = future volatility / current volatility

ratio < 0.80           -> DECREASE
0.80 <= ratio <= 1.20  -> STABLE
ratio > 1.20           -> INCREASE
```

These bands stay fixed across every model. We should not adjust them to make a particular classifier perform better.

## Input matrix

For the first comparison, use our existing smoothed features, rather than simultaneously testing multiple input designs.

```text
X = [
    S&P 500 trend indicator,
    Nasdaq trend indicator,
    cyclical/defensive equity indicator,
    copper/gold indicator,
    breakeven inflation indicator,
    oil trend indicator,
    VIX stress indicator,
    interest-rate stress indicator,
    oil-volatility stress indicator,
    credit-spread stress indicator,
    current S&P 500 variance
]
```

That gives 11 input columns.

Including current variance is important: the label describes a change relative to current risk. Our existing HMM direction mapping already uses current variance when determining its classification boundaries.

The supervised models receive these observations directly. They do not need the HMM’s hidden-state probabilities for this first comparison.

## Prediction each classifier produces

```text
P(decrease) = 0.20
P(stable)   = 0.25
P(increase) = 0.55

Predicted class = INCREASE
```

The probabilities must sum to one. The predicted class is the largest probability, using a fixed tie-breaking rule.

Unlike the HMM, these classifiers learn the connection between the inputs and the direction labels directly.

## First set of models

| Model | What it tests |
|---|---|
| Multinomial logistic regression | Whether a simple linear combination of indicators is sufficient |
| Shallow decision tree | Whether a few understandable thresholds identify risk changes |
| Random forest | Whether nonlinear interactions improve prediction |
| Gradient-boosted trees | Whether combining successive small decision rules improves prediction |

Our existing three-state HMM can remain a reference result. Always stable remains the main benchmark.

For a quick first pass, use one fixed, modest configuration per model. A large hyperparameter search would turn this into a different—and more selection-sensitive—exercise.

## Training without looking ahead

Preserve chronological order. No random train/test split.

At each quarterly refit:

```text
1. Collect inputs available before the refit.

2. Keep training rows whose following 21-day outcome
   has already finished and become available.

3. Fit preprocessing on training data only.

4. Train each classifier using exactly the same eligible rows.

5. Predict the next quarter, without retraining on those outcomes.

6. Move forward and repeat.
```

For example, a row dated yesterday cannot yet be a labeled training example: its next-month outcome is still unknown.

If we later tune parameters, tuning must happen inside earlier chronological training folds, with overlapping future-label windows excluded across the training/validation boundary.

## Primary performance measure

Keep the same simple objective as the latest study:

```text
Classification loss:
    0 = correct prediction
    1 = incorrect prediction

Daily difference:
    model loss − always-stable loss
```

For every model:

```text
H0: Expected difference >= 0
    The classifier does not improve on always stable.

H1: Expected difference < 0
    The classifier improves on always stable.
```

Use the same paired block-bootstrap procedure:

- 6,000 resamples.
- Primary block length: 63 trading days.
- One-sided significance level: 5%.
- Fixed 21- and 126-day block sensitivities.

Because we are testing several classifiers, we also need a multiple-testing adjustment, such as Holm’s method. Otherwise, testing more models increases the chance of finding an apparently significant winner by luck.

## Final results table

| Model | Accuracy | Improvement over stable | Adjusted p-value | Increase recall | Stable recall | Decrease recall |
|---|---:|---:|---:|---:|---:|---:|
| Always stable | … | — | — | 0% | 100% | 0% |
| Logistic regression | … | … | … | … | … | … |
| Decision tree | … | … | … | … | … | … |
| Random forest | … | … | … | … | … | … |
| Boosted trees | … | … | … | … | … | … |

The class-specific columns matter. Our HMM improved overall accuracy partly by predicting changes frequently, while correctly identifying relatively few stable windows. We want to see whether another classifier produces a better balance.

Retain results by year, so one exceptional episode does not dominate the conclusion.

## Experiment definition

One dataset, one horizon, one labeling rule, four supervised classifiers and one primary benchmark.

This tests next-month risk direction, rather than whether a model has discovered the market’s “true” hidden regimes. Since we have already examined this historical period, the comparison remains exploratory.
