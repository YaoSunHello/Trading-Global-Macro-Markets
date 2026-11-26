"""All-asset fixed sizing. Intent, persistent targets and broker holdings are distinct."""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Protocol

import numpy as np
import pandas as pd

from .provenance import utc
from .signals import SignalDefinition


@dataclass(frozen=True)
class SizingSpec:
    allocation: float = .4
    allocation_by_asset: dict[str, float] = field(default_factory=dict)
    weight_interpretation: str = "fraction_of_current_equity"
    per_asset_limit: float = .5
    gross_limit: float = .9
    net_min: float = 0.0
    net_max: float = .9
    cash_reserve: float = .1
    cost_buffer: float = 0.0
    allow_leverage: bool = False
    max_leverage: float = 1.0
    shared_capital: str = "pro_rata"
    lot_sizes: dict[str, int] = field(default_factory=dict)
    allow_short: bool = False
    rebalance: str = "on_change"
    rebalance_every: int = 1
    tolerance_weight: float = .0
    invalid_response: str = "retain"
    invalid_reduce_fraction: float = .5
    conflict: str = "exit"
    repeated_entry: str = "ignore"
    reversal: str = "close_then_reverse"

    def __post_init__(self):
        numeric = [self.allocation, self.per_asset_limit, self.gross_limit, self.net_min, self.net_max,
                   self.cash_reserve, self.cost_buffer, self.max_leverage, self.tolerance_weight,
                   self.invalid_reduce_fraction, *self.allocation_by_asset.values()]
        if not np.isfinite(numeric).all() or min(self.allocation, self.per_asset_limit, self.gross_limit) < 0:
            raise ValueError("Invalid exposure limits")
        if any(w < 0 for w in self.allocation_by_asset.values()):
            raise ValueError("Fixed allocations are nonnegative magnitudes")
        if self.weight_interpretation != "fraction_of_current_equity":
            raise ValueError("Fixed baseline supports equity-fraction target weights only")
        if not 0 <= self.cash_reserve < 1 or self.cost_buffer < 0 or self.tolerance_weight < 0:
            raise ValueError("Invalid reserve, buffer or tolerance")
        if self.net_min > 0 or self.net_max < 0 or self.net_min > self.net_max:
            raise ValueError("Net limits must include flat exposure")
        if self.max_leverage < 1 or (not self.allow_leverage and self.max_leverage != 1):
            raise ValueError("Leverage requires explicit permission")
        if self.shared_capital not in ("pro_rata", "sorted_priority"):
            raise ValueError("Declare deterministic shared-capital allocation")
        if any(type(lot) is not int or lot < 1 for lot in self.lot_sizes.values()):
            raise ValueError("Lot sizes must be positive integers")
        if self.rebalance not in ("on_change", "scheduled") or self.rebalance_every < 1:
            raise ValueError("Declare a valid rebalancing schedule")
        if self.invalid_response not in ("retain", "reduce", "exit") or not 0 <= self.invalid_reduce_fraction <= 1:
            raise ValueError("Declare invalid-signal response")
        if self.conflict not in ("exit", "error", "long", "short"):
            raise ValueError("Declare conflict precedence")
        if self.repeated_entry not in ("ignore", "rebalance"):
            raise ValueError("Repeated entries may ignore or rebalance, never implicitly accumulate")
        if self.reversal not in ("close_then_reverse", "ignore", "error"):
            raise ValueError("Declare reversal behavior")


@dataclass(frozen=True)
class PortfolioState:
    decision_ts: pd.Timestamp
    equity: float
    cash: float
    units: dict[str, float]
    prices: dict[str, float]

    def __post_init__(self):
        utc(self.decision_ts)
        if self.equity <= 0 or not np.isfinite([self.equity, self.cash, *self.prices.values()]).all():
            raise ValueError("Observable portfolio equity/prices must be finite and equity positive")
        if any(p <= 0 for p in self.prices.values()):
            raise ValueError("Observable sizing prices must be positive")


class PositionSizer(Protocol):
    def configuration(self) -> dict: ...
    def plan(self, signals: pd.DataFrame, state: PortfolioState) -> pd.DataFrame: ...


def resolve_direction(row, previous, spec):
    def flag(name):
        value = row[name]
        return False if value is None or pd.isna(value) else bool(value)
    long, short = flag("entry_long"), flag("entry_short")
    exit_long, exit_short = flag("exit_long"), flag("exit_short")
    conflicts = (long and exit_long) or (short and exit_short) or (long and short)
    if conflicts and spec.conflict == "error":
        raise ValueError("Conflicting signal conditions")
    if spec.conflict == "exit":
        long = long and not exit_long
        short = short and not exit_short
        if long and short:
            return 0
    if long and short:
        long, short = spec.conflict == "long", spec.conflict == "short"
    base = 0 if (previous > 0 and exit_long) or (previous < 0 and exit_short) else previous
    requested = 1 if long else -1 if short else base
    if requested < 0 and not spec.allow_short:
        raise ValueError("Short entry requires explicit permission")
    if requested and previous and requested != previous:
        if spec.reversal == "error":
            raise ValueError("Reversal forbidden by policy")
        if spec.reversal == "ignore":
            return base
    return requested


class FixedAllocationSizer:
    def __init__(self, definition: SignalDefinition, spec=SizingSpec()):
        if not ({"long_conditions", "short_conditions"} & set(definition.outputs)):
            raise ValueError("Fixed intent sizing requires declared Boolean conditions, not an implicit score threshold")
        if spec.allow_short and "short_conditions" not in definition.outputs:
            raise ValueError("Short sizing requires declared short conditions")
        self.assets = tuple(sorted(definition.asset_series))
        if (set(spec.allocation_by_asset) | set(spec.lot_sizes)) - set(self.assets):
            raise ValueError("Sizing configuration names unknown assets")
        self.spec = spec
        self._raw_weights = dict.fromkeys(self.assets, 0.0)
        self._weights = dict.fromkeys(self.assets, 0.0)
        self._targets = dict.fromkeys(self.assets, 0)
        self._step = 0

    def configuration(self):
        return {"type": "fixed_allocation", "spec": self.spec}

    def _constrain(self, raw):
        spec = self.spec
        weights = {a: float(np.clip(w, -spec.per_asset_limit, spec.per_asset_limit)) for a, w in raw.items()}
        leverage = spec.max_leverage if spec.allow_leverage else 1.0
        budget = min(spec.gross_limit, (leverage - spec.cash_reserve) / (1 + spec.cost_buffer))
        gross = sum(abs(w) for w in weights.values())
        if gross > budget:
            if spec.shared_capital == "pro_rata":
                weights = {a: w * budget / gross for a, w in weights.items()}
            else:
                remaining = budget
                for asset in self.assets:
                    amount = min(abs(weights[asset]), remaining)
                    weights[asset] = math.copysign(amount, weights[asset])
                    remaining -= amount
        net = sum(weights.values())
        if net > spec.net_max:
            positive = sum(w for w in weights.values() if w > 0)
            factor = max(0.0, 1 - (net - spec.net_max) / positive)
            weights = {a: w * factor if w > 0 else w for a, w in weights.items()}
        elif net < spec.net_min:
            negative = sum(-w for w in weights.values() if w < 0)
            factor = max(0.0, 1 - (spec.net_min - net) / negative)
            weights = {a: w * factor if w < 0 else w for a, w in weights.items()}
        return weights

    @staticmethod
    def _lot_units(weight, equity, price, lot):
        lots = weight * equity / price / lot
        nearest = round(lots)
        if math.isclose(lots, nearest, rel_tol=0.0, abs_tol=1e-10):
            lots = nearest
        return math.trunc(lots) * lot

    def plan(self, signals, state):
        if set(signals.asset_id) != set(self.assets) or signals.asset_id.duplicated().any():
            raise ValueError("One signal per portfolio asset is required at each decision")
        if set(state.prices) != set(self.assets) or set(state.units) != set(self.assets):
            raise ValueError("Sizing requires observable prices and positions for all assets")
        if any(utc(t) != utc(state.decision_ts) for t in signals.decision_ts):
            raise ValueError("Signal and portfolio decision timestamps differ")
        reasons, refresh = {}, {}
        for row in signals.to_dict("records"):
            asset = row["asset_id"]
            previous = int(np.sign(self._raw_weights[asset]))
            refresh[asset] = False
            if not row["valid"]:
                reasons[asset] = f"invalid_{self.spec.invalid_response}:{row['invalid_reason']}"
                if self.spec.invalid_response == "exit":
                    self._raw_weights[asset] = 0.0
                elif self.spec.invalid_response == "reduce":
                    self._raw_weights[asset] *= self.spec.invalid_reduce_fraction
            else:
                direction = resolve_direction(row, previous, self.spec)
                reasons[asset] = "intent_changed" if direction != previous else "persistent_intent"
                if direction != previous:
                    self._raw_weights[asset] = direction * self.spec.allocation_by_asset.get(asset, self.spec.allocation)
                if self.spec.repeated_entry == "rebalance" and direction:
                    field = "entry_long" if direction > 0 else "entry_short"
                    refresh[asset] = row[field] is not None and not pd.isna(row[field]) and bool(row[field])
        constrained = self._constrain(self._raw_weights)
        rows = []
        schedule = self.spec.rebalance == "scheduled" and self._step % self.spec.rebalance_every == 0
        by_asset = signals.set_index("asset_id")
        for asset in self.assets:
            weight = constrained[asset]
            changed = not math.isclose(weight, self._weights[asset], abs_tol=1e-12)
            lot = self.spec.lot_sizes.get(asset, 1)
            calculated = self._lot_units(weight, state.equity, state.prices[asset], lot)
            invalid_retain = not by_asset.loc[asset, "valid"] and self.spec.invalid_response == "retain"
            if changed or schedule or refresh[asset]:
                deviation = abs((calculated - state.units[asset]) * state.prices[asset] / state.equity)
                if not invalid_retain and (changed or deviation > self.spec.tolerance_weight):
                    self._targets[asset] = calculated
            rows.append({"decision_ts": utc(state.decision_ts), "asset_id": asset,
                         "raw_weight": self._raw_weights[asset], "target_weight": weight,
                         "target_units": self._targets[asset], "reference_price": state.prices[asset],
                         "actual_units": state.units[asset], "equity_at_decision": state.equity,
                         "reason": reasons[asset]})
            self._weights[asset] = weight
        # Persistent shares can drift above constraints even when nominal intent did not change.
        # Bound the actual requested units together, not only the nominal allocation weights.
        for _ in range(2):
            unit_weights = {a: self._targets[a] * state.prices[a] / state.equity for a in self.assets}
            bounded = self._constrain(unit_weights)
            for asset in self.assets:
                self._targets[asset] = self._lot_units(
                    bounded[asset], state.equity, state.prices[asset], self.spec.lot_sizes.get(asset, 1))
        final = {a: self._targets[a] * state.prices[a] / state.equity for a in self.assets}
        if not self.spec.net_min - 1e-10 <= sum(final.values()) <= self.spec.net_max + 1e-10:
            raise ValueError("Lot rounding cannot represent net limits; use smaller lots or wider net limits")
        for row in rows:
            asset = row["asset_id"]
            if row["target_units"] != self._targets[asset]:
                row["reason"] += ";portfolio_constraint_override"
            row["target_units"] = self._targets[asset]
            row["requested_weight"] = final[asset]
        self._step += 1
        return pd.DataFrame(rows)


def validate_targets(plan, state, assets, spec):
    """The execution boundary rejects unsafe custom plans rather than silently changing them."""
    if not {"decision_ts", "asset_id", "target_units"} <= set(plan):
        raise ValueError("Sizer output requires decision_ts, asset_id and target_units")
    if set(plan.asset_id) != set(assets) or plan.asset_id.duplicated().any():
        raise ValueError("Sizer must plan all portfolio assets together")
    weights = {}
    for row in plan.to_dict("records"):
        asset, units = row["asset_id"], row["target_units"]
        if utc(row["decision_ts"]) != utc(state.decision_ts):
            raise ValueError("Target and portfolio timestamps differ")
        lot = spec.lot_sizes.get(asset, 1)
        if not np.isfinite(units) or not math.isclose(units / lot, round(units / lot), abs_tol=1e-10):
            raise ValueError("Target units must be finite lot multiples")
        if units < 0 and not spec.allow_short:
            raise ValueError("Target short exposure lacks permission")
        weights[asset] = units * state.prices[asset] / state.equity
        if abs(weights[asset]) > spec.per_asset_limit + 1e-10:
            raise ValueError("Target exceeds per-asset limit")
    leverage = spec.max_leverage if spec.allow_leverage else 1.0
    budget = min(spec.gross_limit, (leverage - spec.cash_reserve) / (1 + spec.cost_buffer))
    if sum(abs(w) for w in weights.values()) > budget + 1e-10:
        raise ValueError("Targets exceed shared capital/gross limit")
    if not spec.net_min - 1e-10 <= sum(weights.values()) <= spec.net_max + 1e-10:
        raise ValueError("Targets exceed net limits")
    return plan
