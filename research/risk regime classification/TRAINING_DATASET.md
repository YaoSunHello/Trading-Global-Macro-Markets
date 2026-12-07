# How the training dataset is built (risk regime classification)

One row = one trading day t, a forecast made just after the close. Code: `src/research_library/regime_forecast.py` (`regime_dataset`, `design_matrix`); run in `01_regime_next_month.ipynb`. The exact model table is saved as `model_input_and_tag.csv`.

## Steps

1. **Take the regime labels (the tag source).** Read the sealed rule-based detector run `research/market_regime/actual_runs/20261125T231059Z-6fbd7372/intervals.parquet` (read-only). Keep `variant == base`, drop `reduced` rows, keep one row per `label_date`, and use the confirmed `regime` column (not `regime_raw`). Rows where `label_valid` is false (about 504-session warm-up, invalid input days) become missing. Labels are never recomputed, because the detector is a state machine whose label depends on its own history.
2. **Take the 10 input features.** Read the frozen, already-smoothed features from the HMM study (`.../20261204T234239795464Z/features.parquet`): `g_spx, g_ixic, g_cycdef, g_cugold, i_breakeven, i_oil, s_vix, s_rates, s_oil, s_credit`. Cut them to start at the first label date.
3. **Align on one calendar.** Labels are reindexed onto the feature session calendar; anything not one of the five regimes (GOLDILOCKS, OVERHEATING, STAGFLATION, EARLY_RECESSION, LATE_RECESSION) is missing.
4. **Add today's regime.** `regime(t)` is the label for session t.
5. **Add regime age.** Count sessions since the last regime change, using labels up to t only. The counter restarts after any missing gap.
6. **Build the target (tag).** `target(t) = regime(t + 21 sessions)`, a shift of the label series by the 21-session horizon. The future regime is used only here, never as an input.
7. **Drop incomplete rows.** Keep rows where all 10 features, today's regime, age and the target exist. 4,762 sessions -> 3,875 with a label today -> **3,802 usable rows** (2011-04-07 to 2026-10-23).
8. **Encode the model input.** `X` = 10 features + 5 one-hot columns for today's regime (`now_*`, fixed order) + `age` = 16 columns.
9. **Training protocol (not part of the CSV).** Chronological walk-forward, refit on the first session of each quarter, at least 750 training rows. A row is a training row only if its target date is before the refit session. Standardisation is fitted on the training rows only. Four classifiers (logistic, tree, forest, boosting) compared with the persistence benchmark.

## Tag balance (usable rows)

| Target regime | Rows |
|---|---:|
| OVERHEATING | 1,143 |
| GOLDILOCKS | 1,100 |
| EARLY_RECESSION | 620 |
| STAGFLATION | 617 |
| LATE_RECESSION | 322 |

## `model_input_and_tag.csv` columns

- `date` - forecast session t
- `g_spx ... s_credit` - the 10 features (as stored in the frozen feature file; already smoothed z-scores)
- `now_GOLDILOCKS ... now_LATE_RECESSION` - one-hot of today's regime
- `age` - sessions in the current regime
- `target_regime` - **the tag**: regime 21 sessions later
- `target_date` - the date of that future session (for audit; not an input)
- `regime_changes` - 1 if the tag differs from today's regime (by-product flag; not an input)

Model input = the 16 columns `g_spx` to `age`. Tag = `target_regime`. The walk-forward additionally standardises each column on the training rows only; the CSV holds the stored values.
