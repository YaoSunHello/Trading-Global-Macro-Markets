"""A common rule definition for precomputed and incremental, holdings-independent signals."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np
import pandas as pd

from .inputs import PointInTimeInputs, Snapshot
from .provenance import canonical, frame_hash, utc

OUTPUTS = {"score", "long_conditions", "short_conditions"}
SIGNAL_COLUMNS = [
    "decision_ts", "asset_id", "score", "entry_long", "exit_long", "entry_short", "exit_short",
    "valid", "invalid_reason", "available_at", "rule_id", "rule_version", "input_lineage",
    "input_hash", "availability_warnings",
]


@dataclass(frozen=True)
class SignalDefinition:
    rule_id: str
    version: str
    asset_series: dict[str, str]
    outputs: tuple[str, ...]
    score_units: str | None = None
    score_direction: str | None = None
    decision_frequency: str = "session_close"

    def __post_init__(self):
        if not self.rule_id or not self.version or not self.asset_series:
            raise ValueError("Rules require identity, version and asset mappings")
        if not self.outputs or not set(self.outputs) <= OUTPUTS:
            raise ValueError("Declare supported signal outputs")
        if "score" in self.outputs and (not self.score_units or not self.score_direction):
            raise ValueError("Continuous scores require units and direction")
        if self.decision_frequency != "session_close":
            raise ValueError("This adapter currently supports explicit session-close decisions only")


class SignalRule(Protocol):
    definition: SignalDefinition

    def configuration(self) -> dict: ...
    def evaluate(self, snapshot: Snapshot, asset_id: str) -> dict: ...


@dataclass(frozen=True)
class MomentumRule:
    definition: SignalDefinition
    lookback: int = 1
    entry_threshold: float = 0.0
    exit_threshold: float = 0.0

    def __post_init__(self):
        if self.lookback < 1 or not np.isfinite([self.entry_threshold, self.exit_threshold]).all():
            raise ValueError("Invalid fixed momentum specification")
        if self.definition.score_units not in (None, "fractional_return"):
            raise ValueError("Momentum scores have fractional_return units")

    def configuration(self):
        return {"type": "observation_momentum", "definition": self.definition, "lookback": self.lookback,
                "entry_threshold": self.entry_threshold, "exit_threshold": self.exit_threshold}

    def evaluate(self, snapshot, asset_id):
        series = self.definition.asset_series[asset_id]
        history = snapshot.history(series).tail(self.lookback + 1)
        reason = snapshot.invalid_reason(series)
        if not reason and (len(history) < self.lookback + 1 or not history.usable.all() or
                           (history.value <= 0).any()):
            reason = "insufficient_or_invalid_lookback"
        values = {"score": None, "entry_long": None, "exit_long": None,
                  "entry_short": None, "exit_short": None}
        if not reason:
            score = float(history.value.iloc[-1] / history.value.iloc[0] - 1)
            if "score" in self.definition.outputs:
                values["score"] = score
            if "long_conditions" in self.definition.outputs:
                values.update(entry_long=score > self.entry_threshold, exit_long=score < self.exit_threshold)
            if "short_conditions" in self.definition.outputs:
                values.update(entry_short=score < -self.entry_threshold, exit_short=score > -self.exit_threshold)
        warnings = set()
        if not history.empty:
            if history.reconstructed.any():
                warnings.add("reconstructed_availability")
            if (~history.pit_reliable | history.estimated).any():
                warnings.add("unverified_or_estimated_input")
        return {**values, "valid": not bool(reason), "invalid_reason": reason,
                "available_at": snapshot.decision_ts if history.empty else history.effective_available_at.max(),
                "input_lineage": canonical(history.bronze_id.tolist()),
                "input_hash": frame_hash(history), "availability_warnings": canonical(sorted(warnings))}


def validate_signals(signals: pd.DataFrame, definition: SignalDefinition):
    if not set(SIGNAL_COLUMNS) <= set(signals):
        raise ValueError("Incomplete signal interface")
    if signals.duplicated(["decision_ts", "asset_id"]).any():
        raise ValueError("Duplicate decision/asset signals")
    for row in signals.to_dict("records"):
        decision, available = utc(row["decision_ts"]), utc(row["available_at"])
        if available > decision:
            raise ValueError("Signal is unavailable at its decision timestamp")
        if row["asset_id"] not in definition.asset_series:
            raise ValueError("Unknown signal asset")
        if (row["rule_id"], row["rule_version"]) != (definition.rule_id, definition.version):
            raise ValueError("Signal specification identity mismatch")
        if not isinstance(row["valid"], (bool, np.bool_)):
            raise ValueError("Signal validity must be Boolean")
        if bool(row["invalid_reason"]) == bool(row["valid"]):
            raise ValueError("Invalid signals require a reason; valid signals must not have one")
        for output, fields in (("score", ("score",)), ("long_conditions", ("entry_long", "exit_long")),
                               ("short_conditions", ("entry_short", "exit_short"))):
            supported = output in definition.outputs
            for field in fields:
                value = row[field]
                missing = value is None or pd.isna(value)
                if not supported and not missing:
                    raise ValueError(f"Undeclared signal output: {field}")
                if supported and row["valid"]:
                    if missing or (field == "score" and not np.isfinite(value)):
                        raise ValueError(f"Missing supported output: {field}")
                    if field != "score" and not isinstance(value, (bool, np.bool_)):
                        raise ValueError(f"Condition must be Boolean: {field}")
                if not row["valid"] and not missing:
                    raise ValueError("Invalid signals cannot carry actionable outputs")
        if not row["input_hash"] or not row["input_lineage"]:
            raise ValueError("Signals require input lineage")
    return signals


def signals_at(rule: SignalRule, inputs: PointInTimeInputs, decision_ts) -> pd.DataFrame:
    snapshot = inputs.snapshot(decision_ts)
    members = inputs.universe.members(decision_ts)
    records = []
    for asset_id in sorted(rule.definition.asset_series):
        values = rule.evaluate(snapshot, asset_id)
        if inputs.universe.kind != "fixed" or inputs.universe.assets:
            if asset_id not in members:
                values.update(valid=False, invalid_reason="outside_known_universe", score=None,
                              entry_long=None, exit_long=None, entry_short=None, exit_short=None)
        records.append({**values, "decision_ts": utc(decision_ts), "asset_id": asset_id,
                        "rule_id": rule.definition.rule_id, "rule_version": rule.definition.version})
    return validate_signals(pd.DataFrame(records, columns=SIGNAL_COLUMNS), rule.definition)


def generate_signals(rule: SignalRule, inputs: PointInTimeInputs, decisions) -> pd.DataFrame:
    times = [utc(t) for t in decisions]
    if times != sorted(set(times)):
        raise ValueError("Decision timestamps must be unique and sorted")
    if not times:
        raise ValueError("At least one decision is required")
    records = [row for t in times for row in signals_at(rule, inputs, t).to_dict("records")]
    return pd.DataFrame(records, columns=SIGNAL_COLUMNS)
