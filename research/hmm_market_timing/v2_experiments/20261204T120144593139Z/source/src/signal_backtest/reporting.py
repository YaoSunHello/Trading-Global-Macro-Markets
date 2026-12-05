"""Declared session sampling, guarded performance metrics and separate execution accounting."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .market import MarketData
from .provenance import utc


@dataclass(frozen=True)
class ReportingSpec:
    sessions_per_year: int = 252
    annual_risk_free: float = 0.0
    min_risk_periods: int = 20
    min_cagr_days: int = 365
    benchmark: str | None = None
    reserved_from: str | None = None

    def __post_init__(self):
        if self.sessions_per_year < 1 or self.min_risk_periods < 2 or self.min_cagr_days < 1:
            raise ValueError("Declare valid metric sampling and minimum samples")
        if not np.isfinite(self.annual_risk_free) or self.annual_risk_free <= -1:
            raise ValueError("Risk-free assumption must be a finite annual effective rate > -1")
        if self.reserved_from:
            utc(self.reserved_from)


def _metrics(equity, initial, start, spec):
    values = equity.to_numpy(dtype=float)
    previous = np.r_[initial, values[:-1]]
    returns = values / previous - 1
    result = {"periods": len(values), "total_return": float(values[-1] / initial - 1),
              "cagr": None, "annualized_volatility": None, "sharpe": None,
              "maximum_drawdown": float(np.min(np.r_[initial, values] /
                                               np.maximum.accumulate(np.r_[initial, values]) - 1))}
    days = (equity.index[-1] - start).total_seconds() / 86400
    if days >= spec.min_cagr_days and values[-1] > 0:
        result["cagr"] = float((values[-1] / initial) ** (365.25 / days) - 1)
    risk_returns = returns[1:] if equity.index[0] == start else returns
    result["risk_periods"] = len(risk_returns)
    if len(risk_returns) >= spec.min_risk_periods:
        sd = float(np.std(risk_returns, ddof=1))
        result["annualized_volatility"] = sd * np.sqrt(spec.sessions_per_year)
        if sd > 0:
            rf = (1 + spec.annual_risk_free) ** (1 / spec.sessions_per_year) - 1
            result["sharpe"] = float((risk_returns.mean() - rf) / sd * np.sqrt(spec.sessions_per_year))
    return result, returns


def portfolio_report(outputs, markets: MarketData, initial_cash, spec: ReportingSpec):
    curve = outputs["equity_curve"].set_index("timestamp")
    if spec.benchmark and spec.benchmark not in markets.assets:
        raise ValueError("Unknown portfolio benchmark")
    metrics, returns = _metrics(curve.equity, initial_cash, curve.index[0], spec)
    daily = curve.reset_index()[["timestamp", "equity"]]
    daily["net_return"] = returns
    daily["sample"] = daily.timestamp.map(
        lambda t: "reserved" if spec.reserved_from and t >= utc(spec.reserved_from) else "design")
    fills, orders, trades = outputs["fills"], outputs["orders"], outputs["trades"]
    turnover = float((fills.notional.abs() / fills.equity_at_submission).sum())
    metrics.update(one_way_turnover=turnover, commission_cost=float(fills.commission.sum()),
                   slippage_cost=float(fills.slippage_cost.sum()),
                   fill_count=len(fills), submitted_orders=int(orders.event.eq("Created").sum()),
                   closed_trades=int(trades.is_closed.sum()),
                   order_failures=int(orders.event.isin(["Rejected", "Margin", "Expired"]).sum()),
                   canceled_orders=int(orders.event.eq("Canceled").sum()),
                   partial_notifications=int(orders.event.eq("Partial").sum()),
                   deferred_unsafe_additions=len(outputs["execution_blocks"]),
                   pending_at_end=int(curve.pending_orders.iloc[-1]),
                   mean_gross_exposure=float(curve.gross_exposure.mean()),
                   maximum_gross_exposure=float(curve.gross_exposure.max()),
                   mean_net_exposure=float(curve.net_exposure.mean()),
                   mean_absolute_requested_realized_weight_gap=float(
                       (outputs["positions"].requested_weight_at_mark - outputs["positions"].actual_weight).abs().mean()),
                   sampling="session-close arithmetic returns; initial baseline excluded from risk metrics; ddof=1",
                   risk_free=f"constant annual effective rate {spec.annual_risk_free}; no cash interest accrual",
                   turnover_definition="sum(abs(fill notional) / equity at submission), one-way, not annualized",
                   cost_definition="commission paid; adverse slippage versus execution-bar open, already in PnL")
    benchmark_rows = []
    if spec.benchmark:
        prices = markets.bars(spec.benchmark).close.reindex(curve.index)
        if prices.isna().any():
            raise ValueError("Benchmark must cover every portfolio session")
        benchmark_equity = initial_cash * prices / prices.iloc[0]
        benchmark_metrics, benchmark_returns = _metrics(benchmark_equity, initial_cash, curve.index[0], spec)
        metrics["benchmark"] = {"asset_id": spec.benchmark, **benchmark_metrics,
                                "convention": "frictionless buy-and-hold from first session close; no financing",
                                "total_return_difference": metrics["total_return"] - benchmark_metrics["total_return"]}
        benchmark_rows = [{"timestamp": t, "asset_id": spec.benchmark, "equity": e, "return": r}
                          for t, e, r in zip(curve.index, benchmark_equity, benchmark_returns)]
    splits = []
    if spec.reserved_from:
        for name in ("design", "reserved"):
            mask = daily["sample"] == name
            if not mask.any():
                continue
            selected = curve.equity.loc[mask.to_numpy()]
            first = curve.index.get_loc(selected.index[0])
            baseline = initial_cash if first == 0 else float(curve.equity.iloc[first - 1])
            start = curve.index[0] if first == 0 else curve.index[first - 1]
            part, _ = _metrics(selected, baseline, start, spec)
            splits.append({"sample": name, **part,
                           "convention": "actual full-path returns; no restarted positions or new entry costs"})
    monthly_equity = curve.equity.resample("ME").last()
    monthly_returns = monthly_equity / monthly_equity.shift(1).fillna(initial_cash) - 1
    monthly = pd.DataFrame({"timestamp": monthly_equity.index, "equity": monthly_equity.values,
                            "net_return": monthly_returns.values})
    return metrics, {"periodic_returns": daily, "monthly_returns": monthly,
                     "benchmark_curve": pd.DataFrame(benchmark_rows, columns=["timestamp", "asset_id", "equity", "return"]),
                     "period_results": pd.DataFrame(splits)}


def readable_summary(signal_outputs, metrics, warnings, frozen_sha):
    coverage = signal_outputs["signal_coverage"]
    # Coverage counts below are primary horizon only, avoiding duplicate decisions across horizons.
    primary = coverage[(coverage["sample"] == "all") &
                       (coverage.horizon_sessions == coverage.horizon_sessions.min())]
    lines = ["# Signal evaluation and portfolio simulation", "",
             "**Implementation demonstration, not evidence of profitability.**", "",
             f"Frozen run: `{frozen_sha}`.",
             f"Primary-horizon coverage: {int(primary.valid_signals.sum())}/{int(primary.decisions.sum())} "
             f"valid signals; {int(primary.censored_labels.sum())} censored labels.", "",
             "Signal estimates are descriptive. Overlapping session labels are not independent samples; "
             "no IID p-values are reported. Cycle intervals, when enabled, require the declared coverage gates."]
    if metrics:
        lines += ["", f"Net total return: {metrics['total_return']:.6%}; "
                  f"maximum drawdown: {metrics['maximum_drawdown']:.6%}.",
                  f"Commission paid: {metrics['commission_cost']:.6f}; "
                  f"adverse slippage: {metrics['slippage_cost']:.6f}; "
                  f"fills: {metrics['fill_count']}; order failures: {metrics['order_failures']}.",
                  "CAGR, volatility and Sharpe are null when their declared minimum samples are not met. "
                  "See performance.json for sampling, benchmark and cost definitions."]
    lines += ["", "## Assumptions and limitations", ""]
    lines += [f"- {warning}" for warning in warnings]
    lines += ["", "Signals, labels, requested targets, order lifecycle, fills and realized holdings are separate artifacts.",
              "Specifications and input hashes were frozen before outcome calculation. Existing research artifacts were not modified.", ""]
    return "\n".join(lines)
