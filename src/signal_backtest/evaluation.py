"""Forward labels and descriptive signal analysis, with optional whole-cycle uncertainty."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .market import MarketData
from .provenance import FrozenRun, frame_hash, utc
from .signals import SignalDefinition, validate_signals


@dataclass(frozen=True)
class CyclePeriod:
    cycle_id: str
    start: str
    end: str
    complete: bool
    fully_observed: bool

    def __post_init__(self):
        if utc(self.start) >= utc(self.end):
            raise ValueError("Cycle intervals must be nonempty [start, end)")


@dataclass(frozen=True)
class EvaluationSpec:
    targets: tuple[str, ...]
    horizons_sessions: tuple[int, ...] = (1,)
    decision_frequency: str = "session_close"
    label_start: str = "next_open"
    label_end: str = "session_close"
    benchmark: str | None = None
    conditions: tuple[str, ...] = ("entry_long", "exit_long")
    continuous: bool = True
    dependence: str = "descriptive_only"
    cycles: tuple[CyclePeriod, ...] = ()
    min_independent_cycles: int = 6
    min_observations: int = 36
    bootstrap_reps: int = 500
    seed: int = 17
    reserved_from: str | None = None
    reserved_note: str = "Reserved is not automatically a blind out-of-sample test"

    def __post_init__(self):
        if not self.targets or len(set(self.targets)) != len(self.targets):
            raise ValueError("Explicit unique outcome targets are required")
        if not self.horizons_sessions or any(type(h) is not int or h < 1 for h in self.horizons_sessions):
            raise ValueError("Horizons must be positive integer session counts")
        if len(set(self.horizons_sessions)) != len(self.horizons_sessions):
            raise ValueError("Duplicate outcome horizons")
        if self.label_start not in ("next_open", "next_close") or self.label_end != "session_close":
            raise ValueError("Supported labels start next_open/next_close and end at session_close")
        if self.decision_frequency != "session_close":
            raise ValueError("Only session-close decision schedules are implemented")
        if self.dependence not in ("descriptive_only", "whole_cycle_bootstrap"):
            raise ValueError("No IID inference is supported")
        if self.min_independent_cycles < 6 or self.min_observations < 36:
            raise ValueError("Do not weaken the six-cycle/36-observation inference gate")
        if self.bootstrap_reps < 20:
            raise ValueError("At least 20 declared bootstrap replications required")
        if self.reserved_from:
            utc(self.reserved_from)
        ordered = sorted(self.cycles, key=lambda c: utc(c.start))
        if len({c.cycle_id for c in ordered}) != len(ordered) or any(
                utc(a.end) > utc(b.start) for a, b in zip(ordered, ordered[1:])):
            raise ValueError("Cycles must have unique identifiers and nonoverlapping intervals")


def _label(frame, decision, horizon, start_convention):
    if start_convention == "next_open":
        candidates = np.flatnonzero((frame.open_ts > decision).to_numpy())
    else:
        candidates = np.flatnonzero(frame.index > decision)
    if not len(candidates):
        return {"label_status": "censored_start", "label_start_ts": pd.NaT, "label_end_ts": pd.NaT,
                "forward_return": np.nan}
    start = int(candidates[0])
    end = start + horizon - (1 if start_convention == "next_open" else 0)
    start_ts = frame.open_ts.iloc[start] if start_convention == "next_open" else frame.index[start]
    if end >= len(frame):
        return {"label_status": "censored_end", "label_start_ts": start_ts, "label_end_ts": pd.NaT,
                "forward_return": np.nan}
    start_price = frame.open.iloc[start] if start_convention == "next_open" else frame.close.iloc[start]
    return {"label_status": "observed", "label_start_ts": start_ts, "label_end_ts": frame.index[end],
            "forward_return": float(frame.close.iloc[end] / start_price - 1)}


def _slope(data, outcome):
    x, y = data.score.to_numpy(dtype=float), data[outcome].to_numpy(dtype=float)
    if len(x) < 2 or np.var(x) == 0:
        return np.nan
    return float(np.sum((x - x.mean()) * (y - y.mean())) / np.sum((x - x.mean()) ** 2))


def _uncertainty(data, outcome, statistic, spec):
    subset = data[data.cycle_eligible]
    groups = [g for _, g in subset.groupby("cycle_id", sort=True)]
    result = {"independent_cycles": len(groups), "uncertainty_observations": len(subset),
              "uncertainty_estimate": np.nan, "ci_low": np.nan, "ci_high": np.nan,
              "interval_status": "descriptive_only"}
    if spec.dependence == "descriptive_only":
        return result
    if len(groups) < spec.min_independent_cycles or len(subset) < spec.min_observations:
        result["interval_status"] = "insufficient_independent_cycles_or_observations"
        return result
    rng = np.random.default_rng(spec.seed)
    if statistic == "mean":
        values = np.array([g[outcome].mean() for g in groups])
        result["uncertainty_estimate"] = float(values.mean())
        draws = [values[rng.integers(0, len(values), len(values))].mean()
                 for _ in range(spec.bootstrap_reps)]
    else:
        result["uncertainty_estimate"] = _slope(subset, outcome)
        draws = [_slope(pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))]), outcome)
                 for _ in range(spec.bootstrap_reps)]
    finite = np.array(draws)[np.isfinite(draws)]
    if len(finite) < spec.bootstrap_reps * .9:
        result["interval_status"] = "insufficient_estimable_bootstrap_draws"
        return result
    result.update(ci_low=float(np.quantile(finite, .025)), ci_high=float(np.quantile(finite, .975)),
                  interval_status="whole_cycle_bootstrap_descriptive_uncertainty")
    return result


def evaluate_signals(signals: pd.DataFrame, definition: SignalDefinition, markets: MarketData,
                     spec: EvaluationSpec, frozen: FrozenRun) -> dict[str, pd.DataFrame]:
    validate_signals(signals, definition)
    components = {"evaluation": spec, "price_convention": markets.convention, "signal_definition": definition}
    frozen.verify(components, {**markets.identities(), "signals": frame_hash(signals)})
    if definition.decision_frequency != spec.decision_frequency:
        raise ValueError("Evaluator and rule decision schedules differ")
    if spec.continuous and "score" not in definition.outputs:
        raise ValueError("Continuous evaluator requires a declared score")
    for condition in spec.conditions:
        required = "long_conditions" if condition in ("entry_long", "exit_long") else "short_conditions"
        if condition not in ("entry_long", "exit_long", "entry_short", "exit_short") or required not in definition.outputs:
            raise ValueError(f"Unsupported Boolean evaluator: {condition}")
    if not set(spec.targets) <= set(markets.assets) or (spec.benchmark and spec.benchmark not in markets.assets):
        raise ValueError("Unknown outcome target or benchmark")
    records = []
    for signal in signals.to_dict("records"):
        if signal["asset_id"] not in spec.targets:
            continue
        decision = utc(signal["decision_ts"])
        frame = markets.bars(signal["asset_id"])
        if decision not in frame.index:
            raise ValueError("Each signal decision must be an explicit target session close")
        for horizon in spec.horizons_sessions:
            label = _label(frame, decision, horizon, spec.label_start)
            benchmark_return = np.nan
            if spec.benchmark and label["label_status"] == "observed":
                benchmark = markets.bars(spec.benchmark)
                start_ts, end_ts = label["label_start_ts"], label["label_end_ts"]
                starts = benchmark[benchmark.open_ts == start_ts] if spec.label_start == "next_open" else (
                    benchmark.loc[[start_ts]] if start_ts in benchmark.index else benchmark.iloc[:0])
                if len(starts) == 1 and end_ts in benchmark.index:
                    price = starts.open.iloc[0] if spec.label_start == "next_open" else starts.close.iloc[0]
                    benchmark_return = float(benchmark.loc[end_ts, "close"] / price - 1)
            row = {**signal, **label, "horizon_sessions": horizon, "benchmark_return": benchmark_return,
                   "benchmark_relative_return": label["forward_return"] - benchmark_return,
                   "sample": "reserved" if spec.reserved_from and decision >= utc(spec.reserved_from) else "design",
                   "cycle_id": "", "cycle_eligible": False}
            for cycle in spec.cycles:
                if utc(cycle.start) <= decision < utc(cycle.end):
                    row["cycle_id"] = cycle.cycle_id
                    scheduled = signals[(signals.asset_id == signal["asset_id"]) &
                                        (signals.decision_ts >= utc(cycle.start)) &
                                        (signals.decision_ts < utc(cycle.end))]
                    coverage = (frame.open_ts.iloc[0] <= utc(cycle.start) and frame.index[-1] >= utc(cycle.end)
                                and len(scheduled) > 0 and scheduled.valid.all())
                    row["cycle_eligible"] = bool(cycle.complete and cycle.fully_observed and coverage and
                                                label["label_status"] == "observed" and
                                                label["label_end_ts"] < utc(cycle.end))
                    # Whole cycles are reserved together; never split an eligible cycle mid-path.
                    if spec.reserved_from:
                        row["sample"] = "reserved" if utc(cycle.start) >= utc(spec.reserved_from) else "design"
            records.append(row)
    labels = pd.DataFrame(records)
    if labels.empty:
        raise ValueError("No signal assets matched the declared targets")
    coverage, summaries = [], []
    outcomes = ["forward_return"] + (["benchmark_relative_return"] if spec.benchmark else [])
    for (asset, horizon), group in labels.groupby(["asset_id", "horizon_sessions"], sort=True):
        for sample in ("all", "design", "reserved"):
            g = group if sample == "all" else group[group["sample"] == sample]
            if g.empty:
                continue
            coverage.append({"asset_id": asset, "horizon_sessions": horizon, "sample": sample,
                             "decisions": len(g), "valid_signals": int(g.valid.sum()),
                             "invalid_signals": int((~g.valid).sum()),
                             "censored_labels": int(g.label_status.ne("observed").sum()),
                             "usable_labels": int((g.valid & g.forward_return.notna()).sum()),
                             "missing_benchmark_labels": int(g.benchmark_return.isna().sum()) if spec.benchmark else 0})
            for outcome in outcomes:
                usable = g[g.valid & g[outcome].notna()]
                selections = [("unconditional", usable, "mean")]
                for condition in spec.conditions:
                    for flag in (False, True):
                        selections.append((f"{condition}={str(flag).lower()}",
                                           usable[usable[condition] == flag], "mean"))
                if spec.continuous:
                    selections.append(("continuous_score", usable[usable.score.notna()], "slope"))
                for analysis, subset, statistic in selections:
                    estimate = subset[outcome].mean() if statistic == "mean" else _slope(subset, outcome)
                    rank_correlation = np.nan
                    if statistic == "slope" and len(subset) >= 3 and subset.score.nunique() > 1 and (
                            subset[outcome].nunique() > 1):
                        rank_correlation = float(subset.score.rank().corr(subset[outcome].rank()))
                    summaries.append({"asset_id": asset, "horizon_sessions": horizon, "sample": sample,
                                      "outcome": outcome, "analysis": analysis, "observations": len(subset),
                                      "descriptive_estimate": estimate, "rank_correlation": rank_correlation,
                                      **_uncertainty(subset, outcome, statistic, spec),
                                      "evidence": "descriptive; predictive validation not established"})
    frozen.verify(components, {**markets.identities(), "signals": frame_hash(signals)})
    invalid = signals.loc[~signals.valid].groupby(["asset_id", "invalid_reason"]).size().reset_index(name="count")
    return {"labels": labels, "signal_coverage": pd.DataFrame(coverage),
            "signal_evaluation": pd.DataFrame(summaries), "invalid_signals": invalid}
