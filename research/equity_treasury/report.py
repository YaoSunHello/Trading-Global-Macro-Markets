import json
from pathlib import Path

import pandas as pd

from . import spec as S


def table(frame, columns):
    rows = ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    for values in frame[columns].itertuples(index=False, name=None):
        rows.append("| " + " | ".join("missing" if pd.isna(v) else f"{v:.4f}" if isinstance(v, float)
                                      else str(v) for v in values) + " |")
    return "\n".join(rows)


def write_report(out):
    out = Path(out)
    read = lambda name: pd.read_csv(out / f"{name}.csv")
    meta = json.loads((out / "run_metadata.json").read_text())
    reg = read("regressions")
    primary = reg[(reg.target == "SYN8Y") & (reg.horizon_months == 3) & (reg.group == "all") &
                  (reg.outcome == "excess_pp")]
    main = primary[primary["sample"] == "all"].iloc[0]
    cycles = read("per_cycle")
    cycles = cycles[(cycles.target == "SYN8Y") & (cycles.horizon_months == 3) & (cycles.outcome == "excess_pp")]
    inc = read("incremental_comparison")
    contemporaneous = read("contemporaneous")
    contemporaneous = contemporaneous[(contemporaneous.target == "SYN8Y") & (contemporaneous.group == "all")]
    states = reg[(reg.target == "SYN8Y") & (reg.horizon_months == 3) & (reg["sample"] == "all") &
                 (reg.outcome == "excess_pp") & (reg.group != "all")]
    secondary = reg[(reg.group == "all") & (reg["sample"] == "all")]
    unsupported = pd.isna(main.beta_ci_low)
    observed_cycles = cycles[cycles.observations > 0]
    predicted_sign = int((observed_cycles.beta_feature < 0).sum())
    if unsupported or meta["strict_pit_feature_months"] == 0:
        verdict = "Insufficient evidence"
    elif main.beta_feature >= 0:
        verdict = "Unstable; the full-sample direction contradicts the hypothesis"
    else:
        verdict = "Insufficient evidence for a validated leading indicator"
    lines = [
        "# Cyclical/defensive equity relative strength and Treasury outcomes", "",
        f"**Verdict: {verdict}.** The full-sample primary descriptive slope is "
        f"{main.beta_feature:+.4f} pp of three-month SYN8Y excess return per 1pp stronger ratio. "
        f"A 1pp weaker ratio corresponds to {main.effect_1pp_weaker:+.4f} pp excess return. "
        f"There are {int(main.observations)} overlapping monthly observations, not that many independent episodes. "
        f"Only {int(main.independent_complete_cycles)} fully covered completed cycles are available for uncertainty "
        f"(predeclared minimum {S.SPEC['dependence']['min_complete_cycles']}); "
        "unsupported intervals are withheld, not replaced with IID significance.", "",
        f"Frozen SHA256: `{meta['spec_sha256']}`. "
        "Specification and input hashes were frozen before calculating these Treasury outcomes.", "",
        "## Book observations versus our extension", "",
        "The book describes both occasional leads and frequent false/coincident signals, including an "
        "inflation-led failure in 2022. Its Bloomberg/authors' series is not reproducibly identified in the "
        "text/captions. Our single declared proxy is equally weighted XLY/XLI/XLB versus XLP/XLV/XLU, "
        "reset daily, using dividend-adjusted total-return proxies. Feature: continuous 42-session ratio "
        "return, observed with a conservative prior-equity-session lag. No -5% threshold, other baskets, "
        "lookbacks, Fed forecasts or equity/portfolio trading rules were tested.", "",
        "## Primary comparison: SYN8Y, three months", "",
        "Units: slope/effect are percentage points of excess return for a 1pp ratio change. "
        "The hypothesis requires a negative beta. `uncertainty_subset_beta` refers only to fully covered "
        "completed cycles with boundary-crossing windows removed; it is not the full-sample estimand.", "",
        table(primary, ["sample", "observations", "observed_cycles", "independent_complete_cycles",
                        "beta_feature", "effect_1pp_weaker", "r_squared", "uncertainty_subset_beta",
                        "effect_ci_low", "effect_ci_high", "interval_status"]), "",
        S.SPEC["reserved_note"] + ". Reserved means the existing 2015+ whole-cycle assignment, not a "
        "new blind test or evidence of live forecasting.", "",
        "## One incremental comparison and contemporaneous association", "",
        "On identical SYN8Y/3m rows, compare excess~observable trailing 42-session 8Y yield change with "
        "excess~that yield change+equity feature. Delta R-squared is in-sample and mechanically nonnegative "
        "for nested OLS; it is not an out-of-sample forecast gain. No other controls were searched.", "",
        table(inc, ["sample", "observations", "baseline_r_squared", "r_squared", "delta_r_squared",
                    "beta_feature", "effect_1pp_weaker", "effect_ci_low", "effect_ci_high", "interval_status"]), "",
        "Separately, this is trailing/contemporaneous correlation, **not** a forward result:", "",
        table(contemporaneous, ["sample", "observations", "correlation_feature_trailing_yield"]), "",
        "Without supported cycle uncertainty and stable incremental forward evidence we cannot distinguish "
        "a genuinely leading signal from an ongoing common growth/rates move.", "",
        "## Stability across policy cycles", "",
        "Each cycle's regression is descriptive only; no within-cycle IID confidence intervals. "
        "The early left-truncated cycle and ongoing cycle cannot qualify as fully observed completed cycles.", "",
        table(cycles, ["cycle_id", "sample", "observations", "mean_feature_pp", "mean_outcome",
                       "beta_feature", "effect_1pp_weaker"]), "",
        f"The hypothesized negative slope appears in {predicted_sign} of {len(observed_cycles)} observed "
        "cycles, including the early partial cycle; it is not uniform across cycles. The primary R-squared "
        f"is {main.r_squared:.4f}, so the feature explains little of the observed forward-return variation. "
        "No binary signal was declared, so there is no invented threshold-based false-alert rate.", "",
        "## Real-time policy and inflation conditions (exploratory)", "",
        "Labels use only policy announcements and headline CPI versions known at formation. Inflation "
        "uses the previously declared high >=3.5%, three-month YoY-change +/-0.30pp definitions, with "
        "unknown separate and no estimated CPI. Cells with too few independent cycles carry no interval.", "",
        table(states, ["group", "observations", "independent_complete_cycles",
                       "beta_feature", "effect_1pp_weaker", "effect_ci_low", "effect_ci_high"]), "",
        "Calendar-2022 formation dates, SYN8Y/3m (some forward windows extend into 2023):", "",
        table(read("diagnostic_2022"), ["observations", "mean_feature_pp", "mean_forward_excess_pp",
                                     "mean_forward_yield_change_bp", "beta_feature"]), "",
        "A negative average equity ratio alongside positive forward yield changes is compatible with the "
        "book's inflation-led failure warning; a single year cannot establish a conditional rule.", "",
        "## Yield changes and other horizons (exploratory)", "",
        "Yield change is end minus start yield in **basis points**; it is not a bond total return or an "
        "excess return. All outcomes begin at the next-session execution close. Treasury total returns "
        "are model-estimated daily par-bond returns; excess returns subtract compounded bills. "
        "These are gross outcome regressions, with no hypothetical allocation or cost assumptions.", "",
        table(secondary, ["target", "horizon_months", "outcome", "observations", "beta_feature",
                          "effect_1pp_weaker", "independent_complete_cycles", "effect_ci_low", "effect_ci_high"]), "",
        "## Data gaps, uncertainty and reproducibility", "",
        table(read("input_coverage"), ["symbol", "versions", "first_observation", "last_observation",
                                     "first_actual_availability", "verified_pit_rows"]), "",
        f"Usable reconstructed feature months: {meta['feature_months']}; strict historically available feature "
        f"months: **{meta['strict_pit_feature_months']}**. All sector history was ingested now; original Yahoo "
        "daily vintages are unavailable. The historical market-close convention is an assumption, "
        "not fabricated source publication metadata. Bar-start timestamps are not availability timestamps. "
        "The currently incomplete daily bar is excluded.", "",
        "The proxy omits sectors and pre-inception history, embeds fund fees/classification changes, "
        "and uses restated adjusted closes rather than verified historical total-return index vintages. "
        "These gaps limit both exact book replication and any live-trading claim. No source raw-price "
        "history is exported for redistribution.", "",
        "Eligible/missing forward outcomes by sample and horizon:", "",
        table(read("coverage"), ["target", "horizon_months", "sample", "feature_months",
                                "feature_but_missing_excess", "feature_but_missing_yield_outcome",
                                "strict_pit_eligible_excess"]), "",
        "Whole-cycle pairs bootstrap preserves overlapping months and within-cycle dependence. A cell "
        "needs six fully covered completed cycles and 36 monthly rows; no unsupported confidence "
        "interval or p-value is produced. `regressions.csv` also reports crossing-window counts and "
        "uncertainty-subset sample sizes. Full descriptive estimates retain crossing windows; intervals "
        "would apply only to the separately reported purged supported subset.", "",
        "The candidate is registered in `research/signal_pool.yaml`; portfolio allocation rules remain "
        "unchanged. Reproduce with `PYTHONPATH=src:. python3 -m research.equity_treasury`. "
        "Methodology: `docs/EQUITY_TREASURY.md`. `spec_frozen.json`, `source_manifest.csv`, "
        "`feature_history.csv` and `outcome_grid.csv` provide definition, source hashes, actual/assumed "
        "availability, Bronze lineage and exact execution endpoints. Changed inputs/configuration "
        "require a new output directory; no best-performing specification was selected.", "",
    ]
    (out / "FINDINGS.md").write_text("\n".join(lines))
