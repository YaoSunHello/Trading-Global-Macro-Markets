"""One explicit run, without parameter search or modification of earlier research."""
from __future__ import annotations

from datetime import datetime, timezone

from .evaluation import EvaluationSpec, evaluate_signals
from .execution import ExecutionSpec, run_portfolio
from .inputs import PointInTimeInputs
from .market import MarketData
from .provenance import FrozenRun, frame_hash, utc
from .reporting import ReportingSpec, portfolio_report, readable_summary
from .signals import SignalRule, generate_signals
from .sizing import PositionSizer, SizingSpec


def run_pipeline(out, rule: SignalRule, inputs: PointInTimeInputs, markets: MarketData, decisions,
                 evaluation: EvaluationSpec, sizing=SizingSpec(), execution=ExecutionSpec(),
                 reporting=ReportingSpec(), mode="both", position_sizer: PositionSizer | None = None):
    if mode not in ("both", "signal"):
        raise ValueError("Use both or signal-only evaluation; no implicit strategy search")
    if reporting.reserved_from and any(utc(c.start) < utc(reporting.reserved_from) < utc(c.end)
                                      for c in evaluation.cycles):
        raise ValueError("Portfolio reserved boundary must not split a declared independent cycle")
    started_at = datetime.now(timezone.utc).isoformat()
    signals = generate_signals(rule, inputs, decisions)
    configuration = {"rule": rule.configuration(), "signal_definition": rule.definition,
                     "point_in_time": inputs.configuration(),
                     "evaluation": evaluation, "sizing": sizing, "execution": execution,
                     "reporting": reporting, "price_convention": markets.convention, "mode": mode}
    if position_sizer is not None:
        configuration["position_sizer"] = position_sizer.configuration()
    identities = {**inputs.identities(), **markets.identities(), "signals": frame_hash(signals)}
    frozen = FrozenRun.create(out, configuration, identities)
    try:
        analysis = evaluate_signals(signals, rule.definition, markets, evaluation, frozen)
        outputs = {"signals": signals, **analysis}
        metrics = None
        if mode == "both":
            portfolio = run_portfolio(rule, inputs, signals, markets, sizing, execution, frozen, position_sizer)
            metrics, reports = portfolio_report(portfolio, markets, execution.initial_cash, reporting)
            outputs.update(portfolio)
            outputs.update(reports)
        warnings = [
            "Default signal timing is session close; market orders first execute at the next session open.",
            "Reductions and reversals close first; additions wait for their confirmed fills, potentially an extra session.",
            "Future execution prices can cause margin rejection or realized exposure drift despite feasible decision-time targets.",
            "Daily OHLC does not reveal intrabar paths, queue priority or market impact; per-order volume caps "
            "use total session volume, not verified liquidity at the opening instant.",
            "Uninvested cash earns zero; financing and stock-borrow charges are not modeled.",
            "The simulated broker makes sale proceeds available immediately; exchange settlement delays are not modeled.",
            "No terminal liquidation is forced; open positions and pending orders remain visible.",
            f"Price basis: {markets.convention.basis}; corporate actions: {markets.convention.corporate_actions}; "
            f"dividends: {markets.convention.dividends}.",
            markets.convention.availability_note,
            f"Universe: {inputs.universe.kind}; {inputs.universe.note}.",
            evaluation.reserved_note,
            "Descriptive signal associations and a working simulator are not validated predictive evidence.",
        ]
        if markets.convention.reconstructed or signals.availability_warnings.str.contains("reconstructed").any():
            warnings.append("Historical availability was reconstructed; this is not verified historical point-in-time evidence.")
        if signals.availability_warnings.str.contains("unverified").any():
            warnings.append("Some decision inputs have ingestion-only availability or are estimates; see per-signal lineage.")
        if markets.convention.basis == "uniformly_adjusted_ohlc":
            warnings.append("Back-adjusted OHLC simulates adjusted units, not historical share lots or raw executable quotations.")
        current_configuration = {**configuration, "rule": rule.configuration(),
                                 "signal_definition": rule.definition, "point_in_time": inputs.configuration()}
        if position_sizer is not None:
            current_configuration["position_sizer"] = position_sizer.configuration()
        frozen.verify(current_configuration,
                      {**inputs.identities(), **markets.identities(), "signals": frame_hash(signals)})
        for name, frame in outputs.items():
            frozen.write_frame(name, frame)
        if metrics is not None:
            frozen.write_json("performance", metrics)
        frozen.write_json("run_metadata", {"started_at": started_at,
                          "completed_at": datetime.now(timezone.utc).isoformat(),
                          "frozen_sha256": frozen.sha256, "status": "complete",
                          "assumptions_and_warnings": warnings,
                          "validation_scope": "implementation correctness; no claim of empirical predictive evidence"})
        with (frozen.path / "SUMMARY.md").open("x") as stream:
            stream.write(readable_summary(analysis, metrics, warnings, frozen.sha256))
        return {"run": frozen, "outputs": outputs, "performance": metrics}
    except Exception as exc:
        frozen.write_json("failure", {"status": "failed", "error_type": type(exc).__name__, "message": str(exc)})
        raise
