"""Acceptance cases with independent arithmetic, causal perturbations and actual broker runs."""
from dataclasses import replace
import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from signal_backtest.evaluation import CyclePeriod, EvaluationSpec, evaluate_signals
from signal_backtest.example import example_run, fixture
from signal_backtest.execution import ExecutionSpec, OrderLedger, run_portfolio
from signal_backtest.inputs import InputPolicy, InputRequirement, PointInTimeInputs, Universe
from signal_backtest.market import MarketData, PriceConvention
from signal_backtest.pipeline import run_pipeline
from signal_backtest.provenance import FrozenRun, canonical, frame_hash
from signal_backtest.reporting import ReportingSpec, portfolio_report
from signal_backtest.signals import MomentumRule, SignalDefinition, generate_signals, signals_at, validate_signals
from signal_backtest.sizing import FixedAllocationSizer, PortfolioState, SizingSpec, resolve_direction


def momentum(inputs):
    mapping = {r.series_id.split(".")[0]: r.series_id for r in inputs.requirements}
    return MomentumRule(SignalDefinition("momentum", "1", mapping, ("score", "long_conditions"),
                                         "fractional_return", "higher trailing return"))


def seal(path, rule, inputs, markets, signals, evaluation, sizing=SizingSpec(), execution=ExecutionSpec()):
    return FrozenRun.create(path, {"rule": rule.configuration(), "signal_definition": rule.definition,
                            "point_in_time": inputs.configuration(),
                            "price_convention": markets.convention, "evaluation": evaluation,
                            "sizing": sizing, "execution": execution},
                            {**inputs.identities(), **markets.identities(), "signals": frame_hash(signals)})


class MarkerRule:
    """Fixture intent is an available observation, not a future outcome or broker holding."""

    def __init__(self, mapping, score=False):
        outputs = ("long_conditions", "short_conditions") + (("score",) if score else ())
        self.definition = SignalDefinition("marker", "1", mapping, outputs,
                                           "fixture_marker" if score else None,
                                           "higher marker" if score else None)

    def configuration(self):
        return {"type": "fixture_marker", "definition": self.definition}

    def evaluate(self, snapshot, asset):
        series = self.definition.asset_series[asset]
        history = snapshot.history(series).tail(1)
        reason = snapshot.invalid_reason(series)
        marker = float(history.value.iloc[-1]) if not reason else None
        valid = not bool(reason)
        return {"score": marker if valid and "score" in self.definition.outputs else None,
                "entry_long": marker in (1, 3, 4) if valid else None,
                "exit_long": marker in (-1, 3) if valid else None,
                "entry_short": marker in (2, 4) if valid else None,
                "exit_short": marker == -2 if valid else None,
                "valid": valid, "invalid_reason": reason,
                "available_at": snapshot.decision_ts if history.empty else history.effective_available_at.max(),
                "input_lineage": canonical(history.bronze_id.tolist()), "input_hash": frame_hash(history),
                "availability_warnings": "[]"}


def marker_fixture(markers, *, prices=None, open_prices=None, volumes=None, score=False, asset_order=None):
    assets = tuple(asset_order or markers)
    n = len(next(iter(markers.values())))
    dates = pd.bdate_range("2024-01-08", periods=n, tz="UTC")
    closes, opens = dates + pd.Timedelta(hours=21), dates + pd.Timedelta(hours=14, minutes=30)
    frames, rows = {}, []
    for asset in assets:
        p = prices.get(asset, [10.] * n) if prices else [10.] * n
        opening = open_prices.get(asset, p) if open_prices else p
        frames[asset] = pd.DataFrame({"open_ts": opens, "open": opening,
                                     "high": np.maximum(p, opening) * 1.5,
                                     "low": np.minimum(p, opening) * .5, "close": p,
                                     "volume": volumes or [10000] * n}, index=closes)
        for when, value in zip(closes, markers[asset]):
            rows.append({"series_id": f"{asset}.intent", "observation_date": when,
                         "availability_ts": when, "value": value, "availability_basis": "publication_ts",
                         "pit_reliable": True, "bronze_id": f"{asset}:{when.isoformat()}",
                         "dq_status": "ok", "dq_flags": [], "ingested_at": when})
    inputs = PointInTimeInputs(pd.DataFrame(rows),
                               [InputRequirement(f"{asset}.intent", "4d") for asset in sorted(assets)],
                               universe=Universe(assets))
    return MarkerRule({a: f"{a}.intent" for a in assets}, score), inputs, MarketData(frames), closes


def broker_run(path, markers, sizing=None, execution=None, **kwargs):
    pytest.importorskip("backtrader")
    rule, inputs, markets, decisions = marker_fixture(markers, **kwargs)
    signals = generate_signals(rule, inputs, decisions)
    evaluation = EvaluationSpec(targets=tuple(sorted(markers)), continuous=False)
    sizing, execution = sizing or SizingSpec(), execution or ExecutionSpec()
    frozen = seal(path, rule, inputs, markets, signals, evaluation, sizing, execution)
    return run_portfolio(rule, inputs, signals, markets, sizing, execution, frozen)


def input_rows():
    return pd.DataFrame([
        {"series_id": "CPI", "observation_date": "2024-01-01", "value": 100.,
         "availability_ts": "2024-02-01T13:30:00Z", "availability_basis": "publication_ts",
         "pit_reliable": True, "bronze_id": 1, "dq_status": "ok", "dq_flags": [],
         "ingested_at": "2024-02-01T14:00:00Z"},
        {"series_id": "CPI", "observation_date": "2024-01-01", "value": 110.,
         "availability_ts": "2024-03-01T13:30:00Z", "availability_basis": "publication_ts",
         "pit_reliable": True, "bronze_id": 2, "dq_status": "ok", "dq_flags": [],
         "ingested_at": "2024-03-01T14:00:00Z"},
    ])


def test_timestamp_boundary_revisions_and_freshness():
    source = PointInTimeInputs(input_rows(), [InputRequirement("CPI", "70d")])
    assert source.snapshot("2024-02-01T13:29:59Z").history("CPI").empty
    assert source.snapshot("2024-02-01T13:30:00Z").history("CPI").value.tolist() == [100]
    assert source.snapshot("2024-03-01T13:29:59Z").history("CPI").value.tolist() == [100]
    assert source.snapshot("2024-03-01T13:30:00Z").history("CPI").value.tolist() == [110]
    assert source.snapshot("2024-04-01T00:00:00Z").invalid_reason("CPI") == "stale"
    with pytest.raises(ValueError, match="timezone-aware"):
        source.snapshot("2024-02-01")
    with pytest.raises(KeyError):
        source.snapshot("2024-02-01T13:30:00Z").history("future_labels")


def test_missing_restatement_is_not_replaced_by_old_valid_revision():
    rows = input_rows()
    rows.loc[1, ["value", "dq_status"]] = [np.nan, "missing"]
    snapshot = PointInTimeInputs(rows, [InputRequirement("CPI", "100d")]).snapshot("2024-03-02T00:00:00Z")
    assert snapshot.history("CPI").value.isna().all()
    assert snapshot.invalid_reason("CPI") == "latest_observation_missing_or_invalid"


def test_estimates_cannot_be_backdated_even_with_reconstruction_permission():
    rows = input_rows().iloc[:1].copy()
    rows.loc[0, "dq_flags"] = ["ESTIMATED"]
    rows.loc[0, "availability_ts"] = "2024-01-01T00:00:00Z"
    rows.loc[0, "ingested_at"] = "2024-04-01T15:00:00Z"
    rows.loc[0, "availability_basis"] = "reconstructed_market_close"
    rows["assumption"] = "Explicit fixture reconstruction"
    policy = InputPolicy(allow_estimates=True, allow_reconstructed=True, allow_ingestion_only=True)
    source = PointInTimeInputs(rows, [InputRequirement("CPI", "150d")], policy)
    assert source.snapshot("2024-04-01T14:59:59Z").history("CPI").empty
    snapshot = source.snapshot("2024-04-01T15:00:00Z")
    assert snapshot.history("CPI").value.tolist() == [100]
    assert not snapshot.history("CPI").pit_reliable.any()


def test_ingestion_only_and_date_granular_vintages_are_explicit():
    rows = input_rows().iloc[:1].copy()
    rows["availability_basis"], rows["pit_reliable"] = "ingestion_only", False
    strict = PointInTimeInputs(rows, [InputRequirement("CPI", "100d")])
    assert strict.snapshot("2024-02-02T00:00:00Z").history("CPI").empty
    allowed = PointInTimeInputs(rows, [InputRequirement("CPI", "100d")], InputPolicy(allow_ingestion_only=True))
    assert allowed.snapshot("2024-01-31T23:59:59Z").history("CPI").empty
    assert not allowed.snapshot("2024-02-02T00:00:00Z").history("CPI").pit_reliable.any()
    rows["availability_basis"], rows["pit_reliable"], rows["availability_ts"] = "vintage", True, "2024-02-01"
    source = PointInTimeInputs(rows, [InputRequirement("CPI", "100d")], InputPolicy(allow_reconstructed=True))
    assert source.snapshot("2024-02-02T04:59:59Z").history("CPI").empty
    assert source.snapshot("2024-02-02T05:00:00Z").history("CPI").reconstructed.all()


def test_macrodb_adapter_preserves_vintages_and_conservative_boundary(ingester, http, synced, settings):
    from conftest import route_fred
    from macrodb import MacroDB
    from macrodb.silver import SilverBuilder
    series = "US.UNEMPLOYMENT.RATE.SA"
    route_fred(http, {"UNRATE": [("2024-01-01", "3.7", "2024-02-02"),
                                ("2024-01-01", "3.8", "2024-03-08")]})
    ingester.run(series_ids=[series])
    SilverBuilder(synced).build()
    source = PointInTimeInputs.from_macrodb(MacroDB(settings, con=synced),
                [InputRequirement(series, "100d")], InputPolicy(allow_reconstructed=True))
    assert source.snapshot("2024-02-03T04:59:59Z").history(series).empty
    assert source.snapshot("2024-02-03T05:00:00Z").history(series).value.tolist() == [3.7]
    assert source.snapshot("2024-03-09T05:00:00Z").history(series).value.tolist() == [3.8]


def test_current_universe_is_not_historical_and_membership_revisions_are_bounded():
    snapshot = pd.DataFrame([{"asset_id": "A", "effective_from": "2024-03-01T00:00:00Z",
                              "available_at": "2024-03-02T00:00:00Z"}])
    universe = Universe(membership=snapshot, kind="current_snapshot", note="Current SP500 snapshot")
    assert universe.members("2024-03-01T00:00:00Z") == ()
    assert universe.members("2024-03-02T00:00:00Z") == ("A",)
    history = pd.DataFrame([
        {"asset_id": "A", "effective_from": "2024-01-01T00:00:00Z", "effective_to": None,
         "available_at": "2024-01-01T00:00:00Z"},
        {"asset_id": "A", "effective_from": "2024-01-01T00:00:00Z", "effective_to": "2024-02-01T00:00:00Z",
         "available_at": "2024-02-01T00:00:00Z"}])
    historical = Universe(membership=history, kind="historical")
    assert historical.members("2024-01-31T00:00:00Z") == ("A",)
    assert historical.members("2024-02-01T00:00:00Z") == ()


def test_precomputed_incremental_and_future_input_perturbation():
    inputs, markets, times = fixture()
    rule = momentum(inputs)
    precomputed = generate_signals(rule, inputs, times)
    incremental = pd.DataFrame([row for t in times for row in signals_at(rule, inputs, t).to_dict("records")])
    pd.testing.assert_frame_equal(precomputed, incremental)
    future = inputs._versions.copy()
    future.loc[future.observation_date > times[2], "value"] *= 100
    changed = PointInTimeInputs(future, inputs.requirements, inputs.policy, inputs.universe)
    truncated = PointInTimeInputs(inputs._versions[inputs._versions.observation_date <= times[2]],
                                  inputs.requirements, inputs.policy, inputs.universe)
    original = generate_signals(rule, inputs, times[:3])
    pd.testing.assert_frame_equal(original, generate_signals(rule, changed, times[:3]))
    pd.testing.assert_frame_equal(original, generate_signals(rule, truncated, times[:3]))


def test_signal_validation_and_supported_output_contracts(tmp_path):
    inputs, markets, times = fixture()
    rule = momentum(inputs)
    signals = generate_signals(rule, inputs, times)
    late = signals.copy()
    late.loc[0, "available_at"] = times[0] + pd.Timedelta(seconds=1)
    with pytest.raises(ValueError, match="unavailable"):
        validate_signals(late, rule.definition)
    invalid = signals.copy()
    invalid.loc[0, "entry_long"] = False
    with pytest.raises(ValueError, match="actionable"):
        validate_signals(invalid, rule.definition)
    score_only = MomentumRule(replace(rule.definition, outputs=("score",)))
    with pytest.raises(ValueError, match="Boolean"):
        FixedAllocationSizer(score_only.definition)
    scored = generate_signals(score_only, inputs, times)
    spec = EvaluationSpec(targets=markets.assets)
    frozen = seal(tmp_path / "score", score_only, inputs, markets, scored, spec)
    with pytest.raises(ValueError, match="Boolean"):
        evaluate_signals(scored, score_only.definition, markets, spec, frozen)
    boolean_rule, boolean_inputs, boolean_markets, times = marker_fixture({"A": [1] * 5})
    booleans = generate_signals(boolean_rule, boolean_inputs, times)
    spec = EvaluationSpec(targets=("A",), continuous=True)
    frozen = seal(tmp_path / "boolean", boolean_rule, boolean_inputs, boolean_markets, booleans, spec)
    with pytest.raises(ValueError, match="score"):
        evaluate_signals(booleans, boolean_rule.definition, boolean_markets, spec, frozen)


@pytest.mark.parametrize("start,expected", [("next_open", 0.0), ("next_close", -1 / 6)])
def test_signal_labels_exact_endpoints_and_censoring(tmp_path, start, expected):
    inputs, markets, times = fixture()
    rule = momentum(inputs)
    signals = generate_signals(rule, inputs, times)
    spec = EvaluationSpec(targets=markets.assets, horizons_sessions=(1, 2), label_start=start, benchmark="DEMO_B")
    frozen = seal(tmp_path / start, rule, inputs, markets, signals, spec)
    result = evaluate_signals(signals, rule.definition, markets, spec, frozen)
    labels = result["labels"]
    row = labels[(labels.asset_id == "DEMO_A") & (labels.decision_ts == times[1]) &
                 (labels.horizon_sessions == 1)].iloc[0]
    assert row.forward_return == pytest.approx(expected)
    assert row.benchmark_relative_return == pytest.approx(expected)
    assert row.label_start_ts == (markets.bars("DEMO_A").open_ts.iloc[2] if start == "next_open" else times[2])
    assert row.label_end_ts == (times[2] if start == "next_open" else times[3])
    assert labels.loc[labels.decision_ts == times[-1], "forward_return"].isna().all()
    assert result["signal_coverage"].invalid_signals.sum() > 0
    assert not result["signal_evaluation"].ci_low.notna().any()


def test_continuous_slope_is_descriptive_and_benchmark_requires_identical_clocks(tmp_path):
    inputs, markets, times = fixture()
    rule = momentum(inputs)
    signals = generate_signals(rule, inputs, times)
    spec = EvaluationSpec(targets=markets.assets, benchmark="DEMO_B")
    result = evaluate_signals(signals, rule.definition, markets, spec,
                             seal(tmp_path / "slope", rule, inputs, markets, signals, spec))
    # Valid uncensored A observations have scores [0.2, 0, -1/6] and outcomes [0, -1/6, 0].
    x, y = np.array([.2, 0., -1 / 6]), np.array([0., -1 / 6, 0.])
    expected = np.sum((x - x.mean()) * (y - y.mean())) / np.sum((x - x.mean()) ** 2)
    row = result["signal_evaluation"].query(
        "asset_id == 'DEMO_A' and sample == 'all' and outcome == 'forward_return' and analysis == 'continuous_score'").iloc[0]
    assert row.descriptive_estimate == pytest.approx(expected)
    assert row.observations == 3 and pd.isna(row.ci_low)
    benchmark = markets.bars("DEMO_B")
    benchmark["open_ts"] += pd.Timedelta(seconds=1)
    shifted = MarketData({"DEMO_A": markets.bars("DEMO_A"), "DEMO_B": benchmark}, markets.convention)
    output = evaluate_signals(signals, rule.definition, shifted, spec,
                              seal(tmp_path / "shifted", rule, inputs, shifted, signals, spec))
    assert output["labels"].query("asset_id == 'DEMO_A'").benchmark_relative_return.isna().all()


@pytest.mark.parametrize("n_cycles,expected_status", [(5, "insufficient"), (6, "whole_cycle")])
def test_dependence_and_independent_cycle_gate(tmp_path, n_cycles, expected_status):
    n = 2 + n_cycles * 8 + 2
    rule, inputs, markets, times = marker_fixture({"A": [1.] * n}, score=True)
    signals = generate_signals(rule, inputs, times)
    frame = markets.bars("A")
    cycles = tuple(CyclePeriod(f"C{i}", frame.open_ts.iloc[2 + i * 8].isoformat(),
                               frame.open_ts.iloc[2 + (i + 1) * 8].isoformat(), True, True)
                   for i in range(n_cycles))
    spec = EvaluationSpec(targets=("A",), cycles=cycles, continuous=False,
                          dependence="whole_cycle_bootstrap", bootstrap_reps=20)
    frozen = seal(tmp_path / str(n_cycles), rule, inputs, markets, signals, spec)
    result = evaluate_signals(signals, rule.definition, markets, spec, frozen)
    summary = result["signal_evaluation"]
    row = summary[(summary["sample"] == "all") & (summary.analysis == "unconditional")].iloc[0]
    assert row.independent_cycles == n_cycles
    assert expected_status in row.interval_status
    if n_cycles == 6:
        assert row.ci_low == 0 and row.ci_high == 0
    else:
        assert pd.isna(row.ci_low)
    with pytest.raises(ValueError, match="six-cycle"):
        replace(spec, min_independent_cycles=5)


def test_freeze_detects_spec_input_and_seal_changes(tmp_path):
    inputs, markets, times = fixture()
    rule = momentum(inputs)
    signals = generate_signals(rule, inputs, times)
    spec = EvaluationSpec(targets=markets.assets)
    frozen = seal(tmp_path / "frozen", rule, inputs, markets, signals, spec)
    with pytest.raises(FileExistsError):
        seal(tmp_path / "frozen", rule, inputs, markets, signals, spec)
    with pytest.raises(RuntimeError, match="configuration changed"):
        evaluate_signals(signals, rule.definition, markets, replace(spec, horizons_sessions=(2,)), frozen)
    with pytest.raises(RuntimeError, match="signal_definition"):
        evaluate_signals(signals, replace(rule.definition, score_direction="different declared direction"),
                         markets, spec, frozen)
    revised = markets.bars("DEMO_A")
    revised.loc[times[-1], ["close", "high"]] = [11., 12.]
    with pytest.raises(RuntimeError, match="input changed"):
        evaluate_signals(signals, rule.definition,
                         MarketData({"DEMO_A": revised, "DEMO_B": markets.bars("DEMO_B")}, markets.convention),
                         spec, frozen)
    payload = json.loads((frozen.path / "spec_frozen.json").read_text())
    payload["sha256"] = "tampered"
    (frozen.path / "spec_frozen.json").write_text(json.dumps(payload))
    with pytest.raises(RuntimeError, match="specification changed"):
        frozen.verify({}, {})


def batch(markers):
    rule, inputs, markets, times = marker_fixture({a: [m] for a, m in markers.items()})
    return rule, generate_signals(rule, inputs, times), times[0]


def state(when, assets=("A", "B"), units=None, equity=1000., price=10.):
    return PortfolioState(when, equity, equity - sum((units or {}).values()) * price,
                          units or dict.fromkeys(assets, 0), dict.fromkeys(assets, price))


def test_pro_rata_shared_cash_and_asset_order_invariance():
    policy = SizingSpec(allocation=.6, per_asset_limit=.9, gross_limit=1., net_max=1., cash_reserve=.2)
    plans = []
    for markers in ({"A": 1, "B": 1}, {"B": 1, "A": 1}):
        rule, signals, when = batch(markers)
        plan = FixedAllocationSizer(rule.definition, policy).plan(signals, state(when))
        assert plan.target_units.tolist() == [40, 40]
        assert plan.target_weight.sum() == pytest.approx(.8)
        assert (plan.target_units * plan.reference_price).sum() == pytest.approx(800)
        plans.append(plan)
    pd.testing.assert_frame_equal(plans[0], plans[1])


def test_persistent_entry_does_not_resize_or_accumulate_without_rebalance():
    rule, signals, when = batch({"A": 1, "B": 1})
    sizer = FixedAllocationSizer(rule.definition)
    first = sizer.plan(signals, state(when))
    later = sizer.plan(signals, state(when, units={"A": 40., "B": 40.}, equity=2000., price=20.))
    assert first.target_units.tolist() == later.target_units.tolist() == [40, 40]
    scheduled = FixedAllocationSizer(rule.definition, SizingSpec(rebalance="scheduled", rebalance_every=1))
    scheduled.plan(signals, state(when))
    changed = scheduled.plan(signals, state(when, units={"A": 40., "B": 40.}, equity=2000., price=10.))
    assert changed.target_units.tolist() == [80, 80]


def test_new_entry_and_drifted_persistent_shares_are_jointly_constrained():
    rule, signals, when = batch({"A": 1, "B": 0})
    sizing = SizingSpec(allocation=.4, per_asset_limit=.8, gross_limit=.8, net_max=.8, cash_reserve=.2)
    sizer = FixedAllocationSizer(rule.definition, sizing)
    first = sizer.plan(signals, state(when))
    assert first.target_units.tolist() == [40, 0]
    # A doubled while B was flat. An unchanged nominal A allocation cannot justify
    # spending another 40% of equity on B without rechecking A's persistent shares.
    _, entries, _ = batch({"A": 1, "B": 1})
    portfolio = PortfolioState(when, 1400., 600., {"A": 40., "B": 0.}, {"A": 20., "B": 10.})
    plan = sizer.plan(entries, portfolio)
    assert plan.requested_weight.abs().sum() <= .8 + 1e-12
    assert (plan.target_units * plan.reference_price).sum() <= 1120
    assert "portfolio_constraint_override" in plan.reason.iloc[0]


def test_custom_sizer_interface_is_frozen_and_checked_at_execution_boundary(tmp_path):
    pytest.importorskip("backtrader")
    inputs, markets, times = fixture()
    rule = momentum(inputs)
    evaluation = EvaluationSpec(targets=markets.assets)
    class ExplicitSizer:
        def __init__(self, units):
            self.units = units
        def configuration(self):
            return {"type": "explicit_fixture_sizer", "units": self.units}
        def plan(self, signals, state):
            return pd.DataFrame([{"decision_ts": state.decision_ts, "asset_id": asset,
                                  "target_units": self.units if asset == "DEMO_A" and
                                  signals.set_index("asset_id").loc[asset, "valid"] else 0}
                                 for asset in state.units])
    result = run_pipeline(tmp_path / "custom", rule, inputs, markets, times, evaluation,
                          position_sizer=ExplicitSizer(1))
    assert result["outputs"]["fills"]["size"].tolist() == [1]
    with pytest.raises(ValueError, match="per-asset"):
        run_pipeline(tmp_path / "unsafe", rule, inputs, markets, times, evaluation,
                     position_sizer=ExplicitSizer(1000000))
    assert (tmp_path / "unsafe" / "failure.json").exists()
    assert not (tmp_path / "unsafe" / "SUMMARY.md").exists()
    class MutatingSizer(ExplicitSizer):
        def plan(self, signals, state):
            plan = super().plan(signals, state)
            self.units += 1
            return plan
    with pytest.raises(RuntimeError, match="position_sizer"):
        run_pipeline(tmp_path / "mutating", rule, inputs, markets, times, evaluation,
                     position_sizer=MutatingSizer(1))
    assert not (tmp_path / "mutating" / "SUMMARY.md").exists()


@pytest.mark.parametrize("response,expected", [("retain", 40), ("reduce", 20), ("exit", 0)])
def test_missing_stale_input_policy_controls_target(response, expected):
    rule, signals, when = batch({"A": 1})
    sizer = FixedAllocationSizer(rule.definition, SizingSpec(invalid_response=response))
    sizer.plan(signals, state(when, assets=("A",)))
    for reason in ("missing_or_unavailable", "stale"):
        invalid = signals.copy()
        invalid["valid"], invalid["invalid_reason"] = False, reason
        for name in ("score", "entry_long", "exit_long", "entry_short", "exit_short"):
            invalid[name] = None
        # A fresh sizer independently checks each invalid reason.
        local = FixedAllocationSizer(rule.definition, SizingSpec(invalid_response=response))
        local.plan(signals, state(when, assets=("A",)))
        plan = local.plan(invalid, state(when, assets=("A",), units={"A": 40.}))
        assert plan.target_units.iloc[0] == expected


@pytest.mark.parametrize("conflict,expected", [("exit", 0), ("long", 1), ("short", -1)])
def test_conflict_precedence(conflict, expected):
    _, signals, _ = batch({"A": 4})
    assert resolve_direction(signals.iloc[0], 0, SizingSpec(conflict=conflict, allow_short=True)) == expected
    with pytest.raises(ValueError, match="Conflicting"):
        resolve_direction(signals.iloc[0], 0, SizingSpec(conflict="error"))
    _, same_side, _ = batch({"A": 3})
    assert resolve_direction(same_side.iloc[0], 1, SizingSpec()) == 0


def test_reversal_permissions_and_net_limits():
    _, signals, _ = batch({"A": 2})
    with pytest.raises(ValueError, match="permission"):
        resolve_direction(signals.iloc[0], 1, SizingSpec())
    assert resolve_direction(signals.iloc[0], 1, SizingSpec(allow_short=True, reversal="ignore")) == 1
    assert resolve_direction(signals.iloc[0], 1, SizingSpec(allow_short=True)) == -1
    with pytest.raises(ValueError, match="Reversal"):
        resolve_direction(signals.iloc[0], 1, SizingSpec(allow_short=True, reversal="error"))
    rule, signals, when = batch({"A": 1, "B": 2})
    sizing = SizingSpec(allow_short=True, allocation_by_asset={"A": .8, "B": .2},
                       per_asset_limit=.9, gross_limit=1., cash_reserve=0., net_min=-.2, net_max=.2)
    plan = FixedAllocationSizer(rule.definition, sizing).plan(signals, state(when))
    assert plan.target_weight.tolist() == pytest.approx([.4, -.2])
    assert plan.target_units.tolist() == [40, -20]


@pytest.mark.parametrize("signal_mode", ["precomputed", "incremental"])
@pytest.mark.parametrize("runonce", [False, True])
def test_hand_calculated_portfolio_all_modes_and_artifacts(tmp_path, signal_mode, runonce):
    pytest.importorskip("backtrader")
    result = example_run(tmp_path / f"{signal_mode}-{runonce}", signal_mode=signal_mode, runonce=runonce)
    outputs, metrics = result["outputs"], result["performance"]
    expected_cash = 1000 - 41 * 12.12 - 4.9692 + 41 * 9.9 - 4.059
    assert outputs["equity_curve"].cash.iloc[-1] == pytest.approx(899.9518)
    assert outputs["equity_curve"].equity.iloc[-1] == pytest.approx(expected_cash)
    assert metrics["total_return"] == pytest.approx(expected_cash / 1000 - 1)
    assert metrics["commission_cost"] == pytest.approx(9.0282)
    assert metrics["slippage_cost"] == pytest.approx(9.02)
    assert metrics["cagr"] is None and metrics["sharpe"] is None
    assert metrics["annualized_volatility"] is None
    assert metrics["closed_trades"] == 1 and metrics["fill_count"] == 2
    assert outputs["fills"]["size"].tolist() == [41, -41]
    assert (outputs["fills"].fill_ts > outputs["fills"].submitted_ts).all()
    assert outputs["fills"].fill_ts.dt.hour.tolist() == [14, 14]
    assert outputs["orders"].query("event == 'Created'").submitted_ts.dt.hour.tolist() == [21, 21]
    for when, group in outputs["positions"].groupby("timestamp"):
        curve = outputs["equity_curve"].set_index("timestamp").loc[when]
        assert curve.cash + (group.actual_units * group.close_price).sum() == pytest.approx(curve.equity)
    path = result["run"].path
    assert {"signals.csv", "labels.csv", "requested_targets.csv", "orders.csv", "fills.csv",
            "positions.csv", "equity_curve.csv", "performance.json", "SUMMARY.md",
            "spec_frozen.json", "run_metadata.json"} <= {p.name for p in path.iterdir()}
    assert json.loads((path / "run_metadata.json").read_text())["status"] == "complete"
    assert "not evidence of profitability" in (path / "SUMMARY.md").read_text()


@pytest.mark.parametrize("signal_mode", ["precomputed", "incremental"])
def test_future_execution_bars_cannot_change_earlier_signals_targets_or_submissions(tmp_path, signal_mode):
    pytest.importorskip("backtrader")
    inputs, markets, times = fixture()
    rule = momentum(inputs)
    signals = generate_signals(rule, inputs, times)
    sizing, execution = SizingSpec(), ExecutionSpec(initial_cash=1000, commission_fraction=0,
                                                   slippage_fraction=0, signal_mode=signal_mode)
    evaluation = EvaluationSpec(targets=markets.assets)
    original = run_portfolio(rule, inputs, signals, markets, sizing, execution,
                             seal(tmp_path / "original", rule, inputs, markets, signals, evaluation, sizing, execution))
    frames = {asset: markets.bars(asset) for asset in markets.assets}
    frames["DEMO_A"].loc[times[2], ["open", "high"]] = [13., 14.]
    changed_market = MarketData(frames)
    perturbed = run_portfolio(rule, inputs, signals, changed_market, sizing, execution,
                              seal(tmp_path / "changed", rule, inputs, changed_market, signals, evaluation, sizing, execution))
    truncated_input = PointInTimeInputs(inputs._versions[inputs._versions.observation_date <= times[1]],
                                       inputs.requirements, inputs.policy, inputs.universe)
    truncated_market = MarketData({a: f.loc[:times[1]] for a, f in frames.items()})
    truncated_signals = generate_signals(rule, truncated_input, times[:2])
    truncated = run_portfolio(rule, truncated_input, truncated_signals, truncated_market, sizing, execution,
                              seal(tmp_path / "truncated", rule, truncated_input, truncated_market,
                                   truncated_signals, evaluation, sizing, execution))
    revised_rows = inputs._versions.copy()
    revised_rows.loc[revised_rows.observation_date > times[1], "value"] *= 2
    revised_source = PointInTimeInputs(revised_rows, inputs.requirements, inputs.policy, inputs.universe)
    revised_signals = generate_signals(rule, revised_source, times)
    revised = run_portfolio(rule, revised_source, revised_signals, markets, sizing, execution,
                           seal(tmp_path / "source-revised", rule, revised_source, markets,
                                revised_signals, evaluation, sizing, execution))
    for other in (perturbed, truncated, revised):
        pd.testing.assert_frame_equal(
            original["requested_targets"].query("decision_ts <= @times[1]").reset_index(drop=True),
            other["requested_targets"].query("decision_ts <= @times[1]").reset_index(drop=True))
        first = original["orders"].query("event == 'Created' and submitted_ts <= @times[1]").reset_index(drop=True)
        second = other["orders"].query("event == 'Created' and submitted_ts <= @times[1]").reset_index(drop=True)
        pd.testing.assert_frame_equal(first, second)
    assert original["fills"].price.iloc[0] != perturbed["fills"].price.iloc[0]


def test_simultaneous_broker_trades_are_order_invariant_and_cash_feasible(tmp_path):
    sizing = SizingSpec(allocation=.6, per_asset_limit=.9, gross_limit=1., net_max=1.,
                       cash_reserve=.2, cost_buffer=.01)
    execution = ExecutionSpec(initial_cash=1000, commission_fraction=.01, slippage_fraction=0)
    a = broker_run(tmp_path / "ab", {"A": [1] * 4, "B": [1] * 4}, sizing, execution)
    b = broker_run(tmp_path / "ba", {"B": [1] * 4, "A": [1] * 4}, sizing, execution)
    pd.testing.assert_frame_equal(a["equity_curve"], b["equity_curve"])
    pd.testing.assert_frame_equal(a["fills"], b["fills"])
    # Each asset gets floor((800 / 1.01) / 2 / 10) = 39 shares.
    assert a["equity_curve"].cash.iloc[-1] == pytest.approx(212.2)  # 780 notional + 7.8 commission.
    assert a["equity_curve"].equity.iloc[-1] == pytest.approx(992.2)
    assert len(a["fills"]) == 2
    assert a["requested_targets"].target_weight.max() == pytest.approx(.4 / 1.01)


def test_partial_fills_do_not_duplicate_pending_order(tmp_path):
    execution = ExecutionSpec(initial_cash=1000, commission_fraction=0, slippage_fraction=0, volume_participation=1.)
    output = broker_run(tmp_path / "partial", {"A": [1] * 5},
                        SizingSpec(allocation=.5), execution, volumes=[10] * 5)
    assert output["orders"].event.eq("Created").sum() == 1
    assert output["orders"].event.eq("Partial").sum() == 4
    assert output["fills"]["size"].tolist() == [10] * 4
    assert output["equity_curve"].pending_orders.iloc[-1] == 1
    assert output["positions"].actual_units.iloc[-1] == 40
    assert output["equity_curve"].cash.iloc[-1] == 600


def test_target_change_cancels_partial_order_before_replacement(tmp_path):
    execution = ExecutionSpec(initial_cash=1000, commission_fraction=0, slippage_fraction=0, volume_participation=1.)
    output = broker_run(tmp_path / "cancel", {"A": [1, -1, -1, 0, 0]},
                        SizingSpec(allocation=.5), execution, volumes=[10] * 5)
    orders = output["orders"]
    assert orders.event.eq("CancelRequested").sum() == orders.event.eq("Canceled").sum() == 1
    assert orders.event.eq("Created").sum() == 2
    assert output["fills"]["size"].tolist() == [10, -10]
    assert output["positions"].actual_units.iloc[-1] == 0
    assert output["equity_curve"].cash.iloc[-1] == 1000
    created = orders[orders.event == "Created"].iloc[1]
    canceled = orders[orders.event == "Canceled"].iloc[0]
    assert created.submitted_ts >= canceled.notification_ts


def test_close_then_reverse_executes_two_distinct_stages(tmp_path):
    execution = ExecutionSpec(initial_cash=1000, commission_fraction=0, slippage_fraction=0)
    sizing = SizingSpec(allocation=.5, allow_short=True, net_min=-.9)
    output = broker_run(tmp_path / "reverse", {"A": [1, 2, 2, 2, 2]}, sizing, execution)
    assert output["fills"]["size"].tolist() == [50, -50, -50]
    assert output["positions"].actual_units.iloc[-1] == -50
    assert output["equity_curve"].cash.iloc[-1] == 1500
    assert output["equity_curve"].equity.iloc[-1] == 1000
    assert output["fills"].fill_ts.is_unique


def test_reductions_fill_before_competing_additions(tmp_path):
    output = broker_run(tmp_path / "rotation", {"A": [1, -1, -1, 0, 0], "B": [0, 1, 1, 0, 0]},
                        SizingSpec(allocation=.8, per_asset_limit=.8, gross_limit=.8, net_max=.8, cash_reserve=.2),
                        ExecutionSpec(initial_cash=1000, commission_fraction=0, slippage_fraction=0))
    assert output["fills"].asset_id.tolist() == ["A", "A", "B"]
    assert output["fills"]["size"].tolist() == [80, -80, 80]
    assert output["fills"].fill_ts.iloc[2] > output["fills"].fill_ts.iloc[1]
    assert output["equity_curve"].cash.min() == 200


def test_staged_addition_rechecks_observable_constraints_between_decisions(tmp_path):
    pytest.importorskip("backtrader")
    rule, inputs, markets, times = marker_fixture(
        {"A": [1, -1, -1, -1, -1], "B": [0, 1, 1, 1, 1]},
        prices={"B": [10, 10, 20, 20, 20]})
    sizing = SizingSpec(allocation=.8, per_asset_limit=.8, gross_limit=.8, net_max=.8, cash_reserve=.2)
    execution = ExecutionSpec(initial_cash=1000, commission_fraction=0, slippage_fraction=0)
    evaluation = EvaluationSpec(targets=markets.assets, continuous=False)
    signals = generate_signals(rule, inputs, times[[0, 1, 4]])
    output = run_portfolio(rule, inputs, signals, markets, sizing, execution,
                           seal(tmp_path / "staged", rule, inputs, markets, signals, evaluation, sizing, execution))
    assert output["fills"].asset_id.tolist() == ["A", "A"]
    assert output["execution_blocks"].asset_id.tolist() == ["B", "B"]
    created = output["orders"].query("event == 'Created' and asset_id == 'B'")
    assert created.requested_size.tolist() == [40]
    assert created.submitted_ts.iloc[0] == times[4]


def test_margin_failure_blocks_unintended_repeated_resubmission(tmp_path):
    output = broker_run(tmp_path / "margin", {"A": [1] * 4}, SizingSpec(allocation=.5),
                        ExecutionSpec(initial_cash=1000, commission_fraction=0, slippage_fraction=0),
                        open_prices={"A": [10, 100, 10, 10]})
    assert output["orders"].event.eq("Margin").sum() == 1
    assert output["orders"].event.eq("Created").sum() == 1
    assert output["fills"].empty
    assert output["positions"].actual_units.iloc[-1] == 0


@pytest.mark.parametrize("terminal", ["Rejected", "Margin", "Expired", "Canceled"])
def test_order_ledger_terminal_failures_and_cumulative_partial_accounting(terminal):
    ledger = OrderLedger()
    when = pd.Timestamp("2024-01-01T21:00:00Z")
    fill_time = pd.Timestamp("2024-01-02T14:30:00Z")
    ledger.submit(99, "A", 10, 10, 10, when, 10., 1000., False)
    with pytest.raises(ValueError, match="Duplicate"):
        ledger.submit(100, "A", 10, 10, 10, when, 10., 1000., False)
    ledger.notify(99, "Partial", 4, 10, .4, fill_time, fill_time, 10.)
    assert ledger.remaining("A") == 6
    assert ledger.request_cancel(99, fill_time)
    assert not ledger.request_cancel(99, fill_time)
    ledger.notify(99, terminal, 4, 10, .4, fill_time)
    assert not ledger.pending
    assert ledger.blocks("A", 10, "until_target_changes") == (terminal != "Canceled")
    assert not ledger.blocks("A", 20, "until_target_changes")
    ledger.submit(100, "A", 10, 14, 14, fill_time, 10., 1000., False)
    next_time = fill_time + pd.Timedelta(days=1)
    ledger.notify(100, "Partial", 4, 10, .4, next_time, next_time, 10.)
    ledger.notify(100, "Completed", 10, 10.6, 1.06, next_time + pd.Timedelta(days=1),
                  next_time + pd.Timedelta(days=1), 11.)
    assert ledger.fills[-1]["size"] == 6
    assert ledger.fills[-1]["price"] == pytest.approx(11)
    assert ledger.fills[-1]["commission"] == pytest.approx(.66)


def test_default_timing_rejects_same_close_fills_and_cheat_modes():
    ledger = OrderLedger()
    when = pd.Timestamp("2024-01-01T21:00:00Z")
    ledger.submit(1, "A", 10, 10, 10, when, 10., 1000., False)
    with pytest.raises(RuntimeError, match="decision close"):
        ledger.notify(1, "Completed", 10, 10, 0, when, when, 10)
    with pytest.raises(ValueError, match="non-cheating"):
        ExecutionSpec(cheat_on_close=True)
    with pytest.raises(ValueError, match="non-cheating"):
        ExecutionSpec(cheat_on_open=True)


def test_signal_only_example_and_price_conventions(tmp_path, monkeypatch):
    # The signal-only path cannot touch the optional trading engine or a provider network.
    def forbidden(*args, **kwargs):
        raise AssertionError("Portfolio engine must not run")
    monkeypatch.setattr("signal_backtest.pipeline.run_portfolio", forbidden)
    result = example_run(tmp_path / "signal-only", mode="signal")
    assert result["performance"] is None and "fills" not in result["outputs"]
    with pytest.raises(ValueError, match="Synthetic"):
        PriceConvention(instrument_kind="synthetic_treasury")
    with pytest.raises(ValueError, match="Adjusted"):
        PriceConvention(basis="uniformly_adjusted_ohlc")
    with pytest.raises(ValueError, match="Raw"):
        PriceConvention(corporate_actions="unknown")


def test_core_and_signal_only_path_do_not_import_optional_backtrader(tmp_path):
    code = """
import sys
class NoBacktrader:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'backtrader' or fullname.startswith('backtrader.'):
            raise ImportError('Backtrader intentionally unavailable')
sys.meta_path.insert(0, NoBacktrader())
import macrodb
from signal_backtest.example import example_run
result = example_run(sys.argv[1], mode='signal')
assert result['performance'] is None
assert 'backtrader' not in sys.modules
"""
    subprocess.run([sys.executable, "-c", code, str(tmp_path / "no-backtrader")], check=True)


def test_report_sampling_risk_free_and_split_accounting(tmp_path):
    pytest.importorskip("backtrader")
    result = example_run(tmp_path / "report")
    inputs, markets, times = fixture()
    spec = ReportingSpec(min_risk_periods=2, min_cagr_days=1, annual_risk_free=.05, reserved_from=times[3].isoformat())
    metrics, reports = portfolio_report(result["outputs"], markets, 1000, spec)
    equity = result["outputs"]["equity_curve"].equity.to_numpy()
    returns = equity[1:] / equity[:-1] - 1
    expected_sd = np.std(returns, ddof=1)
    assert metrics["annualized_volatility"] == pytest.approx(expected_sd * np.sqrt(252))
    assert metrics["sharpe"] == pytest.approx(
        (returns.mean() - ((1.05 ** (1 / 252)) - 1)) / expected_sd * np.sqrt(252))
    assert np.prod(1 + reports["period_results"].total_return) - 1 == pytest.approx(metrics["total_return"])
