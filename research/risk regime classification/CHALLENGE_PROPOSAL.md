# Open challenge: can anyone predict the next market regime better than "nothing changes"?

*Draft proposal, 2026-12-06. Research, not investment advice. Not an offer of prizes, employment or money.*

## One-paragraph pitch

I have a frozen machine-learning task with public data and a first run. Five methods (persistence plus four models) were tested. None of the four models beat persistence, with Holm-adjusted p = 1.00 for all. I want to know if someone can do better **without overfitting**. If you can, I want to use your model, and I'll credit you. If nobody can, that is a useful result too.

## The task (frozen, identical to the first run)

> Using only information known at the close of day *t*, predict the sealed rule-based regime on day *t + 21* trading days. Beat "the regime stays as today".

- Classes: Goldilocks, Overheating, Stagflation, Early recession, Late recession.
- Inputs in the starter kit: 10 smoothed features, today's regime, regime age. You may add your own, with the conditions under "Rules".
- Baseline to beat: persistence (54.2% accuracy, 49.4% balanced accuracy).
- Score: paired 0/1-loss difference vs persistence, block bootstrap (63-day primary, 21/126 sensitivity), one-sided 5%. Balanced accuracy, per-class recall and results by year are shown next to it.

## First run to beat (2,970 scored days, Oct 2014 to Oct 2026)

| Method | Accuracy | Balanced acc. | Holm p |
|---|---:|---:|---:|
| Persistence | 54.2% | 49.4% | — |
| Logistic regression | 49.6% | 47.9% | 1.00 |
| Decision tree | 45.1% | 39.0% | 1.00 |
| Random forest | 54.0% | 45.6% | 1.00 |
| Boosted trees | 50.9% | 45.3% | 1.00 |

Known facts to help you: regimes switch about every 35 trading days; 45% of days have a different regime 21 days later; models flag 20% to 39% of calm days falsely; yearly results swing from 23% to 98% error.

## How we keep it honest (the part I care about most)

The history has been examined many times, by me included, so a good score on it alone proves little. Three layers:

1. **Development set (public, labelled):** 2008-01 to 2019-12. Build and tune here only, using chronological folds.
2. **Hidden test (features public, labels withheld by me):** 2020-01 to 2026-11. You submit predictions (or code I can run) once the model is frozen. I score them. Caveat: I have already seen these labels, so this layer is a guard against *your* overfitting, not a clean test of *my* process.
3. **Forward test (the real one):** frozen submissions are scored on regime labels that do not exist yet, for the next 6 months. Only forward results count as evidence.

Anti-overfitting rules:
- Maximum 3 submissions per person or team. The leaderboard shows the count.
- Every submission must disclose how many model configurations were tried. I report a multiple-testing adjustment using the total number tried across all entrants.
- No labels from the test period in training. Refits are walk-forward, quarterly, and use only labels already matured at the refit date.
- A win needs: adjusted p < 0.05 vs persistence on the hidden test, the same sign in at least two-thirds of calendar years, no collapse in Stagflation or Late recession recall, **and** a non-negative result on the forward test.

## Rules

- All features must be point-in-time. List every data source, release date and revision treatment. Revised macro data counts as leakage unless vintage dates are given.
- Do not recompute the labels. They come from a state machine that depends on its own history; use the stored values.
- Other targets are welcome as a second track (change / no change in 21 days, stress flag on in 21 days, shorter or longer horizon), but they must be declared before you see the hidden-test score.
- Negative results are valid entries. "I tried X, Y and Z; here is why they fail" gets listed.
- Credit: named in the write-up and follow-up video. Any collaboration on using a model is a separate, written agreement.

## Starter kit (what to publish)

| Item | Source in this folder | Status |
|---|---|---|
| `features.parquet` (10 features) | `research/hmm_market_timing/three_state_volatility/experiments/20261204T234239795464Z/` | **Check licence first** |
| Regime labels with `pit_reliable` flag | sealed run `20261125T231059Z-6fbd7372` | Export a copy, never edit the sealed run |
| First-run `predictions.parquet`, `results.csv`, `by_year.csv`, `run.json` | `experiments/20261205T105707Z/` | Ready |
| Problem definition and frozen plan | `ML_PROBLEM_DEFINITION.md`, `study_plan.yaml` | Ready, strip internal paths |
| Notebook `01_regime_next_month.ipynb` | this folder | Ready, clear outputs, check paths |
| Scoring script (bootstrap, Holm) | `src/research_library/` | Package standalone, with a test |
| Submission template | new | CSV: `date, p_goldilocks, p_overheating, p_stagflation, p_early_recession, p_late_recession` |

## Before posting: decisions only you can make

1. **Data licence.** The features come from market and macro data providers. Publishing derived series may be restricted. If so, publish normalised features only, or a hashed version, and keep raw series out.
2. **Where to host.** GitHub for code and data, Kaggle or Hugging Face if you want a built-in leaderboard. A GitHub repo with an issues-based submission is the cheapest.
3. **Who scores.** You hold the hidden labels, so you score by hand at first. Say so openly.
4. **Study registry.** `research/studies.yaml` needs an entry for the challenge before the public post, per AGENTS.md.
5. **Prize or none.** I suggest credit only. Money creates incentives to overfit and legal obligations.

## Honest limits to state in the video

- Few regime episodes, so low power. Even a real edge may not reach p < 0.05.
- The label is my own rule-based detector, not an objective truth. Predicting it is not the same as predicting markets.
- A better regime forecast says nothing yet about drawdowns or trading profits.
- Possible answer: "the task as defined is not predictable". That is acceptable.
