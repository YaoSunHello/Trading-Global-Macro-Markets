import numpy as np
import pandas as pd

from .. import targets as T
from ..calendar_pit import Calendar
from ..data import ts
from ..inflation_states.outcomes import Treasury
from ..policy_cycles.outcomes import market_wealth, return_between
from . import spec as S


def forward_grid(features, cycle_table, markets, sessions):
    cal = Calendar(sessions, lag=S.SPEC["execution_lag_sessions"])
    execution = pd.Series(cal.exec_dates, index=cal.formation)
    yields = {"SYN8Y": T.interp_cmt(markets["y5"], markets["y10"], 8.0), "SYN2Y": markets["y2"]}
    wealth = {k: v.reindex(sessions) for k, v in market_wealth(markets).items()}
    bill = Treasury._bill(markets["bills"], sessions)
    bill_dates = markets["bills"].index
    valid_bill = pd.Series(True, index=sessions)
    for i in range(1, len(sessions)):
        fixing = bill_dates.searchsorted(sessions[i - 1], side="right") - 1
        valid_bill.iloc[i] = fixing >= 0 and (sessions[i - 1] - bill_dates[fixing]).days <= 5
    by_cycle = cycle_table.set_index("cycle_id")
    first_feature = features.index[features.feature.notna()].min()
    rows = []
    for target, y in yields.items():
        y = y.reindex(sessions)
        for day, feature in features.iterrows():
            p = sessions.get_loc(day)
            end_control = p - 2
            start_control = end_control - S.FEATURE["lookback_sessions"]
            control = np.nan
            control_known, control_start, control_end = pd.NaT, pd.NaT, pd.NaT
            if start_control >= 0:
                control = (y.iloc[end_control] - y.iloc[start_control]) * 100
                control_start, control_end = sessions[start_control], sessions[end_control]
                control_known = ts(sessions[end_control + 1], 16.5).tz_convert("UTC")
                if control_known > feature.decision_ts:
                    raise RuntimeError("Trailing yield control was not observable at formation")
            cycle = by_cycle.loc[feature.cycle_id] if feature.cycle_id in by_cycle.index else None
            for h in S.SPEC["horizons_months"]:
                start = execution.get(day, pd.NaT)
                end = execution.shift(-h).get(day, pd.NaT)
                tr = return_between(wealth[target], start, end)
                cash = return_between(bill, start, end)
                if pd.notna(start) and pd.notna(end) and not valid_bill.loc[start:end].iloc[1:].all():
                    cash = np.nan
                dy = ((y.get(end, np.nan) - y.get(start, np.nan)) * 100
                      if pd.notna(start) and pd.notna(end) else np.nan)
                boundary = cycle.end_known_at if cycle is not None else pd.NaT
                within = pd.notna(end) and (pd.isna(boundary) or ts(end, 16).tz_convert("UTC") < boundary)
                rows.append({"decision_date": day, "decision_ts": feature.decision_ts,
                             "target": target, "horizon_months": h, "execution_date": start, "end_date": end,
                             "feature_pp": feature.feature * 100, "strict_pit_available": feature.strict_pit_available,
                             "cycle_id": feature.cycle_id, "sample": feature["sample"],
                             "state": feature.state, "inflation_group": feature.inflation_group,
                             "treasury_total_return": tr, "bills_return": cash, "excess_pp": (tr - cash) * 100,
                             "yield_change_bp": dy, "trailing_yield_change_bp": control,
                             "control_start": control_start, "control_end": control_end,
                             "control_known_at_assumed": control_known,
                             "within_cycle": within,
                             "cycle_complete": bool(cycle.complete) if cycle is not None else False,
                             "cycle_fully_observed": bool(cycle.start >= first_feature) if cycle is not None else False})
    return pd.DataFrame(rows)


def ols(frame, outcome, controls=()):
    columns = ["feature_pp", *controls]
    d = frame.dropna(subset=[outcome, *columns])
    if len(d) <= len(columns) + 1:
        return None
    x = np.column_stack([np.ones(len(d)), d[columns].to_numpy(dtype=float)])
    y = d[outcome].to_numpy(dtype=float)
    if not np.isfinite(x).all() or not np.isfinite(y).all() or np.linalg.matrix_rank(x) < x.shape[1]:
        return None
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    residual = y - np.sum(x * beta, axis=1)
    total = np.sum((y - y.mean()) ** 2)
    return {"intercept": float(beta[0]), "beta_feature": float(beta[1]),
            "r_squared": float(1 - np.sum(residual ** 2) / total) if total > 0 else np.nan,
            **{f"beta_{key}": float(value) for key, value in zip(controls, beta[2:])}}


def regression(frame, outcome, controls=()):
    d = frame.dropna(subset=[outcome, "feature_pp", *controls])
    eligible = d[d.cycle_complete & d.cycle_fully_observed & d.within_cycle]
    blocks = [g for _, g in eligible.groupby("cycle_id")]
    rule = S.SPEC["dependence"]
    fitted = ols(d, outcome, controls)
    supported = ols(eligible, outcome, controls)
    result = {"observations": len(d), "observed_cycles": int(d.cycle_id.nunique()),
              "complete_observed_cycles": int(d.loc[d.cycle_complete, "cycle_id"].nunique()),
              "independent_complete_cycles": len(blocks), "uncertainty_observations": len(eligible),
              "cross_cycle_windows": int((~d.within_cycle).sum()),
              "first_decision": d.decision_date.min(), "last_decision": d.decision_date.max(),
              "beta_feature": np.nan, "effect_1pp_weaker": np.nan, "r_squared": np.nan,
              "uncertainty_subset_beta": supported["beta_feature"] if supported else np.nan,
              "beta_ci_low": np.nan, "beta_ci_high": np.nan,
              "effect_ci_low": np.nan, "effect_ci_high": np.nan,
              "interval_status": "insufficient independent cycles/observations", "bootstrap_valid_draws": 0}
    if fitted:
        result.update(fitted)
        result["effect_1pp_weaker"] = -fitted["beta_feature"]
    if len(blocks) < rule["min_complete_cycles"] or len(eligible) < rule["min_observations"] or not supported:
        return result
    rng = np.random.default_rng(rule["seed"])
    dist = []
    for _ in range(rule["bootstrap_reps"]):
        draw = pd.concat([blocks[i] for i in rng.integers(len(blocks), size=len(blocks))], ignore_index=True)
        fit = ols(draw, outcome, controls)
        if fit is not None:
            dist.append(fit["beta_feature"])
    result["bootstrap_valid_draws"] = len(dist)
    if len(dist) != rule["bootstrap_reps"]:
        result["interval_status"] = "degenerate cycle bootstrap; interval withheld"
        return result
    low, high = np.quantile(dist, [.025, .975])
    result.update(beta_ci_low=low, beta_ci_high=high, effect_ci_low=-high, effect_ci_high=-low,
                  interval_status="95% whole-complete-cycle pairs bootstrap; subset estimate")
    return result


def subgroup(d, name):
    if name == "all":
        return d
    if name == "hiking_or_hold_after_hiking":
        return d[d.state.isin(["hiking", "hold_after_hiking"])]
    if name in ("hiking", "hold_after_hiking"):
        return d[d.state == name]
    return d[d.inflation_group == name]


def summarize(grid):
    regressions, per_cycle, contemporaneous, coverage = [], [], [], []
    for (target, h), frame in grid.groupby(["target", "horizon_months"], sort=False):
        for sample in ["all", "design", "reserved"]:
            d = frame if sample == "all" else frame[frame["sample"] == sample]
            coverage.append({"target": target, "horizon_months": h, "sample": sample,
                             "formation_months": len(d), "missing_feature": int(d.feature_pp.isna().sum()),
                             "feature_months": int(d.feature_pp.notna().sum()),
                             "feature_but_missing_excess": int((d.feature_pp.notna() & d.excess_pp.isna()).sum()),
                             "feature_but_missing_yield_outcome": int((d.feature_pp.notna() & d.yield_change_bp.isna()).sum()),
                             "strict_pit_eligible_excess": int((d.strict_pit_available & d.excess_pp.notna()).sum())})
            for group in S.SPEC["subgroups"]:
                g = subgroup(d, group)
                for outcome in ["excess_pp", "yield_change_bp"]:
                    row = {"target": target, "horizon_months": h, "sample": sample, "group": group,
                           "outcome": outcome, "analysis": "primary" if target == "SYN8Y" and h == 3 and
                           sample == "all" and group == "all" and outcome == "excess_pp" else "exploratory"}
                    regressions.append({**row, **regression(g, outcome)})
                if h == 3:
                    known = g.dropna(subset=["feature_pp", "trailing_yield_change_bp"])
                    contemporaneous.append({"target": target, "sample": sample, "group": group,
                                            "observations": len(known),
                                            "correlation_feature_trailing_yield": known[
                                                ["feature_pp", "trailing_yield_change_bp"]].corr().iloc[0, 1]})
        for cycle_id, d in frame.dropna(subset=["cycle_id"]).groupby("cycle_id"):
            for outcome in ["excess_pp", "yield_change_bp"]:
                per_cycle.append({"target": target, "horizon_months": h, "cycle_id": cycle_id,
                                  "sample": d["sample"].iloc[0], "outcome": outcome,
                                  "mean_feature_pp": d.feature_pp.mean(),
                                  "mean_outcome": d.loc[d.feature_pp.notna(), outcome].mean(),
                                  **regression(d, outcome)})
    incremental = []
    primary = grid[(grid.target == "SYN8Y") & (grid.horizon_months == 3)]
    for sample in ["all", "reserved"]:
        d = primary if sample == "all" else primary[primary["sample"] == sample]
        d = d.dropna(subset=["feature_pp", "trailing_yield_change_bp", "excess_pp"])
        adjusted = regression(d, "excess_pp", controls=["trailing_yield_change_bp"])
        if len(d) > 2:
            x = np.column_stack([np.ones(len(d)), d.trailing_yield_change_bp.to_numpy()])
            y = d.excess_pp.to_numpy()
            residual = y - np.sum(x * np.linalg.lstsq(x, y, rcond=None)[0], axis=1)
            total = ((y - y.mean()) ** 2).sum()
            base_r2 = 1 - np.sum(residual ** 2) / total if total > 0 else np.nan
        else:
            base_r2 = np.nan
        incremental.append({"sample": sample, "baseline_r_squared": base_r2,
                            "delta_r_squared": adjusted["r_squared"] - base_r2, **adjusted})
    year = primary[pd.to_datetime(primary.decision_date).dt.year == 2022]
    diagnostic_2022 = pd.DataFrame([{"formation_year": 2022, "analysis": "exploratory; not a new specification",
                                    "mean_feature_pp": year.feature_pp.mean(),
                                    "mean_forward_excess_pp": year.excess_pp.mean(),
                                    "mean_forward_yield_change_bp": year.yield_change_bp.mean(),
                                    **regression(year, "excess_pp")}])
    return {"regressions": pd.DataFrame(regressions), "per_cycle": pd.DataFrame(per_cycle),
            "incremental_comparison": pd.DataFrame(incremental), "coverage": pd.DataFrame(coverage),
            "contemporaneous": pd.DataFrame(contemporaneous), "diagnostic_2022": diagnostic_2022}


def compute(out, hashes, features, cycle_table, markets, sessions):
    S.verify(out, hashes)
    grid = forward_grid(features, cycle_table, markets, sessions)
    return {"outcome_grid": grid, **summarize(grid)}
