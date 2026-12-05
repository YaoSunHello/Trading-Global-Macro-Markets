# HMM input-market risk validation — proposed protocol v1

Design date: December 4, 2026. Status: design only, exploratory; no results, model changes or portfolio trades. Machine-readable companion: [study_plan.yaml](study_plan.yaml).

## Question and limits

Does the existing causal five-state HMM improve forecasts of future risk in the markets that generate its inputs, beyond information already captured by recent volatility and trend? Separately, does it recognize sustained risk changes with a better combination of speed, missed events and false alarms?

Using the model on its own inputs is a direct test of its relevance, not automatically its strongest application. Contemporary separation can be mechanical: a state defined partly by VIX may describe today's volatility very well without forecasting tomorrow's risk. Future observations and matched simple baselines supply the test. A genuine latent structural regime has no observable ground-truth label; the operational events below are risk proxies, not proof of economic structural breaks.

Do not assume the model must beat moving averages, remain in every state for months, catch every crisis, or reduce drawdown by 25–50%. These are hypotheses or commercial objectives, not established statistical requirements. Stable but unresponsive states can be useless; low false-alarm counts can simply reflect never warning. A macro regime named recession is not necessarily a high-equity-risk state.

## 1. Preserve the existing experiment

Reference: `research/hmm_market_timing/experiments/20261204T105839062209Z`. Verify its input and fitted-artifact hashes before use. Reuse the original ten-feature, five-state diagonal Gaussian HMM, seeds 7/19/43, 1,260-complete-observation initial training period, expanding history and refits every 63 exchange sessions. Preserve the original fit settings and training-likelihood seed selection. Do not tune on this study's risk results.

Features: g_spx, g_ixic, g_cycdef, g_cugold, i_breakeven, i_oil, s_vix, s_rates, s_oil, s_credit. Sources: SPX, Nasdaq, XLY, XLP, copper, gold, VIX, ten-year Treasury yield, five-year breakeven, Brent spot and BAA–Treasury spread. Features mix current observations with long historical reference windows; report their effective lookbacks as a potential source of delay, without treating all features as smoothed averages.

Use saved before-open information sets and causal forward filtering; missing feature rows propagate the chain without fabricated emissions. Existing bounded one-row carry applies only to eligible feature updates and remains logged. Never fill outcome returns. State IDs can permute across fits. Translate each fit's probabilities into a risk score using training-only state-specific risk estimates, rather than matching numeric IDs or declaring all recession states dangerous.

At each origin t retain q(t)=P(state_t | information available at t), and the separate endpoint forecast q(t) A^h. A^h gives the distribution at the endpoint, not the probability of experiencing stress at any time during the month. The latter requires a separately defined path/hitting calculation or an explicit calibrated event forecast. No full-sequence smoothing or held-out Viterbi path enters signals.

### Deterministic state identity contract

At every refit, use current-fit causal training posteriors q_ik and complete mature 21-day forward SPX variance targets y_i. Compute v_k = (sum q_ik*y_i + 21*v_pool)/(sum q_ik + 21), where v_pool is the mean of these training targets. Sort states by v_k, then lexicographically by their unscaled emission means and diagonal variances in the fixed feature order. Fully identical tuples are pooled by summing probabilities, with zero padding to preserve five canonical columns. No raw state number is a tiebreaker. Preserve low-occupancy states with this fixed shrinkage and flag effective weight below 21; no mature training targets makes the refit unavailable.

The interpretation score s_t=sum q_tk*v_k is permutation invariant. Primary regressions use all five canonical probability columns with regularization. Five-day analyses retain the same 21-day ordering; any horizon-specific risk coefficients use only that horizon's matured training targets. Save each mapping and old/new boundary scores; tag refit-induced warnings separately. Jointly permuting state parameters, posterior columns and transition rows/columns must leave the result unchanged. Exact equality pooling is deterministic, not a test-period tolerance search.

Within each refit, calibration uses posteriors produced by that same model for its training window; this is training data, not advertised as historical OOS. Nested threshold-selection folds must rerun the entire past-only pipeline at their own cutoffs. Do not mix unaligned state columns from older fits into one calibrator.

## 2. Targets on appropriate scales

The exact target/loss contracts are recorded under `forecast_targets_and_losses` in study_plan.yaml. Primary market: SPX. Primary horizon: approximately one month (21 XNYS sessions). One trading week (5 sessions) is secondary. For a before-open signal on t, use returns beginning at close(t), with the first return ending at close(t+1). Every baseline receives exactly the same information cutoff and target interval. Explicitly, r_(t+j)=log[P_close(t+j)/P_close(t+j-1)] for j=1,...,h, h=21 primary and h=5 secondary. No open-to-close return on origin t enters the target, and close(t) is not available to the before-open predictors.

| Input group | Future measurement | Interpretation and restriction |
|---|---|---|
| SPX and Nasdaq | Realized variance, downside semivariance, peak-to-trough drawdown including initial capital | Equity risk; daily log price returns, not investable total returns |
| XLY/XLP and copper/gold | Log ratio change and realized variance of ratio changes | Cyclical/defensive and industrial/safe-haven relative behavior; not a funded ratio portfolio |
| Copper, gold and Brent | Native price-change variance and downside movement | Futures roll/adjustment and spot-versus-futures differences remain explicit; not trading P&L |
| VIX | Future level and point changes | Volatility-index behavior, not VIX investment returns |
| Treasury yield, breakeven, credit spread | Future changes and dispersion in basis points | Rate/inflation/credit risk; yields and spreads are not bond prices or bond returns |
| Original engineered features | Future changes and predictive density | Model diagnostic only; long overlap/autocorrelation can make persistence artificially strong or apparent separation mechanical |

For h valid consecutive native daily log returns, forward realized variance is (252/h) times their sum of squares. Primary high-volatility outcome: this one-month variance exceeds the 80th percentile of completed, training-only one-month variances, recomputed at each refit and frozen during the next test block. Save each threshold. Secondary equity targets: downside semivariance, within-window maximum drawdown, probability of a 10% drawdown and negative total price return. Always report rare-event counts; few crises imply weak precision.

Use the original source levels/versions and release/finality metadata. Require complete applicable native outcome windows, retain original XNYS origin rows and report exclusions rather than dropping gaps into a falsely contiguous series. No pre-inception filling. Macro series with different publication calendars use actual release/update changes; repeated carried levels must not be counted as independent daily news.

Correlation diagnostics cover equity/cyclical and commodity series on genuinely common observations. Equity-versus-yield correlation cannot establish equity/bond diversification failure. That claim requires a later study with actual bond total-return data; do not introduce a new bond ETF here.

## 3. Test future-risk information first

Fit identical training-only prediction models, once without HMM information and once with five canonical risk-ranked filtered probabilities. Keep all five columns under ridge/L2 regularization; there is no arbitrarily omitted reference state. The PRIMARY baseline includes all ten exact HMM input features plus the fixed volatility/trend controls below. It shares input assets, feature lookbacks, source versions and information cutoffs with the HMM-augmented model. This isolates incremental representation value rather than a richer-data advantage.

Variance baselines: unconditional training mean, 21-day realized-variance persistence, and HAR-style regression using the latest one-day, five-day and 21-day realized variances. Fit log-variance targets with fixed ridge penalty 1 on training-standardized predictors; retain training residual smearing for conversion to positive variance. The primary matched baseline includes all ten original HMM features, the one-/five-/21-day variance controls, trailing 21-day return and the log 50-day/200-day moving-average ratio. The augmented version adds canonical HMM probabilities to this identical baseline. HAR and price-only moving-average comparisons are practical references, not tests isolating model advantage. Report standalone HMM state-weighted risk forecasts too, using the deterministic state-risk mapping and mature horizon-specific outcomes.

Event models: logistic regression, standardized predictors, L2 penalty C=1, intercept, no class reweighting. Primary baseline uses all ten original features plus the same observable risk/trend controls; augmented adds canonical probabilities. Solver and dependency versions fixed in the execution manifest. Do not choose among alternative penalties using the historical test set.

Co-primary tests at one month: paired augmented-minus-baseline QLIKE, y/v - log(y/v) - 1, for positive realized variance y and forecast v; and paired Brier loss for the high-volatility outcome. Smaller is better. Use a fixed 1e-12 annualized-variance floor only for numerical zeros and log every application. Reliability diagrams, calibration slope/intercept, event counts, precision-recall area and training-only high-/low-score bucket forward-risk ratios are supporting diagnostics. ROC accuracy and contemporaneous state separation are insufficient.

Training state-to-risk interpretation and supervised targets must be mature: at refit T, the entire future outcome window for every calibration observation must end strictly before T's information cutoff. For a 21-day target, this excludes the latest 21 origins, and possibly more under source availability rules. Scaler, bucket boundaries, calibration coefficients and thresholds are training-only. For earlier inner validation dates, use causal historical HMM fits that existed then; do not use a later fit to manufacture supposedly OOS calibration predictions. Where these fits do not exist, perform nested past-only refits or mark the comparison unavailable.

## 4. Recognition, warning quality and whipsaw

Define a measurable risk event independently of HMM output: trailing 21-day SPX variance exceeds the training 80th percentile for five consecutive sessions. Threshold uses the distribution of trailing variances in training, frozen for that test block. An event ends after five consecutive observations below the frozen 60th-percentile threshold. Freeze thresholds at event onset until that event closes; count events initiated solely by quarterly threshold changes separately. No arbitrary merging of nearby events. Keep an event ledger with first crossing, fifth-day confirmation, end and censoring flags.

This proxy is retrospective evidence of sustained risk, not a live oracle. The first crossing is the retrospective onset; confirmation is later. Report warning dates relative to both. Because the event definition itself uses rolling volatility, report that advantage and do not claim universal recognition superiority from this test.

Compare HMM predicted high-volatility event probability, 21-day rolling-volatility warning, price below 200-day average, and 50-day average below 200-day average. Probability scores enter after three consecutive threshold exceedances and exit after three consecutive below-threshold observations, with no backdating. Reuse this confirmation treatment for binary trend comparators and also report their raw versions. Entry threshold is the 80th percentile of genuinely past-only inner-validation scores (roughly 20% alarm occupancy before confirmation); do not tune it for crisis capture. Report actual occupancy. Additionally show complete delay/recall/false-alarm curves across thresholds, and budget-matched comparisons selected only in past inner folds. Native moving-average rules have fixed cutoffs; do not disguise an unmatched signal budget as a controlled comparison.

One-to-one chronological matching: an alarm entry can match at most one event whose first-crossing onset lies from 21 sessions before the alarm through 21 sessions after it. Process events in date order and use the earliest available alarm entry in that window. Negative lag is advance warning; positive lag is delayed recognition. Report matched events, missed events, unmatched alarms per year, median/IQR signed lag, warning duration, percentage of time defensive and event coverage. Already-active warnings with entry outside the matching window count separately as coverage, not successful early timing. Boundary events lacking full lead/follow-up windows are censored, not misses or successes.

Whipsaw diagnostics: entries per year, median warning duration, fraction of complete warning spells ending within five sessions, and reversals within ten sessions. Report raw argmax state spells separately from operational warnings. Apparent state changes at refits need permutation-invariant state alignment or risk-score comparison; never count numeric-ID relabeling as a market shift.

Detection success requires a better delay/false-alarm trade-off at comparable coverage or alarm occupancy. Faster timing bought by many more warnings is not success. Report timing for recovered events alongside missed-event rates so selective detection cannot manufacture a low average lag.

## 5. Walk-forward inference and robustness

Reuse original historical evaluation origins from April 2016 through the latest eligible saved target end. Score models on common origins within each horizon; use a separate common-origin panel for comparisons across horizons. Do not truncate and relabel the original results. Release-aware targets may have an earlier cutoff than price targets.

Use paired calendar-aware block resampling of forecast loss differences: 6,000 draws, seed 20261204, primary block 63 origins, sensitivities 21 and 126. Reuse paired_block_mean where its contract fits; retain gaps and finite-pair counts. Report marginal 95% and Bonferroni-adjusted 97.5% intervals for the two primary tests. Primary forecast-information success requires both adjusted intervals strictly below zero versus the stronger baseline. If only one passes, describe that specific narrower capability. Secondary markets/horizons remain exploratory; report all, with Holm corrections within clearly enumerated families if making significance claims. Overlapping targets are not independent daily events.

Report by year, predeclared 2020 and 2022 episodes, remaining years, and leave-one-calendar-year-out score summaries. Report event-level uncertainty and effective event counts. Remove each major episode in turn as a concentration diagnostic; this is not new independent validation. Bootstrap loss differences condition on fitted predictions and do not include all model-selection/re-estimation uncertainty.

First audit original five-state expanding fits. Only then reproduce the existing 2/3-state, 3/10-year sensitivity grid if required; do not select its best performer for a new success claim. Evaluate all retained seeds as a robustness diagnostic while preserving training-likelihood selection as primary. Report convergence, occupancy, covariance floors, entropy, transition persistence and calibration dispersion. Sensitivities are comparisons, not an optimization search.

All historical periods have been exposed during earlier research. These remain exploratory walk-forward results, even with new questions and frozen rules. At execution, freeze a calendar start for a genuinely prospective observation period after the final recorded source cutoff; retain every scheduled prediction and evaluate after at least twelve months, with longer follow-up if too few events occur. Future data cannot be claimed tested today.

## 6. Capability gates and later economic test

| Gate | Evidence needed | What passing permits us to say |
|---|---|---|
| Engineering validity | Causal timestamps, mature targets, hash replay, probability sums, missingness and refit-boundary checks | The historical experiment is implemented consistently |
| Forward-risk information | Adjusted paired primary losses improve over volatility/trend; calibration and episode checks support improvement | HMM probabilities add information about SPX future risk in this sample |
| Recognition quality | Better timing/false-alarm frontier at comparable alarm budget, including misses and uncertainty | The operational warning recognizes the defined sustained risk events more efficiently |
| Breadth and stability | Similar useful behavior across seeds, periods and relevant input groups | Evidence extends beyond one fit or crisis; specify actual scope |
| Economic usefulness — separate phase | Same-market executable exposure test beats simple risk controls after costs at matched risk | HMM supplies incremental portfolio risk-control value |

Secondary binary log loss uses probabilities clipped to [1e-12,1-1e-12] only for that score. Brier uses original probabilities. The 10% drawdown event is scored with Brier; continuous drawdown and downside semivariance are descriptive in v1. No quantile/pinball-loss claim is included without a separately specified quantile model. Secondary horizons/losses cannot substitute for the two primary outcomes.

Both models receive the same original engineered features and full expanding training access. The HMM also represents sequential history; a win is against this specified feature-based baseline, not proof that it beats every alternative sequence model.

A model can pass one gate and fail another. Lack of statistical precision is inconclusive, not proof of no effect. No single score or visually attractive state chart demonstrates all capabilities.

For the later economic phase use a SPY position sized from SPX risk forecasts, not a rotating cross-asset portfolio. SPY is the already available executable proxy, not an index-return substitution. Compare buy-and-hold, plain volatility targeting, trend filter, and volatility targeting plus HMM using identical target risk, leverage ceiling, decision frequency, cash yield, dividends, execution lag and costs. Freeze controls before equity curves. Measure drawdown, time underwater, CAGR, Sharpe, Sortino, turnover and foregone upside during false alarms. Any claim about protection belongs here; current phase does not establish it.

## 7. Required execution outputs

A notebook should orchestrate shared components, not duplicate them. Proposed notebook: `research/hmm_market_timing/05_hmm_input_risk_validation.ipynb` (not implemented by this design). New reusable event/target/calibration functions require shared modules, focused tests, assumptions, examples and registry entries before execution.

Retain frozen plan/configuration, exact source/version and code hashes, scalers and separate risk-calibration artifacts, training and target maturity cutoffs, per-origin filtered probabilities and forecasts, target exclusions, state diagnostics, source-native calendars, event/alarm match ledger, paired losses/intervals, calibration plots and an explicit capability verdict. Use unique experiments; preserve existing results. Future PDF output must use the shared CiCi's Secret theme and local licensed fonts.

Method reference: [hmmlearn 0.3.3 tutorial](https://hmmlearn.readthedocs.io/en/0.3.3/tutorial.html) describes latent states, multiple initializations and state-order ambiguity. The causal filter and risk-validation design here are explicit study choices, not claims that the tutorial demonstrates investment performance.
