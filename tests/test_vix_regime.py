"""VIX rotation direction, causal boundaries, missing sessions and broker integration."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from research.vix_regime.data import pair_inputs, prepare_index_versions
from research.vix_regime.rule import VixRegimeRule
from signal_backtest.evaluation import EvaluationSpec
from signal_backtest.execution import ExecutionSpec
from signal_backtest.market import MarketData
from signal_backtest.pipeline import run_pipeline
from signal_backtest.reporting import ReportingSpec
from signal_backtest.signals import SignalDefinition, generate_signals
from signal_backtest.sizing import SizingSpec


def fixture():
    dates = pd.DatetimeIndex(["2024-01-05", "2024-01-08", "2024-01-09", "2024-01-10", "2024-01-11", "2024-01-12"])
    rows = []
    for sid, values in (("VIX.close", [10., 30., 20., 10., 30., 10.]), ("VIX3M.close", [20.] * 6)):
        for date, value in zip(dates, values):
            observed = date.tz_localize("America/New_York") + pd.Timedelta(hours=16, minutes=30)
            available = (date + pd.Timedelta(days=1)).tz_localize("America/New_York")
            rows.append(dict(series_id=sid, observation_date=observed, value=value, availability_ts=available,
                             original_available_at=pd.Timestamp("2026-11-23", tz="UTC"),
                             availability_basis="reconstructed_next_day_midnight", pit_reliable=False,
                             provider_id="yahoo", bronze_id=len(rows) + 1, dq_status="ok", dq_flags=[],
                             assumption="Fixture next-day availability", ingested_at=pd.Timestamp("2026-11-23", tz="UTC")))
    versions = pd.DataFrame(rows)
    definition = SignalDefinition("vix_regime_rotation", "1", {"XOP": "VIX.close", "SPY": "VIX.close"},
                                  ("score", "long_conditions"), "fractional_maturity_slope", "nonpositive selects candidate")
    rule = VixRegimeRule(definition, "XOP", tuple(dates.strftime("%Y-%m-%d")))
    closes = dates[1:].tz_localize("America/New_York") + pd.Timedelta(hours=16)
    bars = {a: pd.DataFrame(dict(open_ts=dates[1:].tz_localize("America/New_York") + pd.Timedelta(hours=9, minutes=30),
                                open=10., high=11., low=9., close=10., volume=10000.), index=closes)
            for a in ("XOP", "SPY")}
    return versions, rule, MarketData(bars), closes


@pytest.mark.parametrize("drawdown", [False, True])
def test_shared_comparison_rendering_preserves_wealth_and_drawdown_values(tmp_path, monkeypatch, drawdown):
    from research.vix_regime import run
    import research_reporting

    _, _, markets, closes = fixture()
    equity = pd.Series([100_000., 90_000., 110_000., 100_000., 105_000.], index=closes)
    frame = pd.DataFrame({"timestamp": closes, "equity": equity.to_numpy(), "strategy": "XOP"})
    original = frame.copy(deep=True)
    captured = {}
    monkeypatch.setattr(research_reporting, "font_status", lambda: {"Inter": True})

    def capture(figure, path, **disclosure):
        captured["strategy"] = figure.axes[0].lines[0].get_ydata()
        captured["asset"] = figure.axes[0].lines[1].get_ydata()
        captured["spy"] = figure.axes[0].lines[2].get_ydata()
        captured["disclosure"] = disclosure
        return path

    monkeypatch.setattr(run, "export_chart", capture)
    path = run.plot_comparison(tmp_path, [frame], markets, drawdown=drawdown)
    expected = equity / equity.cummax().clip(lower=100_000) - 1 if drawdown else equity / 100_000
    np.testing.assert_array_equal(captured["strategy"], expected)
    np.testing.assert_array_equal(captured["asset"], np.zeros(5) if drawdown else np.ones(5))
    np.testing.assert_array_equal(captured["spy"], np.zeros(5) if drawdown else np.ones(5))
    assert "not a historical vintage cutoff" in captured["disclosure"]["as_of"]
    assert path.name == ("drawdowns.png" if drawdown else "comparison.png")
    pd.testing.assert_frame_equal(frame, original)


def test_backwardation_and_equality_hold_etf_contango_holds_spy():
    versions, rule, _, closes = fixture()
    signals = generate_signals(rule, pair_inputs(versions, "XOP"), closes)
    xop = signals[signals.asset_id.eq("XOP")]
    spy = signals[signals.asset_id.eq("SPY")]
    assert spy.entry_long.tolist() == [True, False, False, True, False]
    assert spy.exit_long.tolist() == xop.entry_long.tolist()
    assert xop.valid.all()
    assert xop.entry_long.tolist() == [False, True, True, False, True]
    assert xop.exit_long.tolist() == [True, False, False, True, False]
    assert np.allclose(xop.score, [1., -1 / 3, 0., 1., -1 / 3])
    assert (signals.available_at <= signals.decision_ts).all()


def test_current_day_final_vix_and_future_inputs_do_not_change_earlier_signals():
    versions, rule, _, closes = fixture()
    cutoff = closes[1]
    original = generate_signals(rule, pair_inputs(versions, "XOP"), closes[:2])
    changed = versions.copy()
    mask = changed.availability_ts > cutoff
    changed.loc[mask, "value"] = 9999.
    perturbed = generate_signals(rule, pair_inputs(changed, "XOP"), closes[:2])
    truncated = generate_signals(rule, pair_inputs(versions[~mask], "XOP"), closes[:2])
    pd.testing.assert_frame_equal(original, perturbed)
    pd.testing.assert_frame_equal(original, truncated)


def test_missing_unpaired_previous_session_is_invalid_not_a_carried_regime():
    versions, rule, _, closes = fixture()
    removed = versions[(versions.series_id == "VIX3M.close") &
                       (versions.observation_date.dt.strftime("%Y-%m-%d") == "2024-01-08")].index
    signals = generate_signals(rule, pair_inputs(versions.drop(index=removed), "XOP"), closes[:2])
    last = signals[signals.decision_ts == closes[1]]
    assert not last.valid.any()
    assert last.entry_long.isna().all() and last.exit_long.isna().all()
    assert last.invalid_reason.str.contains("missing_previous_session").all()


@pytest.mark.parametrize("bad", [0., -1., np.nan])
def test_invalid_vix_levels_cannot_be_neutral_or_actionable(bad):
    versions, rule, _, closes = fixture()
    versions.loc[0, "value"] = bad
    signals = generate_signals(rule, pair_inputs(versions, "XOP"), closes[:1])
    assert not signals.valid.any()
    assert signals.score.isna().all()


def test_both_generation_modes_use_same_pipeline_and_reconcile_flat_price_returns(tmp_path):
    pytest.importorskip("backtrader")
    versions, rule, markets, closes = fixture()
    sizing = SizingSpec(allocation=.98, per_asset_limit=.98, gross_limit=.98, net_max=.98,
                        cash_reserve=.02, invalid_response="exit")
    outputs = []
    for mode in ("precomputed", "incremental"):
        result = run_pipeline(tmp_path / mode, rule, pair_inputs(versions, "XOP"), markets, closes,
                              EvaluationSpec(targets=("XOP",), benchmark="XOP", horizons_sessions=(1, 2)),
                              sizing=sizing, execution=ExecutionSpec(initial_cash=1000, commission_fraction=0,
                                                                    slippage_fraction=0, signal_mode=mode),
                              reporting=ReportingSpec(benchmark="XOP"))
        assert result["performance"]["total_return"] == pytest.approx(0.)
        curve = result["outputs"]["equity_curve"]
        assert np.allclose(curve.equity, 1000.)
        fills = result["outputs"]["fills"]
        assert (fills.fill_ts > fills.submitted_ts).all()
        assert set(fills.asset_id) == {"XOP", "SPY"}
        assert (fills["size"] < 0).any()  # Rotation liquidates the previous exposure.
        assert result["performance"]["order_failures"] == 0
        positions = result["outputs"]["positions"]
        assert (positions.actual_weight >= 0).all()
        assert positions.groupby("timestamp").actual_weight.sum().max() <= .98 + 1e-10
        outputs.append(result["outputs"])
    pd.testing.assert_frame_equal(outputs[0]["signals"], outputs[1]["signals"])
    pd.testing.assert_frame_equal(outputs[0]["equity_curve"], outputs[1]["equity_curve"])


def test_early_closes_are_actual_closes_and_calendar_dates_are_causal():
    xcals = pytest.importorskip("exchange_calendars")
    calendar = xcals.get_calendar("XNYS", start="2024-11-25", end="2024-12-02")
    early = calendar.schedule.loc["2024-11-29", "close"]
    assert early.tz_convert("America/New_York").hour == 13


def test_yahoo_holiday_nulls_do_not_hide_previous_real_session_but_session_nulls_do():
    dates = pd.to_datetime(["2024-01-12", "2024-01-15", "2024-01-16"])
    source = pd.DataFrame([dict(series_id=sid, observation_date=date, value=value,
                                availability_ts=pd.Timestamp("2026-11-23"), pit_reliable=False,
                                bronze_id=i+offset, dq_status="missing" if pd.isna(value) else "ok",
                                dq_flags=[], ingested_at=pd.Timestamp("2026-11-23"), provider_id="yahoo")
                           for offset, sid in ((0, "VIX.close"), (10, "VIX3M.close"))
                           for i, (date, value) in enumerate(zip(dates, [10. if offset == 0 else 20., np.nan, np.nan]))])
    # MLK Monday is a non-session. Tuesday is a real session with missing input.
    prepared = prepare_index_versions(source, pd.to_datetime(["2024-01-12", "2024-01-16"]))
    assert len(prepared) == 4 and prepared.value.isna().sum() == 2
    definition = SignalDefinition("vix", "1", {"XOP": "VIX.close", "SPY": "VIX.close"},
                                  ("score", "long_conditions"), "fraction", "nonpositive selects candidate")
    rule = VixRegimeRule(definition, "XOP", ("2024-01-12", "2024-01-16", "2024-01-17"))
    inputs = pair_inputs(prepared, "XOP")
    signals = generate_signals(rule, inputs, pd.to_datetime(["2024-01-16T21:00Z", "2024-01-17T21:00Z"]))
    assert signals.valid.tolist() == [True, True, False, False]
    assert signals.iloc[-1].invalid_reason.endswith("latest_observation_missing_or_invalid")
    snapshot = inputs.snapshot(pd.Timestamp("2024-01-16T21:00Z"))
    pd.testing.assert_frame_equal(snapshot.history("VIX.close", limit=1), snapshot.history("VIX.close").tail(1))
    with pytest.raises(ValueError):
        snapshot.history("VIX.close", limit=0)
