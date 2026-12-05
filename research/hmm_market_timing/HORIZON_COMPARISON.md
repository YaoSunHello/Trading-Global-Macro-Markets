# HMM forecast horizons · exploratory comparison

**Use about one month ahead as the provisional research horizon for the next
stage. Keep three months as a challenger. No horizon is yet validated as
reliably superior.** This is a recommendation for the next experiment, not a
portfolio allocation or evidence of lower drawdowns.

The five-state HMM, ten features, preprocessing, training-only state mapping,
1260-observation initial training sample and quarterly refit schedule are
unchanged. The comparison reuses all 43 retained fits from v1. Only the
forecast horizon changes. The original daily/monthly forecasts reproduce to
numerical tolerance on their original samples.

## Results on identical forecast dates

All horizons are scored on the same **2,493 origins, 13 April 2016–4 June
2026**. The future rule-based labels extend through **3 December 2026**.
A trading week/month/quarter/half-year is represented by 5/21/63/126 XNYS
sessions; these are approximate calendar horizons.

Brier loss measures the five-category probability forecast; lower is better.

| Forecast horizon | HMM loss | Today continues | Historical frequencies | Improvement over historical frequencies |
|---|---:|---:|---:|---:|
| Tomorrow | 0.6334 | **0.0497** | 0.7813 | 18.9% |
| One week | 0.6320 | **0.2503** | 0.7813 | 19.1% |
| One month | **0.6901** | 0.8777 | 0.7812 | **11.7%** |
| Three months | **0.7539** | 1.3325 | 0.7834 | 3.8% |
| Six months | **0.7761** | 1.3430 | 0.7861 | 1.3% |

The ranking uses improvement over the **stronger of the two simple
benchmarks**, not the lowest HMM score alone:

- Tomorrow and next week: assuming today's regime continues is far better.
  These horizons are unsuitable for this HMM specification.
- One month: improves on persistence by **21.4%** and historical frequencies
  by **11.7%**. It offers the largest improvement over its stronger benchmark.
- Three months: improves greatly on persistence, but adds only **3.8%** beyond
  historical frequencies.
- Six months: adds only **1.3%** beyond historical frequencies. The forecast
  increasingly resembles long-run averages and offers little extra information.

The original v1 monthly loss was 0.6916 on 2,636 origins. The slightly different
0.6901 here reflects the common-origin restriction needed for a fair
six-month comparison. It is not a model change or revised historical finding.

## Robustness evidence and its limits

The analysis keeps daily calendar gaps, resamples all models together, and
uses 6,000 paired circular moving-block bootstrap draws. The primary block
length is roughly six trading months, with three-month and one-year block
sensitivities. All comparisons share the same sampled calendar blocks.

Ordinary 95% intervals support the monthly average improvement against both
benchmarks. After the predeclared correction for the ten benchmark comparisons,
its improvement against persistence is not conclusive:

| Monthly HMM loss minus benchmark loss | Mean difference | Ordinary 95% interval | Multiplicity-adjusted 99.5% interval |
|---|---:|---:|---:|
| Persistence | -0.1876 | [-0.3494, -0.0247] | [-0.4166, +0.0398] |
| Historical frequencies | -0.0912 | [-0.1375, -0.0470] | [-0.1556, -0.0305] |

Negative differences favor the HMM. The adjusted persistence interval includes
zero. Three- and six-month improvements over historical frequencies are not
conclusive even under ordinary 95% intervals. **None of the five horizons
passes the full predeclared historical support gate.** The same substantive
qualification holds under both alternative block lengths.

Monthly forecasts beat both benchmarks in **7 of 11 calendar-year slices**;
they fail that joint check in 2016, 2022, 2023 and the partial 2026 slice.
The monthly horizon ranks first after excluding any one year, and improves
on both benchmarks in both the 2016–2021 and 2022–2026 periods. These are
stability checks, not independent holdouts: earlier daily/monthly results
were already known across this history.

All 21 offsets of monthly-spaced forecast origins have positive mean skill
against both benchmarks (11.3% median improvement over the stronger benchmark).
Three- and six-month offsets are less consistent and have smaller samples.
Offset samples overlap each other and cannot be treated as independent tests.

One month ranks first in 96.5% of the primary bootstrap resamples. This is a
resampling diagnostic, **not a 96.5% probability of being correct**. Its
ordinary 95% skill-margin interval versus three months includes zero
[-0.0161, +0.1241]. A unique best horizon is not established.

## Predicting changes is harder than scoring the overall backdrop

On the **61 monthly target dates that are actual rule-label transition dates**,
the HMM loss is **0.8562**, versus **1.8689** for persistence and **0.8221**
for historical frequencies. The HMM therefore fails to improve on the simple
frequency forecast on this small change-date subset. Its stronger overall
monthly result does not demonstrate a dependable early-warning system.

The monthly forecast's most-likely category matches the subsequent label on
**43.3%** of common origins, versus **56.1%** for persistence and **26.3%**
for training frequencies. Lower probability loss does not mean a higher
hard-category hit rate: the HMM benefits from expressing uncertainty rather
than making an overconfident categorical bet.

## Recommendation for the next stage

1. Freeze **one-month probabilities** as the primary research candidate, with
   **three-month probabilities** as a challenger fixed in advance. Do not use
   the most-likely HMM label as a proven regime-timing switch.
2. Validate on genuinely new data and test regime-change warning separately.
   Neither selecting this horizon nor the bootstrap creates a fresh holdout.
3. Only then assess a separately specified allocation rule, including cash,
   common-currency total returns, execution lag, turnover, costs and slippage.
   There is no portfolio or drawdown claim from this experiment.

The current answer is therefore **“one month is the best candidate to
investigate next,” not “one month is proven reliable.”** Searching more
horizons on the same history would increase selection risk.

## Retained evidence

- Notebook: `02_hmm_forecast_horizons_v1.ipynb`.
- Pre-outcome plan: `horizon_study_plan.yaml`.
- Completed run: `horizon_experiments/20261204T112019769699Z/`.
- Frozen choices/source/input identities: `spec_frozen.json` and `source/`.
- Full projections and common sample: `forecasts.parquet`, `common_sample.parquet`.
- Scores: `summary_common.csv`, `summary_available.csv`, `by_year.csv`,
  `by_period.csv`, `by_category.csv`, `by_target_transition.csv`,
  `by_transition_window.csv`.
- Robustness: `loss_difference_intervals.csv`, `block_sensitivity.csv`,
  `nonoverlap_offsets.csv`, `leave_one_year_out.csv`, `ranking_uncertainty.csv`.
- Diagnostics: `calibration.csv`, `recommendation.json`, `horizon_comparison.png`.
- Reproduction: `PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.horizon_comparison`.

Stored Yahoo histories are restated and availability is partly reconstructed;
latest original Yahoo raw-response files are absent locally. The unchanged
source release floors, sparse feature rows and economic-label circularity
remain. Bootstrap inference assumes approximate stationarity and does not
capture parameter-fitting or previously performed model-selection uncertainty.
There are few independent economic episodes. No approved research release
or new portfolio backtest is published. Chart fonts are registered from
licensed local assets; notebook prose uses the reader's Jupyter UI font.
