"""Backtrader adapter with deterministic target reconciliation and an auditable order lifecycle."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .inputs import PointInTimeInputs
from .market import MarketData
from .provenance import FrozenRun, frame_hash, utc
from .signals import SignalRule, signals_at, validate_signals
from .sizing import FixedAllocationSizer, PortfolioState, PositionSizer, SizingSpec, validate_targets


@dataclass(frozen=True)
class ExecutionSpec:
    initial_cash: float = 10000.0
    commission_fraction: float = .001
    slippage_fraction: float = .001
    slippage_cap_within_bar: bool = True
    signal_mode: str = "precomputed"
    runonce: bool = False
    execution: str = "market_next_open"
    cheat_on_close: bool = False
    cheat_on_open: bool = False
    volume_participation: float | None = None
    replacement: str = "cancel_then_replan"
    capital_plan: str = "reductions_first_then_additions"
    failure_retry: str = "until_target_changes"

    def __post_init__(self):
        if not np.isfinite([self.initial_cash, self.commission_fraction, self.slippage_fraction]).all():
            raise ValueError("Execution assumptions must be finite")
        if self.initial_cash <= 0 or self.commission_fraction < 0 or not 0 <= self.slippage_fraction < 1:
            raise ValueError("Invalid cash, commission or slippage")
        if self.signal_mode not in ("precomputed", "incremental"):
            raise ValueError("Unknown signal execution mode")
        if self.execution != "market_next_open" or self.cheat_on_close or self.cheat_on_open:
            raise ValueError("Only non-cheating next-session-open market execution is implemented")
        if self.volume_participation is not None and not 0 <= self.volume_participation <= 1:
            raise ValueError("Volume participation must be a fraction in [0, 1]")
        if self.replacement != "cancel_then_replan" or self.capital_plan != "reductions_first_then_additions":
            raise ValueError("Unsupported order replacement/capital plan")
        if self.failure_retry not in ("until_target_changes", "next_decision"):
            raise ValueError("Declare failed-order retry behavior")


class OrderLedger:
    """Testable bookkeeping independent of broker objects; fills are cumulative-delta reconciled."""

    ACTIVE = {"Created", "Submitted", "Accepted", "Partial"}
    TERMINAL = {"Completed", "Canceled", "Expired", "Rejected", "Margin"}
    FAILURES = {"Rejected", "Margin", "Expired"}

    def __init__(self):
        self.orders = {}
        self.pending = {}
        self.failures = {}
        self.events = []
        self.fills = []

    def submit(self, ref, asset, size, target, desired, submitted_ts, reference_price, equity, reduction):
        if asset in self.pending:
            raise ValueError("Duplicate outstanding order for asset")
        record = {"order_ref": len(self.orders) + 1, "asset_id": asset, "requested_size": size,
                  "stage_target_units": target, "desired_units": desired, "submitted_ts": utc(submitted_ts),
                  "reference_price": reference_price, "equity_at_submission": equity, "reduction": reduction,
                  "status": "Created", "filled_size": 0.0, "filled_notional": 0.0, "commission": 0.0,
                  "cancel_requested": False}
        self.orders[ref] = record
        self.pending[asset] = ref
        self.events.append({**record, "notification_ts": utc(submitted_ts), "event": "Created"})

    def request_cancel(self, ref, when):
        record = self.orders[ref]
        if record["cancel_requested"]:
            return False
        record["cancel_requested"] = True
        self.events.append({**record, "notification_ts": utc(when), "event": "CancelRequested"})
        return True

    def notify(self, ref, status, cumulative_size, average_price, cumulative_commission,
               notification_ts, fill_ts=None, execution_reference=None):
        if status not in self.ACTIVE | self.TERMINAL:
            raise ValueError("Unrecognized order status")
        record = self.orders[ref]
        if record["status"] in self.TERMINAL:
            raise ValueError("Terminal orders cannot receive further updates")
        if (cumulative_size * record["requested_size"] < 0 or
                abs(cumulative_size) > abs(record["requested_size"]) + 1e-9 or
                abs(cumulative_size) < abs(record["filled_size"]) - 1e-9):
            raise ValueError("Invalid cumulative fill size")
        delta = cumulative_size - record["filled_size"]
        notional = cumulative_size * average_price
        commission = cumulative_commission - record["commission"]
        if delta:
            fill_ts = utc(fill_ts)
            if fill_ts <= record["submitted_ts"]:
                raise RuntimeError("Close-derived order filled before or at its decision close")
            price = (notional - record["filled_notional"]) / delta
            self.fills.append({"order_ref": record["order_ref"], "asset_id": record["asset_id"],
                               "submitted_ts": record["submitted_ts"], "fill_ts": fill_ts, "size": delta,
                               "price": price, "notional": delta * price, "commission": commission,
                               "execution_reference_price": execution_reference,
                               "slippage_cost": (price - execution_reference) * delta
                               if execution_reference is not None else np.nan,
                               "equity_at_submission": record["equity_at_submission"]})
        elif abs(commission) > 1e-10:
            raise RuntimeError("Commission changed without a fill")
        record.update(status=status, filled_size=cumulative_size, filled_notional=notional,
                      commission=cumulative_commission)
        self.events.append({**record, "notification_ts": utc(notification_ts), "event": status})
        if status in self.TERMINAL:
            self.pending.pop(record["asset_id"], None)
            if status in self.FAILURES:
                self.failures[record["asset_id"]] = record["desired_units"]

    def remaining(self, asset):
        record = self.orders[self.pending[asset]]
        return record["requested_size"] - record["filled_size"]

    def blocks(self, asset, desired, retry):
        return retry == "until_target_changes" and self.failures.get(asset) == desired


def run_portfolio(rule: SignalRule, inputs: PointInTimeInputs, signals: pd.DataFrame, markets: MarketData,
                  sizing: SizingSpec, spec: ExecutionSpec, frozen: FrozenRun,
                  position_sizer: PositionSizer | None = None) -> dict[str, pd.DataFrame]:
    try:
        import backtrader as bt
    except ImportError as exc:
        raise ImportError("Portfolio execution requires: pip install -e '.[backtest]'") from exc
    validate_signals(signals, rule.definition)
    components = {"rule": rule.configuration(), "signal_definition": rule.definition,
                  "point_in_time": inputs.configuration(),
                  "sizing": sizing, "execution": spec, "price_convention": markets.convention}
    if position_sizer is not None:
        components["position_sizer"] = position_sizer.configuration()
    identities = {**inputs.identities(), **markets.identities(), "signals": frame_hash(signals)}
    frozen.verify(components, identities)
    calendar = markets.synchronized_calendar()
    assets = tuple(sorted(rule.definition.asset_series))
    if not set(assets) <= set(markets.assets):
        raise ValueError("Missing tradable instrument feed")
    decisions = pd.DatetimeIndex(sorted(signals.decision_ts.unique()))
    if not decisions.isin(calendar).all():
        raise ValueError("Portfolio decisions must be synchronized session closes")
    sizer = position_sizer if position_sizer is not None else FixedAllocationSizer(rule.definition, sizing)
    bars = {asset: markets.bars(asset) for asset in assets}
    ledger = OrderLedger()
    snapshots, positions, targets, executed_signals, trades, blocks = [], [], [], [], [], []

    class PortfolioStrategy(bt.Strategy):
        def __init__(self):
            self.feeds = {data._name: data for data in self.datas}
            self.broker_orders = {}
            self.desired = dict.fromkeys(assets, 0)
            self.trade_ids = {}

        def clock(self):
            return pd.Timestamp(bt.num2date(self.datetime[0])).tz_localize("UTC")

        def notify_order(self, order):
            if order.ref not in ledger.orders:
                raise RuntimeError("Untracked broker order")
            asset = order.data._name
            status = order.getstatusname()
            fill_ts, reference = None, None
            if order.executed.size != ledger.orders[order.ref]["filled_size"]:
                execution_close = pd.Timestamp(bt.num2date(order.executed.dt)).tz_localize("UTC")
                frame = bars[asset]
                fill_ts = frame.loc[execution_close, "open_ts"]
                reference = float(frame.loc[execution_close, "open"])
            ledger.notify(order.ref, status, order.executed.size, order.executed.price,
                          order.executed.comm, self.clock(), fill_ts, reference)

        def notify_trade(self, trade):
            if trade.ref not in self.trade_ids:
                self.trade_ids[trade.ref] = len(self.trade_ids) + 1
            trades.append({"trade_id": self.trade_ids[trade.ref], "asset_id": trade.data._name,
                           "notification_ts": self.clock(), "is_closed": trade.isclosed,
                           "size": trade.size, "average_price": trade.price,
                           "gross_pnl": trade.pnl, "net_pnl": trade.pnlcomm,
                           "commission": trade.commission, "bars_held": trade.barlen})

        def reconcile(self, state):
            safe_to_add = True
            try:
                validate_targets(pd.DataFrame([
                    {"decision_ts": state.decision_ts, "asset_id": asset, "target_units": self.desired[asset]}
                    for asset in assets]), state, assets, sizing)
            except ValueError:
                safe_to_add = False
            stage = {asset: 0 if state.units[asset] * self.desired[asset] < 0 else self.desired[asset]
                     for asset in assets}
            canceling = False
            for asset in assets:
                if asset in ledger.pending:
                    ref = ledger.pending[asset]
                    expected = state.units[asset] + ledger.remaining(asset)
                    if abs(expected - stage[asset]) > 1e-9:
                        if ledger.request_cancel(ref, state.decision_ts):
                            self.cancel(self.broker_orders[ref])
                        canceling = True
            reductions = {asset for asset in assets if abs(stage[asset]) < abs(state.units[asset])}
            pending_reduction = any(ledger.orders[ref]["reduction"] for ref in ledger.pending.values())
            for asset in assets:
                if asset in ledger.pending or ledger.blocks(asset, self.desired[asset], spec.failure_retry):
                    continue
                delta = stage[asset] - state.units[asset]
                if abs(delta) < sizing.lot_sizes.get(asset, 1):
                    continue
                reducing = asset in reductions
                if not reducing and not safe_to_add:
                    blocks.append({"timestamp": state.decision_ts, "asset_id": asset,
                                   "desired_units": self.desired[asset],
                                   "reason": "persistent_target_exceeds_current_constraints"})
                    continue
                if not reducing and (reductions or pending_reduction or canceling):
                    continue
                order = (self.buy if delta > 0 else self.sell)(
                    data=self.feeds[asset], size=abs(delta), exectype=bt.Order.Market)
                self.broker_orders[order.ref] = order
                ledger.submit(order.ref, asset, delta, stage[asset], self.desired[asset],
                              state.decision_ts, state.prices[asset], state.equity, reducing)

        def next(self):
            when = self.clock()
            prices = {asset: float(self.feeds[asset].close[0]) for asset in assets}
            units = {asset: float(self.getposition(self.feeds[asset]).size) for asset in assets}
            state = PortfolioState(when, float(self.broker.getvalue()), float(self.broker.getcash()), units, prices)
            if when in decisions:
                batch = signals_at(rule, inputs, when) if spec.signal_mode == "incremental" else (
                    signals.loc[signals.decision_ts == when].copy())
                executed_signals.append(batch)
                plan = validate_targets(sizer.plan(batch, state), state, assets, sizing)
                targets.append(plan)
                self.desired = dict(zip(plan.asset_id, plan.target_units))
            self.reconcile(state)
            gross = sum(abs(units[a] * prices[a]) for a in assets) / state.equity
            net = sum(units[a] * prices[a] for a in assets) / state.equity
            snapshots.append({"timestamp": when, "cash": state.cash, "equity": state.equity,
                              "gross_exposure": gross, "net_exposure": net,
                              "pending_orders": len(ledger.pending)})
            for asset in assets:
                positions.append({"timestamp": when, "asset_id": asset, "actual_units": units[asset],
                                  "desired_units": self.desired[asset], "close_price": prices[asset],
                                  "actual_weight": units[asset] * prices[asset] / state.equity,
                                  "requested_weight_at_mark": self.desired[asset] * prices[asset] / state.equity})

    engine = bt.Cerebro(cheat_on_open=False, stdstats=False)
    engine.broker.setcash(spec.initial_cash)
    engine.broker.set_coc(False)
    engine.broker.set_coo(False)
    engine.broker.set_shortcash(True)
    engine.broker.setcommission(commission=spec.commission_fraction, percabs=True,
                                stocklike=True, leverage=sizing.max_leverage if sizing.allow_leverage else 1.0)
    engine.broker.set_slippage_perc(spec.slippage_fraction, slip_open=True,
                                    slip_match=spec.slippage_cap_within_bar, slip_out=False)
    if spec.volume_participation is not None:
        # A per-order, per-bar cap, not a market-wide queue or impact model.
        def filler(order, price, ago):
            lot = sizing.lot_sizes.get(order.data._name, 1)
            capacity = int(order.data.volume[ago] * spec.volume_participation / lot) * lot
            return min(abs(order.executed.remsize), capacity)
        engine.broker.set_filler(filler)
    for asset in assets:
        frame = bars[asset].drop(columns="open_ts")
        frame.index = frame.index.tz_convert("UTC").tz_localize(None)
        engine.adddata(bt.feeds.PandasData(dataname=frame), name=asset)
    engine.addstrategy(PortfolioStrategy)
    engine.run(runonce=spec.runonce, preload=True, tradehistory=True)
    actual_signals = pd.DataFrame(
        [row for batch in executed_signals for row in batch.to_dict("records")], columns=signals.columns)
    if frame_hash(actual_signals) != frame_hash(signals):
        raise RuntimeError("Incremental/precomputed signal paths disagree")
    current_components = {"rule": rule.configuration(), "signal_definition": rule.definition,
                          "point_in_time": inputs.configuration(), "sizing": sizing,
                          "execution": spec, "price_convention": markets.convention}
    if position_sizer is not None:
        current_components["position_sizer"] = position_sizer.configuration()
    frozen.verify(current_components,
                  {**inputs.identities(), **markets.identities(), "signals": frame_hash(signals)})
    order_columns = ["order_ref", "asset_id", "requested_size", "stage_target_units", "desired_units",
                     "submitted_ts", "reference_price", "equity_at_submission", "reduction", "status",
                     "filled_size", "filled_notional", "commission", "cancel_requested", "notification_ts", "event"]
    fill_columns = ["order_ref", "asset_id", "submitted_ts", "fill_ts", "size", "price", "notional",
                    "commission", "execution_reference_price", "slippage_cost", "equity_at_submission"]
    trade_columns = ["trade_id", "asset_id", "notification_ts", "is_closed", "size", "average_price",
                     "gross_pnl", "net_pnl", "commission", "bars_held"]
    return {"execution_signals": actual_signals, "requested_targets": pd.concat(targets, ignore_index=True),
            "equity_curve": pd.DataFrame(snapshots), "positions": pd.DataFrame(positions),
            "orders": pd.DataFrame(ledger.events, columns=order_columns),
            "fills": pd.DataFrame(ledger.fills, columns=fill_columns),
            "trades": pd.DataFrame(trades, columns=trade_columns),
            "execution_blocks": pd.DataFrame(blocks, columns=["timestamp", "asset_id", "desired_units", "reason"])}
