# Probability-weighted ETF construction · preliminary native-currency check

**The framework reduces maximum drawdown, but fails the full precommitted
success criteria. It does not yet establish additional investment value from
HMM probabilities.** A simpler volatility-capped SPY control produces both
higher growth and lower drawdown in this experiment.

Per the owner's instruction, use the original ETFs' observed adjusted-price
percentage returns in their native trading currencies. There is **no FX
conversion** and no replacement US ETF universe. This is a synthetic
native-currency return approximation, not the base-currency performance of
an actual unhedged portfolio. FX valuation remains deferred.

## Frozen construction

The plan is `v2_study_plan.yaml`, frozen with code and input identities before
portfolio curves were produced. Constants were not changed after results:

- 50% SPY core plus 50% tactical sleeve. Blend five regime portfolios using
  the one-month HMM probabilities. The three-month horizon is a fixed challenger.
- At each original HMM refit, rank ETFs within each regime by excess Sharpe
  using only completed returns within that training window. Require 250
  observations and three regime episodes; select three equally weighted ETFs.
  Insufficient eligible funds produce a cash sleeve. No full-history winners.
- Review every 21 shared valid valuation observations; rebalance if the largest
  absolute target-versus-drifted weight difference exceeds four percentage points.
- Estimate risk from the past 21 shared returns with a 10% annual volatility
  ceiling. Scale the whole target, including the core, into cash. Between
  formations permit only lagged risk reductions; re-risk at formation only.
- Next-valuation-close target fills. Existing weights earn the return through
  the fill date; new weights earn subsequent returns. Fractional normalized
  holdings, no leverage or shorting.
- 5bp commission plus 5bp modeled slippage per dollar bought or sold. Fixed
  25bp and 50bp combined-cost scenarios are diagnostics, not fitted assumptions.

The main current-label comparator uses the same ETF universe, training ranks,
formation cadence, band, lag and costs, but selects the current rule-regime
sleeve without the core or volatility overlay. It is a transparent matched
comparator, not a reproduction of the missing older GBP top-three backtest.

## Data and common window

Reuse the original 35 identity-verified ETFs. Three previously unverified
identities remain excluded. Newer funds can enter only when their past
observations satisfy eligibility; the whole sample is not truncated to their
inception.

All strategies use **2,668 identical valuation observations, 13 April 2016 to
24 November 2026**. The saved 25 November SPY bar was unfinished, so there is
no December coverage in this portfolio run.

The three evaluation dates with invalid expected ETF prices are omitted from
all strategies: 24 October 2025, 22 December 2025 and 6 March 2026. The actual
price ratios between surrounding observed endpoints retain the cumulative
return over those gaps, and cash accrues over the full interval. An earlier
training date, 3 October 2013, is omitted under the same rule. There is no
interpolation or wealth reset. Cadence and lookbacks are consequently
approximately monthly, not precisely 21 XNYS dates around those omissions.

Native market closes are valued as-of each US close. Genuine native holidays
retain the last observed final mark. This is a lagged normalized-index fill
approximation; real asynchronous exchange execution is not simulated. The
existing US bill return is a common synthetic cash-yield proxy, rather than
separate currency-specific cash accounts.

## Main results after modeled costs

| Strategy | Net annual growth | Max drawdown | Time below prior peak | Sharpe | Calmar | Annual turnover* |
|---|---:|---:|---:|---:|---:|---:|
| One-month HMM blend + core + risk cap | 8.00% | -13.52% | 87.41% | 0.642 | 0.592 | 328% |
| Current-rule top-three | 8.88% | -15.66% | 87.52% | 0.549 | 0.567 | 945% |
| SPY buy-and-hold | 14.17% | -33.72% | 84.48% | 0.700 | 0.420 | 9% |

*Turnover is total purchases plus sales divided by pretrade wealth, annualized.
A complete sale and reinvestment counts twice. SPY includes its initial purchase.

The blend cuts maximum drawdown by roughly **60% relative to SPY**, and
improves Sharpe and Calmar relative to current-rule top-three allocation.
However, its growth trails both main benchmarks, and its fraction of time
below the previous peak is higher than SPY's. The longest underwater duration
is 488 shared observations for both the blend and SPY, versus 489 for the rule
portfolio. Shallower losses have not delivered faster recovery here.

## Attribution and horizon controls

| Diagnostic control | Net annual growth | Max drawdown | Sharpe | Calmar |
|---|---:|---:|---:|---:|
| Monthly blend without volatility cap | 10.77% | -27.06% | 0.700 | 0.398 |
| SPY with the same volatility guardrail | **8.91%** | **-12.30%** | **0.675** | **0.725** |
| Three-month blend with core and cap | 8.24% | -13.79% | 0.671 | 0.598 |

The cap materially changes risk and growth. Capped SPY beats the monthly
blend on growth, maximum drawdown, Sharpe and Calmar, with lower turnover.
This weakens attribution of the protection to the HMM. The comparison is
not a full factorial causal attribution study.

The three-month challenger is slightly better on growth and Sharpe, slightly
worse on maximum drawdown. We do not select it after inspecting these results
or rewrite the original one-month forecasting conclusion.

## 2020 and 2022

| Year | Strategy | Year return | Within-year max drawdown |
|---|---|---:|---:|
| 2020 | Monthly HMM blend | +6.41% | -13.49% |
| 2020 | Current-rule top-three | +26.96% | -15.66% |
| 2020 | SPY | +18.33% | -33.72% |
| 2022 | Monthly HMM blend | -12.12% | -13.52% |
| 2022 | Current-rule top-three | -4.37% | -12.12% |
| 2022 | SPY | -18.18% | -24.50% |

The blend protects against SPY drawdowns in both years, but captures less of
the 2020 rebound and loses more than the rule portfolio in 2022. Year and
persistent-regime-episode drawdowns start with wealth at entry into that
period; they differ from drawdown measured from a peak in a previous year.
Every persistent rule episode is retained in `by_regime_episode.csv`.

The blend's annualized return advantage over the rule portfolio is positive
when 2020 is excluded, but negative when 2022 is excluded. These are contribution
diagnostics, not tradable timing rules or untouched holdouts.

## Costs and frozen verdict

| Combined cost per dollar traded | Monthly HMM CAGR | Rule top-three CAGR | SPY CAGR |
|---|---:|---:|---:|
| 10bp · primary | 8.00% | 8.88% | 14.17% |
| 25bp | 7.47% | 7.35% | 14.15% |
| 50bp | 6.59% | 4.84% | 14.13% |

Lower turnover helps the blend as assumed costs rise. That does not turn a
failed primary result into a pass or establish that the larger cost assumptions
match an actual account.

The frozen gates pass for meaningful SPY drawdown reduction, higher Sharpe
and Calmar than the rule portfolio, and drawdown protection in both crash
years. They fail for underwater-time improvement, CAGR versus the rule
portfolio, and return advantage when 2022 is excluded. **The full gate fails.**

## Interpretation and retained evidence

This first check does not support adopting the HMM portfolio as a superior
strategy. The main positive finding is shallower losses; the cost is slower
growth, without a reduction in time under water. A simple risk-controlled
benchmark remains difficult to beat. No parameters were tuned to repair the
outcome.

The mixed-currency approximation, common US cash proxy, asynchronous marks,
restated Yahoo prices, unresolved original bond-fund adjustment arithmetic,
retrospective ETF universe and previously selected forecast horizon restrict
the claim. No actual base-currency unhedged-account performance, independent
confirmation or live-trading authorization is established.

Notebook: `03_hmm_portfolio_v2_native.ipynb`.

Completed run: `v2_experiments/20261204T120144593139Z/`. It retains frozen
choices/code/data identities, exact input frames, all per-refit rankings and
regime sleeves, targets, daily drifted positions, lagged orders, costs, curves,
annual/episode diagnostics, sensitivity results and pass/fail gates. Source
archives and earlier findings were not changed.

Reproduce with:
`PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.portfolio_v2`.

Charts use the existing palette and registered licensed local fonts. Notebook
prose uses the reader's Jupyter UI font. No PDF or approved research release
is produced.
