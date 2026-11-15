# Cyclical/defensive equity relative strength and Treasury outcomes

**Verdict: Insufficient evidence.** The full-sample primary descriptive slope is -0.0571 pp of three-month SYN8Y excess return per 1pp stronger ratio. A 1pp weaker ratio corresponds to +0.0571 pp excess return. There are 330 overlapping monthly observations, not that many independent episodes. Only 4 fully covered completed cycles are available for uncertainty (predeclared minimum 6); unsupported intervals are withheld, not replaced with IID significance.

Frozen SHA256: `d79be03c879890433a1e73b95b7859aad8cc8d0679a97ec3575682ac27fcce81`. Specification and input hashes were frozen before calculating these Treasury outcomes.

## Book observations versus our extension

The book describes both occasional leads and frequent false/coincident signals, including an inflation-led failure in 2022. Its Bloomberg/authors' series is not reproducibly identified in the text/captions. Our single declared proxy is equally weighted XLY/XLI/XLB versus XLP/XLV/XLU, reset daily, using dividend-adjusted total-return proxies. Feature: continuous 42-session ratio return, observed with a conservative prior-equity-session lag. No -5% threshold, other baskets, lookbacks, Fed forecasts or equity/portfolio trading rules were tested.

## Primary comparison: SYN8Y, three months

Units: slope/effect are percentage points of excess return for a 1pp ratio change. The hypothesis requires a negative beta. `uncertainty_subset_beta` refers only to fully covered completed cycles with boundary-crossing windows removed; it is not the full-sample estimand.

| sample | observations | observed_cycles | independent_complete_cycles | beta_feature | effect_1pp_weaker | r_squared | uncertainty_subset_beta | effect_ci_low | effect_ci_high | interval_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | 330 | 5 | 4 | -0.0571 | 0.0571 | 0.0086 | -0.0737 | missing | missing | insufficient independent cycles/observations |
| design | 202 | 3 | 2 | -0.0711 | 0.0711 | 0.0147 | -0.0614 | missing | missing | insufficient independent cycles/observations |
| reserved | 128 | 2 | 2 | -0.0269 | 0.0269 | 0.0018 | -0.0824 | missing | missing | insufficient independent cycles/observations |

reserved whole cycles, not pristine out-of-sample: prior exposure to their outcomes. Reserved means the existing 2015+ whole-cycle assignment, not a new blind test or evidence of live forecasting.

## One incremental comparison and contemporaneous association

On identical SYN8Y/3m rows, compare excess~observable trailing 42-session 8Y yield change with excess~that yield change+equity feature. Delta R-squared is in-sample and mechanically nonnegative for nested OLS; it is not an out-of-sample forecast gain. No other controls were searched.

| sample | observations | baseline_r_squared | r_squared | delta_r_squared | beta_feature | effect_1pp_weaker | effect_ci_low | effect_ci_high | interval_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | 330 | 0.0000 | 0.0098 | 0.0098 | -0.0635 | 0.0635 | missing | missing | insufficient independent cycles/observations |
| reserved | 128 | 0.0006 | 0.0028 | 0.0023 | -0.0308 | 0.0308 | missing | missing | insufficient independent cycles/observations |

Separately, this is trailing/contemporaneous correlation, **not** a forward result:

| sample | observations | correlation_feature_trailing_yield |
| --- | --- | --- |
| all | 333 | 0.2797 |
| design | 202 | 0.3446 |
| reserved | 131 | 0.1668 |

Without supported cycle uncertainty and stable incremental forward evidence we cannot distinguish a genuinely leading signal from an ongoing common growth/rates move.

## Stability across policy cycles

Each cycle's regression is descriptive only; no within-cycle IID confidence intervals. The early left-truncated cycle and ongoing cycle cannot qualify as fully observed completed cycles.

| cycle_id | sample | observations | mean_feature_pp | mean_outcome | beta_feature | effect_1pp_weaker |
| --- | --- | --- | --- | --- | --- | --- |
| CYCLE_19940204 | design | 0 | missing | missing | missing | missing |
| CYCLE_19970325 | design | 5 | 6.3560 | -2.1608 | -0.1568 | 0.1568 |
| CYCLE_19990630 | design | 60 | 0.5475 | 1.1415 | 0.0217 | -0.0217 |
| CYCLE_20040630 | design | 137 | -0.0738 | 0.7640 | -0.0911 | 0.0911 |
| CYCLE_20151216 | reserved | 75 | 0.3959 | -0.0380 | -0.0352 | 0.0352 |
| CYCLE_20220316 | reserved | 53 | 0.4500 | -0.8622 | -0.0153 | 0.0153 |
| CYCLE_20260916 | reserved | 0 | -3.2937 | missing | missing | missing |

The hypothesized negative slope appears in 4 of 5 observed cycles, including the early partial cycle; it is not uniform across cycles. The primary R-squared is 0.0086, so the feature explains little of the observed forward-return variation. No binary signal was declared, so there is no invented threshold-based false-alert rate.

## Real-time policy and inflation conditions (exploratory)

Labels use only policy announcements and headline CPI versions known at formation. Inflation uses the previously declared high >=3.5%, three-month YoY-change +/-0.30pp definitions, with unknown separate and no estimated CPI. Cells with too few independent cycles carry no interval.

| group | observations | independent_complete_cycles | beta_feature | effect_1pp_weaker | effect_ci_low | effect_ci_high |
| --- | --- | --- | --- | --- | --- | --- |
| hiking | 64 | 4 | -0.0575 | 0.0575 | missing | missing |
| hold_after_hiking | 65 | 4 | -0.1746 | 0.1746 | missing | missing |
| hiking_or_hold_after_hiking | 129 | 4 | -0.1083 | 0.1083 | missing | missing |
| high_rising | 36 | 4 | -0.0331 | 0.0331 | missing | missing |
| high_falling | 14 | 2 | -0.0357 | 0.0357 | missing | missing |
| high_flat | 14 | 4 | -0.4279 | 0.4279 | missing | missing |
| not_high_rising | 76 | 4 | -0.0218 | 0.0218 | missing | missing |
| not_high_falling | 91 | 4 | -0.0011 | 0.0011 | missing | missing |
| not_high_flat | 98 | 4 | -0.1085 | 0.1085 | missing | missing |
| inflation_unknown | 1 | 1 | missing | missing | missing | missing |

Calendar-2022 formation dates, SYN8Y/3m (some forward windows extend into 2023):

| observations | mean_feature_pp | mean_forward_excess_pp | mean_forward_yield_change_bp | beta_feature |
| --- | --- | --- | --- | --- |
| 12 | -3.4357 | -2.8433 | 42.9833 | 0.1609 |

A negative average equity ratio alongside positive forward yield changes is compatible with the book's inflation-led failure warning; a single year cannot establish a conditional rule.

## Yield changes and other horizons (exploratory)

Yield change is end minus start yield in **basis points**; it is not a bond total return or an excess return. All outcomes begin at the next-session execution close. Treasury total returns are model-estimated daily par-bond returns; excess returns subtract compounded bills. These are gross outcome regressions, with no hypothetical allocation or cost assumptions.

| target | horizon_months | outcome | observations | beta_feature | effect_1pp_weaker | independent_complete_cycles | effect_ci_low | effect_ci_high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SYN8Y | 1 | excess_pp | 332 | -0.0501 | 0.0501 | 4 | missing | missing |
| SYN8Y | 1 | yield_change_bp | 332 | 0.7186 | -0.7186 | 4 | missing | missing |
| SYN8Y | 3 | excess_pp | 330 | -0.0571 | 0.0571 | 4 | missing | missing |
| SYN8Y | 3 | yield_change_bp | 330 | 0.8374 | -0.8374 | 4 | missing | missing |
| SYN8Y | 6 | excess_pp | 327 | 0.0032 | -0.0032 | 4 | missing | missing |
| SYN8Y | 6 | yield_change_bp | 327 | 0.0032 | -0.0032 | 4 | missing | missing |
| SYN2Y | 1 | excess_pp | 332 | -0.0066 | 0.0066 | 4 | missing | missing |
| SYN2Y | 1 | yield_change_bp | 332 | 0.3386 | -0.3386 | 4 | missing | missing |
| SYN2Y | 3 | excess_pp | 330 | -0.0140 | 0.0140 | 4 | missing | missing |
| SYN2Y | 3 | yield_change_bp | 330 | 0.7041 | -0.7041 | 4 | missing | missing |
| SYN2Y | 6 | excess_pp | 327 | 0.0002 | -0.0002 | 4 | missing | missing |
| SYN2Y | 6 | yield_change_bp | 327 | -0.0052 | 0.0052 | 4 | missing | missing |

## Data gaps, uncertainty and reproducibility

| symbol | versions | first_observation | last_observation | first_actual_availability | verified_pit_rows |
| --- | --- | --- | --- | --- | --- |
| XLY | 7015 | 1998-12-22 | 2026-11-11 | 2026-11-11 19:10:13 | 0 |
| XLI | 7015 | 1998-12-22 | 2026-11-11 | 2026-11-11 19:10:05 | 0 |
| XLB | 7015 | 1998-12-22 | 2026-11-11 | 2026-11-11 19:10:03 | 0 |
| XLP | 7015 | 1998-12-22 | 2026-11-11 | 2026-11-11 19:10:07 | 0 |
| XLV | 7015 | 1998-12-22 | 2026-11-11 | 2026-11-11 19:10:11 | 0 |
| XLU | 7015 | 1998-12-22 | 2026-11-11 | 2026-11-11 19:10:09 | 0 |

Usable reconstructed feature months: 333; strict historically available feature months: **0**. All sector history was ingested now; original Yahoo daily vintages are unavailable. The historical market-close convention is an assumption, not fabricated source publication metadata. Bar-start timestamps are not availability timestamps. The currently incomplete daily bar is excluded.

The proxy omits sectors and pre-inception history, embeds fund fees/classification changes, and uses restated adjusted closes rather than verified historical total-return index vintages. These gaps limit both exact book replication and any live-trading claim. No source raw-price history is exported for redistribution.

Eligible/missing forward outcomes by sample and horizon:

| target | horizon_months | sample | feature_months | feature_but_missing_excess | feature_but_missing_yield_outcome | strict_pit_eligible_excess |
| --- | --- | --- | --- | --- | --- | --- |
| SYN8Y | 1 | all | 333 | 1 | 1 | 0 |
| SYN8Y | 1 | design | 202 | 0 | 0 | 0 |
| SYN8Y | 1 | reserved | 131 | 1 | 1 | 0 |
| SYN8Y | 3 | all | 333 | 3 | 3 | 0 |
| SYN8Y | 3 | design | 202 | 0 | 0 | 0 |
| SYN8Y | 3 | reserved | 131 | 3 | 3 | 0 |
| SYN8Y | 6 | all | 333 | 6 | 6 | 0 |
| SYN8Y | 6 | design | 202 | 0 | 0 | 0 |
| SYN8Y | 6 | reserved | 131 | 6 | 6 | 0 |
| SYN2Y | 1 | all | 333 | 1 | 1 | 0 |
| SYN2Y | 1 | design | 202 | 0 | 0 | 0 |
| SYN2Y | 1 | reserved | 131 | 1 | 1 | 0 |
| SYN2Y | 3 | all | 333 | 3 | 3 | 0 |
| SYN2Y | 3 | design | 202 | 0 | 0 | 0 |
| SYN2Y | 3 | reserved | 131 | 3 | 3 | 0 |
| SYN2Y | 6 | all | 333 | 6 | 6 | 0 |
| SYN2Y | 6 | design | 202 | 0 | 0 | 0 |
| SYN2Y | 6 | reserved | 131 | 6 | 6 | 0 |

Whole-cycle pairs bootstrap preserves overlapping months and within-cycle dependence. A cell needs six fully covered completed cycles and 36 monthly rows; no unsupported confidence interval or p-value is produced. `regressions.csv` also reports crossing-window counts and uncertainty-subset sample sizes. Full descriptive estimates retain crossing windows; intervals would apply only to the separately reported purged supported subset.

The candidate is registered in `research/signal_pool.yaml`; portfolio allocation rules remain unchanged. Reproduce with `PYTHONPATH=src:. python3 -m research.equity_treasury`. Methodology: `docs/EQUITY_TREASURY.md`. `spec_frozen.json`, `source_manifest.csv`, `feature_history.csv` and `outcome_grid.csv` provide definition, source hashes, actual/assumed availability, Bronze lineage and exact execution endpoints. Changed inputs/configuration require a new output directory; no best-performing specification was selected.
