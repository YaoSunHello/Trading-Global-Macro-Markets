# HMM paired, timing and parameter diagnostics

**No statistically significant incremental portfolio benefit was found over
matched historical-frequency probabilities.** Defensive probability shifts
are often late, particularly after troughs, but the timing audit cannot
attribute the full return shortfall versus SPY to detection latency. Changing
the state count or estimation window does not uncover a reliable positive edge.

These are exploratory historical results, using the owner's original
35-ETF native-currency approximation with FX intentionally omitted. They are
not an actual base-currency unhedged-account backtest or an alpha finding.

## 1. Paired comparison that isolates probabilities

Both portfolios have exactly the same 50% SPY core, evolving training-only
regime sleeves, monthly formation schedule, 4pp no-trade band, one-valuation
execution lag, 10bp transaction friction, cash proxy and volatility guardrail.
Only the five regime probabilities differ.

The primary static baseline freezes probabilities estimated in the initial
pre-April-2016 training period. It never uses full-sample frequencies. A
secondary baseline updates frequencies at each training refit. All comparisons
use the same **2,668 observations, 13 April 2016–24 November 2026**.

| Capped strategy | Annual growth | Max drawdown | Sharpe | Sortino |
|---|---:|---:|---:|---:|
| Original HMM: five states, expanding history | 8.00% | -13.52% | 0.642 | 0.874 |
| Fixed initial historical probabilities | 8.14% | -14.04% | 0.670 | 0.912 |
| Expanding historical probabilities | 8.23% | -14.31% | 0.676 | 0.921 |

Use daily cash-excess returns. Sortino downside deviation includes all valid
observations, with zero cash-excess return as the minimum acceptable return.
A paired circular moving-block bootstrap uses 6,000 draws and a primary block
of 63 XNYS rows; 21 and 126 rows are sensitivity checks. Missing calendar rows
remain paired and unavailable rather than being fabricated.

| Original HMM minus fixed probabilities | Difference | Marginal 95% interval | Adjusted 97.5% interval* |
|---|---:|---:|---:|
| Sharpe | -0.0276 | [-0.0854, +0.0236] | [-0.0922, +0.0302] |
| Sortino | -0.0378 | [-0.1226, +0.0338] | [-0.1335, +0.0429] |

*Bonferroni adjustment for the two primary ratio comparisons. All intervals
include zero. The point estimates favor the simpler baseline; the test does
not prove exact equality or establish significant HMM inferiority. The
conclusion is **no demonstrated positive incremental edge**. Alternative block
lengths do not change it.

With the volatility cap removed from both strategies, HMM Sharpe is **0.700**
versus **0.728** for static probabilities; Sortino differences also include
zero. The uncapped HMM CAGR is **10.77%**, versus **11.07%** for static
probabilities. The expanding-frequency uncapped comparison is approximately
flat on risk-adjusted measures, also with intervals spanning zero.

This is a paired percentile block-bootstrap test, **not the exact studentized
Ledoit–Wolf procedure**. [Ledoit and Wolf's method](https://www.ledoit.net/jef2008_abstract.htm)
is a relevant reference for dependence-aware Sharpe-difference inference.
Here the bootstrap conditions on realized strategy returns; it does not
re-estimate every model inside each draw. Approximate centered-bootstrap tail
measures are retained as diagnostics, not exact studentized p-values. A Sharpe
or Sortino advantage would not automatically establish market/factor alpha.

## 2. Transition timing

Price turns are defined retrospectively by alternating **10% SPY reversals**,
with a 20% sensitivity. Each pivot retains its later confirmation date; no
pivot is supplied to a trading rule. Pre-2016 SPY history initializes the
reversal algorithm so the evaluation boundary cannot manufacture a turn.
Recent pivots have explicit follow-up/censor flags.

Never compare numeric hidden-state IDs across refits: their labels can
permute. We examine named economic-category changes and, separately,
combined probability of stagflation/early recession/late recession crossing
50%. These names are a semantic diagnostic, **not actual portfolio exposure**;
a recession-labeled sleeve can still hold equities selected from training data.

For each peak seek a defensive entry; for each trough seek a risk-on entry.
If already in that state, use the most recent unused entry within the preceding
63 trading days; otherwise use the first subsequent entry within 63 days.
Each shift can be matched once. Positive lags mean a later response.

| Raw probability-crossing diagnostic | Matched turns | Average signed lag | Median lag |
|---|---:|---:|---:|
| Defensive entry after market peaks | 6 of 8 | **12.3 trading days later** | 12 |
| Risk-on entry after market troughs | 7 of 7 | **29.7 trading days later** | 38 |

The two unmatched peaks already had the desired defensive state; the one-time
matching rule does not reuse an older entry. They are not automatically missed
crash warnings. The final October 2026 peak has limited follow-up, explicitly
flagged; the raw crossing was observed, while the additional persistence
version remained unmatched at the endpoint.

A five-consecutive-observation confirmation diagnostic gives 14.2-day mean
peak lag among five matches and 36.3-day mean trough lag among four matches.
**That added confirmation rule is not part of the portfolio.** Several shifts
are unmatched under that stricter diagnostic; do not present its conditional
averages as averages over all turns.

Examples using the raw probability crossing:

- February 2020 peak → defensive entry **5 trading days later**.
- March 2020 trough → risk-on entry **40 trading days later**.
- January 2022 peak → defensive entry **14 trading days later**.
- October 2022 trough → risk-on entry **38 trading days later**.

Nearest named-category changes occur about 7.1 trading days after peaks and
7.7 after troughs on average. This is a different diagnostic: some category
changes lead the pivot, and many are not defensive/risk-on switches.

The 20% reversal sensitivity has only two peaks and two troughs. Raw crossing
lags average 9.5 and 39 days respectively. Small sample sizes and hindsight
matching prevent a dependable population-level timing claim.

Monthly trading cadence adds a separate potential delay: the next scheduled
formation follows a diagnostic shift by 10.9 trading days on average, and its
next-valuation fill by 11.9. These are **potential scheduled fills**, not actual
order delays: no-trade bands may suppress orders and daily risk reductions can
occur earlier. Do not add this mean to the pivot mean as a measured total lag.

## 3. Does latency explain the roughly 3.4pp growth gap?

Uncapped SPY compounds at approximately **14.17%**, versus **10.77%** for the
uncapped HMM portfolio: about **3.40 percentage points annually**.

Slow risk-on re-entry is consistent with missed rebounds. It does not prove
causality or quantify how much of that gap it causes. The HMM portfolio also
holds a non-SPY sleeve and sometimes cash, incurs more trading costs, and is
not designed to maintain SPY's exposure.

Retrospective additive log-return accounting gives:

| Calendar bucket | Contribution to annual log-growth difference, HMM minus SPY |
|---|---:|
| First roughly three months after peaks | +3.98pp |
| First roughly three months after troughs | -3.39pp |
| Other dates | -3.61pp |
| Total | **-3.03pp** |

These are additive **log-growth** contributions, not additive CAGR components.
Overlapping post-turn windows are assigned to the latest pivot. The favorable
post-peak contribution and losses elsewhere illustrate the protection/rebound
trade-off; they do not identify a latency-only counterfactual. Notably, the
matched static-probability portfolio already earns less than SPY without
requiring HMM detection latency to explain that entire difference.

## 4. Parameter sensitivity

Freeze a grid of **two or three latent states × trailing three or ten years**.
Keep the one-month forecast, refit dates, three seeds, feature order and all
portfolio/sleeve settings unchanged. The original five-state expanding model
is the reference. New fits allow up to 1,000 EM iterations, fixed in advance;
there is no test-return-based seed selection or replacement of failed fits.

All **172 new refits / 516 seeded attempts** satisfy the existing convergence
check. Convergence is an engineering diagnostic, not evidence of predictiveness.
The numeric states still map softly to the same five economic labels.

| Capped portfolio specification | Annual growth | Sharpe | Sharpe minus static baseline |
|---|---:|---:|---:|
| Five states, expanding · reference | 8.00% | 0.642 | -0.0276 |
| Two states, trailing three years | 8.03% | 0.646 | -0.0233 |
| Three states, trailing three years | 7.82% | 0.621 | -0.0487 |
| Two states, trailing ten years | 8.18% | 0.666 | -0.0038 |
| Three states, trailing ten years | 8.03% | 0.650 | -0.0199 |
| Fixed initial frequencies | 8.14% | 0.670 | — |

No model has a statistically significant positive Sharpe or Sortino difference
versus the static baseline, even before the wider sensitivity-family correction.
Differences can be negative; this does not support parameter-searching until
a favorable specification appears.

Early nominal ten-year windows contain fewer usable years because complete
features begin in 2011. A separate **15 April 2021–24 November 2026** comparison
starts when the full nominal ten-year window lies after feature inception.
All HMM Sharpe differences remain negative there. The three-year/three-state
variant is nominally worse under marginal 95% intervals in that secondary
slice; it is not a clean independent or multiplicity-free finding.

To isolate HMM settings, ETF sleeve ranks remain the original expanding,
training-only ranks across variants. We did not simultaneously change the
asset-ranking lookback. Models, training hashes, preprocessing scopes, feature
orders, seeds and soft maps are separately retained for every refit.

## Conclusion and evidence

The paired test reinforces the simpler interpretation: **the tested HMM has
not added a reliable portfolio edge beyond training-derived regime sleeve
weights and ordinary historical regime frequencies**. Late re-entry is a
plausible weakness, but not a demonstrated explanation for all of the SPY gap.
The tested window/state alternatives do not rescue the result.

No original study is overwritten. The original capped and uncapped v2 curves
replay to numerical tolerance. The initial diagnostic run is retained; the
final run corrects turning-point boundary initialization, adds raw-versus-
confirmed crossing disclosure and explicit censor fields. No fitting,
portfolio or reversal thresholds were retuned in response.

- Final run: `diagnostic_experiments/20261204T122807124365Z/`.
- Notebook: `04_hmm_paired_timing_sensitivity.ipynb`.
- Frozen plan: `diagnostic_study_plan.yaml` and run `spec_frozen.json`.
- Paired evidence: `paired_ratio_tests.csv`, `portfolio_summary.csv` and curves.
- Timing: `price_pivots.csv`, `timing_matches.csv`, `timing_summary.csv`,
  `formation_delay.csv`, and `hmm_*_shift_events.csv`.
- Attribution: `gap_daily.csv`, `gap_by_window.csv`, `gap_by_spy_direction.csv`.
- Sensitivity: per-variant probabilities/targets, 172 separate fitted NPZ files,
  per-variant fitted-model metadata, `fit_window_audit.csv`,
  `full_ten_year_subperiod.csv` and strict-subperiod ratio tests.
- Presentation: `presentation-v2/`, with a separate input/artifact manifest.

Reproduce:
`PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.diagnostics`.

No new data were downloaded and no immutable research release was published.
FX omission, original source/adjustment concerns, retrospective universe and
model choices, limited market cycles and conditional bootstrap inference still
limit applicability. No actual unhedged-account or live-trading claim follows.
