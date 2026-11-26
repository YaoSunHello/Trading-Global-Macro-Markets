"""Offline synthetic fixtures only. No candidate prices, ingestion or empirical performance."""
from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research.market_regime.analysis import (
    alpha_std, analyze, cell_metrics, episode_drawdowns, sharpe, stationary_sharpe_interval,
)
from research.market_regime.performance_data import (
    attach_labels, bill_returns, load_central_inputs, native_returns, prepare_panel, usd_levels,
)
from research.market_regime.performance_plot import bubble_area, bubble_heatmap
from research.market_regime.performance_run import (
    DIAGNOSTIC, run_empirical, save_performance_run, synthetic_inputs, validate_approvals,
)
from research.market_regime.performance_spec import Instrument, PerformanceSpec, load_universe
from research.market_regime.run import PACKAGE, sha256, verify_run


def instrument(**kw):
    return Instrument(**{
        "instrument_id": "SYNTH", "name": "Generated fixture", "asset_class": "Fixture",
        "sub_asset_class": "Fixture", "return_kind": "fund_total_return", "price_series_id": "SYNTH.adj_close",
        "currency": "USD", "calendar": "XNYS", "inception": "2000-01-01", "listing_start": "2018-01-01",
        "circularity": "none", "mapping_rule": "xnys_clock", **kw})


def bars(levels, dates=None, times=None):
    if dates is None:
        dates = pd.bdate_range("2024-01-02", periods=len(levels))
    return pd.DataFrame({"observation_date": dates,
                         "close_ts": pd.to_datetime(times, utc=True) if times is not None
                         else pd.DatetimeIndex(dates).tz_localize("UTC") + pd.Timedelta(hours=21),
                         "level": levels})


@pytest.fixture
def january():
    import exchange_calendars as xcals
    schedule = xcals.get_calendar("XNYS", start="2023-12-01", end="2024-02-28").schedule
    labels = pd.DataFrame({"regime": "GOLDILOCKS", "stressed": False, "valid": True,
                           "reduced": False, "live_inputs": "[]"}, index=schedule.index)
    return schedule, labels


def test_us_pairing_future_label_shock_and_one_extra_execution_lag(january):
    schedule, labels = january
    s = schedule.loc["2024-01-02":"2024-01-09"]
    prices = bars([100, 110, 99, 101, 102, 103][:len(s)], s.index, s["close"])
    returns = native_returns(prices, instrument())
    paired = attach_labels(returns, labels, schedule)
    assert paired.label_date.iloc[0] == pd.Timestamp("2024-01-02")
    assert paired.end_date.iloc[0] == pd.Timestamp("2024-01-03")
    assert paired.raw_return.iloc[0] == pytest.approx(.10)
    changed = labels.copy()
    changed.loc["2024-01-03":, "regime"] = "STAGFLATION"
    after = attach_labels(returns, changed, schedule)
    assert after.regime.iloc[0] == paired.regime.iloc[0]
    delayed = attach_labels(returns, labels, schedule, replace(PerformanceSpec(), extra_execution_sessions=1))
    assert delayed.label_date.iloc[0] == schedule.index[schedule.index.get_loc("2024-01-02") - 1]


def test_london_tokyo_mapping_holiday_duplicates_and_no_interior_rejection():
    import exchange_calendars as xcals
    s = xcals.get_calendar("XNYS", start="2024-06-25", end="2024-07-10").schedule
    labels = pd.DataFrame({"regime": "GOLDILOCKS", "valid": True, "stressed": False}, index=s.index)
    intervals = pd.DataFrame({
        "start_ts": pd.to_datetime(["2024-07-04T15:30Z", "2024-07-05T15:30Z", "2024-07-08T06:00Z"]),
        "end_ts": pd.to_datetime(["2024-07-05T15:30Z", "2024-07-08T15:30Z", "2024-07-09T06:00Z"])})
    result = attach_labels(intervals, labels, s)
    assert result.label_date.tolist() == list(pd.to_datetime(["2024-07-03", "2024-07-03", "2024-07-05"]))
    assert result.label_valid.all()  # A later US close inside the held interval does not invalidate it.
    assert s.loc["2024-07-03", "close"] == pd.Timestamp("2024-07-03T17:00Z")


def test_dst_and_early_close_are_timestamp_based():
    import exchange_calendars as xcals
    s = xcals.get_calendar("XNYS", start="2024-03-07", end="2024-03-13").schedule
    assert s["close"].iloc[0].hour == 21 and s["close"].iloc[-1].hour == 20
    labels = pd.DataFrame({"regime": "OVERHEATING", "valid": True, "stressed": False}, index=s.index)
    f = pd.DataFrame({"start_ts": s["close"].iloc[:-1].to_numpy(),
                      "end_ts": s["close"].iloc[1:].to_numpy()})
    result = attach_labels(f, labels, s)
    assert result.label_date.tolist() == list(s.index[:-1])


def test_gbp_pence_inverse_fx_and_same_day_missing_quote_handling():
    i = instrument(currency="GBP", quote_scale=100, fx_series_id="SYNTH_FX",
                   fx_direction="usd_per_local", timezone="Europe/London")
    f = bars([10000., 10000., 11000.])
    q = pd.DataFrame({"quote_ts": f.close_ts, "value": [1.2, 1.32, 1.32]})
    levels = usd_levels(f, i, q)
    assert levels.usd_level.iloc[0] == 120.
    result = native_returns(f, i, q)
    np.testing.assert_allclose(result.raw_return, [.10, .10])
    inverse = native_returns(f, replace(i, fx_direction="local_per_usd"), q.assign(value=1 / q.value))
    np.testing.assert_allclose(result.raw_return, inverse.raw_return)
    missing = native_returns(f, i, q.drop(index=1))
    assert missing.raw_return.isna().all()
    assert missing.return_status.eq("fx_missing").all()
    yesterday = q.copy()
    yesterday.quote_ts -= pd.Timedelta(days=1)
    stale = native_returns(f, replace(i, fx_max_age_seconds=90000), yesterday.iloc[:1])
    assert stale.raw_return.isna().all()  # Even a loose tolerance cannot cross local dates.
    with pytest.raises(ValueError, match="100x"):
        native_returns(bars([100., 10000.]), instrument())


def test_fx_never_uses_future_fixing_even_with_tolerance():
    i = instrument(currency="EUR", fx_series_id="SYNTH_FX", fx_direction="usd_per_local", timezone="Europe/Berlin",
                   fx_max_age_seconds=3600)
    f = bars([100., 100.])
    q = pd.DataFrame({"quote_ts": f.close_ts + pd.Timedelta(minutes=1), "value": [1.1, 1.2]})
    assert native_returns(f, i, q).raw_return.isna().all()


def test_distributions_reinvest_once_accumulating_and_adjusted_do_not_double_count():
    f = bars([100., 98., 99.])
    f["distribution"] = [0., 2., 0.]
    distributing = instrument(return_kind="fund_distributions", price_series_id="SYNTH.close",
                              price_adjustment="split_only", distribution_series_id="SYNTH.dividend")
    result = native_returns(f, distributing)
    assert result.raw_return.iloc[0] == 0.
    pence = replace(distributing, currency="GBP", quote_scale=100, distribution_scale=1,
                    fx_series_id="SYNTH_FX", fx_direction="usd_per_local", timezone="Europe/London")
    converted = native_returns(f.assign(level=f.level * 100), pence,
                               pd.DataFrame({"quote_ts": f.close_ts, "value": 1.25}))
    np.testing.assert_allclose(converted.raw_return, result.raw_return)
    adjusted = native_returns(bars([100., 100., 100 * 99 / 98]).assign(distribution=[0., 2., 0.]), instrument())
    np.testing.assert_allclose(result.raw_return, adjusted.raw_return)
    with pytest.raises(ValueError, match="already adjusted"):
        replace(distributing, price_series_id="SYNTH.adj_close").validate()
    with pytest.raises(ValueError, match="ex-date"):
        native_returns(f.drop(columns="distribution"), distributing)


def test_missing_native_bar_rejects_both_adjacent_returns_and_no_splicing():
    result = native_returns(bars([100., np.nan, 102., 103.]), instrument())
    assert result.raw_return.iloc[:2].isna().all() and pd.notna(result.raw_return.iloc[2])
    assert result.return_status.iloc[:2].eq("native_bar_missing").all()
    semi_line = instrument(inception="2021-08-03", listing_start="2024-01-08")
    with pytest.raises(ValueError, match="no automatic history splicing"):
        native_returns(bars([100, 101], pd.to_datetime(["2024-01-05", "2024-01-08"])), semi_line)
    unfinished = native_returns(bars([100., 101., 102.]).assign(
        bar_status=["final", "native_close_not_final", "final"]), instrument())
    assert unfinished.raw_return.isna().all()
    assert unfinished.return_status.eq("native_close_not_final").all()


def test_index_backhistory_requires_disclosure_and_remains_flagged():
    i = instrument(return_kind="price_index", collateral="none", inception="2021-01-01",
                   live_history_start="2021-01-01")
    with pytest.raises(ValueError, match="backfill disclosure"):
        i.validate()
    p = bars([100., 101., 102.], pd.bdate_range("2020-01-02", periods=3))
    result = native_returns(p, replace(i, backfilled_history_note="Generated pre-launch backhistory fixture"))
    assert result.history_is_backfilled.all()


def test_bill_conversion_weekend_strict_clock_explicit_null_and_staleness(january):
    schedule, _ = january
    interval = pd.DataFrame({"start_ts": pd.to_datetime(["2024-01-05T21:00Z"]),
                             "end_ts": pd.to_datetime(["2024-01-08T21:00Z"]), "calendar_days": [3]})
    e = pd.DataFrame({"usable_ts": pd.to_datetime(["2024-01-04T23:00Z", "2024-01-05T21:00Z"]),
                      "discount_decimal": [.05, .90]})
    result = bill_returns(interval, e, schedule.index)
    assert result.risk_free.iloc[0] == pytest.approx((365 * .05 / (360 - 91 * .05)) * 3 / 365)
    missing = e.copy()
    missing.loc[0, "discount_decimal"] = np.nan
    assert bill_returns(interval, missing, schedule.index).risk_free.isna().all()
    old = e.iloc[:1].assign(usable_ts=pd.Timestamp("2023-12-01T10:00Z"))
    assert bill_returns(interval, old, schedule.index).rf_status.iloc[0] == "stale"
    negative = e.iloc[:1].assign(discount_decimal=-.01)
    assert bill_returns(interval, negative, schedule.index).risk_free.iloc[0] < 0


def test_bill_five_session_boundary_and_dst_calendar_days():
    import exchange_calendars as xcals
    s = xcals.get_calendar("XNYS", start="2024-03-01", end="2024-03-20").schedule
    interval = pd.DataFrame({"start_ts": s["close"].iloc[[5, 6]].to_numpy(),
                             "end_ts": s["close"].iloc[[6, 7]].to_numpy(),
                             "calendar_days": [3, 1]})
    e = pd.DataFrame({"usable_ts": [s.open.iloc[0]], "discount_decimal": [.05]})
    result = bill_returns(interval, e, s.index)
    assert result.rf_age_sessions.tolist() == [5, 6]
    assert result.rf_status.tolist() == ["live", "stale"]
    assert interval.end_ts.iloc[0] - interval.start_ts.iloc[0] == pd.Timedelta(hours=71)
    assert result.risk_free.iloc[0] == pytest.approx((365 * .05 / (360 - 91 * .05)) * 3 / 365)


def test_funded_excess_index_and_spot_cash_conventions(january):
    s, l = january
    s = s.loc["2024-01-02":"2024-01-05"]
    p = bars([100., 102., 101., 103.], s.index, s["close"])
    rf = pd.DataFrame({"usable_ts": s.open - pd.Timedelta(minutes=1), "discount_decimal": .05})
    benchmark = usd_levels(p, instrument())
    kwargs = dict(labels=l, schedule=s, rf_events=rf, age_calendar=l.index, benchmark_levels=benchmark)
    funded = prepare_panel(p, instrument(), **kwargs)
    er = prepare_panel(p, instrument(return_kind="index_excess_return", collateral="not_included"), **kwargs)
    spot = prepare_panel(p, instrument(return_kind="fx_spot", collateral="none"), **kwargs)
    np.testing.assert_allclose(funded.excess_return, funded.raw_return - funded.risk_free)
    np.testing.assert_allclose(er.excess_return, er.raw_return)
    assert spot.excess_return.isna().all()
    assert er.comparison_group.eq("futures_excess_return").all()


def cell_frame(n=300):
    x = np.arange(n)
    native = x + (x // 100) * 5
    dates = pd.bdate_range("2020-01-02", periods=int(native[-1]) + 1)[native]
    r = .001 + .01 * np.sin(x)
    return pd.DataFrame({
        "raw_return": r, "excess_return": r - .0001, "benchmark_excess": .005 * np.cos(x),
        "label_date": dates, "start_ts": dates.tz_localize("UTC"),
        "end_ts": dates.tz_localize("UTC") + pd.Timedelta(days=1), "native_ordinal": native,
        "regime_episode": x // 100, "label_valid": True, "reduced": False})


def test_sharpe_sortino_distribution_and_minimum_unique_session_flags():
    f = cell_frame()
    spec = replace(PerformanceSpec(), bootstrap_draws=40)
    m, _ = cell_metrics(f, episode_column="regime_episode", risk_adjusted=True, is_benchmark=False, spec=spec)
    excess = f.excess_return.to_numpy()
    assert m["sharpe"] == pytest.approx(excess.mean() / excess.std(ddof=1) * np.sqrt(252))
    assert m["sortino"] == pytest.approx(excess.mean() / np.sqrt(np.mean(np.minimum(excess, 0) ** 2)) * np.sqrt(252))
    assert m["n_episodes"] == 3 and m["sufficient"] and m["eligible_for_ranking"]
    duplicate = f.assign(label_date=pd.Timestamp("2020-01-02"))
    d, _ = cell_metrics(duplicate, episode_column="regime_episode", risk_adjusted=True,
                        is_benchmark=False, spec=spec)
    assert d["n_native_intervals"] == 300 and d["n_unique_label_sessions"] == 1
    assert not d["sufficient"]
    spot, _ = cell_metrics(f, episode_column="regime_episode", risk_adjusted=False, is_benchmark=False, spec=spec)
    assert np.isnan(spot["sharpe"]) and np.isnan(spot["alpha_std"]) and not spot["eligible_for_ranking"]
    assert np.isnan(sharpe(np.ones(20)))


def test_alpha_ols_known_intercept_and_sample_residual_std():
    x = np.linspace(-.02, .02, 100)
    noise = np.sin(np.arange(100)) * .003
    design = np.column_stack([np.ones(100), x])
    noise -= design @ np.linalg.lstsq(design, noise, rcond=None)[0]
    y = .001 + 1.4 * x + noise
    ratio, alpha, beta, n = alpha_std(y, x)
    assert n == 100 and alpha == pytest.approx(.001) and beta == pytest.approx(1.4)
    assert ratio == pytest.approx(.001 / noise.std(ddof=1) * np.sqrt(252))


def test_non_us_benchmark_does_not_fake_synchronous_alpha(january):
    s, l = january
    s = s.loc["2024-01-02":"2024-01-05"]
    benchmark = usd_levels(bars([100., 102., 101., 103.], s.index, s["close"]), instrument())
    p = bars([100., 101., 102., 103.], s.index, s["close"] - pd.Timedelta(hours=4))
    rf = pd.DataFrame({"usable_ts": s.open - pd.Timedelta(hours=1), "discount_decimal": .03})
    f = prepare_panel(p, instrument(), l, s, rf, l.index, benchmark)
    assert f.benchmark_excess.isna().all()


def test_episode_drawdown_initial_peak_separate_episodes_gaps_and_raw_not_excess():
    f = cell_frame(2).assign(raw_return=[-.1, -.1], excess_return=[-.5, -.5],
                             regime_episode=[1, 2], native_ordinal=[0, 1])
    spec = replace(PerformanceSpec(), drawdown_min_sessions=1)
    dd = episode_drawdowns(f, "regime_episode", spec)
    np.testing.assert_allclose(dd.drawdown, [-.1, -.1])
    assert dd.qualifies.all()
    gap = f.assign(regime_episode=1, native_ordinal=[0, 2])
    broken = episode_drawdowns(gap, "regime_episode", spec)
    assert not broken.coverage_complete.any() and not broken.qualifies.any()
    metrics, _ = cell_metrics(gap, episode_column="regime_episode", risk_adjusted=True,
                              is_benchmark=False, spec=replace(spec, bootstrap_draws=10))
    assert metrics["n_episodes"] == 1
    edge_gap = cell_frame(25).assign(regime_episode=1)
    edge_gap.loc[0, "raw_return"] = np.nan
    dd = episode_drawdowns(edge_gap, "regime_episode", spec)
    assert not dd.coverage_complete.any() and not dd.qualifies.any()


def test_stationary_bootstrap_fixed_seed_and_no_zero_variance_interval():
    values = np.sin(np.arange(90)) * .01 + .001
    spec = replace(PerformanceSpec(), bootstrap_draws=120)
    first = stationary_sharpe_interval(values, spec, key="same cell")
    assert first == stationary_sharpe_interval(values, spec, key="same cell")
    assert first[0] < first[1]
    assert first != stationary_sharpe_interval(values, spec, key="another cell")
    assert all(np.isnan(x) for x in stationary_sharpe_interval(np.ones(10), spec))


@pytest.fixture(scope="module")
def fixture():
    return synthetic_inputs(320)


def run_analysis(fixture, **kwargs):
    _, instruments, benchmark, prices, fx, labels, schedule, rf, age, bench, relabel, spec = fixture
    return analyze(instruments, prices, fx, labels, schedule, rf, age, benchmark, bench,
                   relabel=kwargs.pop("relabel", relabel), spec=replace(spec, bootstrap_draws=12), **kwargs)


def test_own_life_common_window_circularity_and_deterministic_serialization(fixture):
    result = run_analysis(fixture)
    metrics = result["metrics"]
    assert set(metrics.variant) == {"base", "ex_own"}
    assert set(metrics["sample"]) == {"own_life", "common_window"}
    common = result["windows"].iloc[0]
    assert common.common_start >= pd.Timestamp("2019-01-02")
    own = metrics[(metrics.instrument_id == "SYNTH_US") & metrics.variant.eq("base") &
                  metrics["sample"].eq("own_life") & metrics.overlay.eq("all")]
    alt = metrics[(metrics.instrument_id == "SYNTH_US") & metrics.variant.eq("ex_own") &
                  metrics["sample"].eq("own_life") & metrics.overlay.eq("all")]
    assert not own.n_days.reset_index(drop=True).equals(alt.n_days.reset_index(drop=True))
    again = run_analysis(fixture)
    assert metrics.to_csv(index=False) == again["metrics"].to_csv(index=False)
    with pytest.raises(ValueError, match="exclusion/relabel"):
        run_analysis(fixture, relabel=None)
    with pytest.raises(ValueError, match="still contains"):
        run_analysis(fixture, relabel=lambda excludes: fixture[5])


def test_approved_instrument_with_no_data_disables_common_window_not_removed(fixture):
    universe, instruments, benchmark, prices, fx, labels, schedule, rf, age, bench, relabel, spec = fixture
    missing = dict(prices)
    missing["SYNTH_GBP"] = missing["SYNTH_GBP"].assign(level=np.nan)
    result = analyze(instruments, missing, fx, labels, schedule, rf, age, benchmark, bench,
                     relabel=relabel, spec=replace(spec, bootstrap_draws=8))
    assert not result["windows"].common_window_available.iloc[0]
    assert "SYNTH_GBP" in result["windows"].unavailable_instruments.iloc[0]
    assert "SYNTH_GBP" in set(result["metrics"].instrument_id)


def test_benchmark_same_source_has_no_self_alpha_under_another_identity(fixture):
    _, instruments, benchmark, _, fx, labels, schedule, rf, age, bench, _, spec = fixture
    holding = replace(instruments[0], price_series_id=benchmark.price_series_id,
                      circularity="none", excluded_inputs=())
    result = analyze((holding,), {holding.instrument_id: bench}, fx, labels, schedule, rf, age,
                     benchmark, bench, spec=replace(spec, bootstrap_draws=8))
    assert result["metrics"].alpha_status.eq("benchmark_self").all()
    assert result["metrics"].alpha_std.isna().all()


def test_approval_gates_empty_candidate_universe_and_mapping(tmp_path, monkeypatch):
    monkeypatch.setattr("research.market_regime.performance_run.load_central_inputs",
                        lambda *a, **k: pytest.fail("No central read allowed before approvals"))
    p = tmp_path / "candidates.json"
    p.write_text(json.dumps({"approved_universe": False, "candidates": [{"search_ticker": "DO_NOT_LOAD"}]}))
    with pytest.raises(ValueError, match="Empty approved universe"):
        load_universe(p)
    with pytest.raises(ValueError, match="Empty approved universe"):
        run_empirical(p, tmp_path / "not_approved.json", tmp_path / "must_not_exist")
    assert not (tmp_path / "must_not_exist").exists()
    approvals = tmp_path / "approvals.json"
    approvals.write_text("{}")
    with pytest.raises(ValueError, match="M5"):
        validate_approvals(approvals, p, DIAGNOSTIC)
    with pytest.raises(ValueError, match="mapping"):
        instrument(mapping_rule="").validate()
    with pytest.raises(ValueError, match="circularity"):
        instrument(circularity="").validate()
    with pytest.raises(ValueError, match="owner approval"):
        instrument().validate(empirical=True, as_of="2026-11-25")
    with pytest.raises(ValueError, match="filesystem-safe"):
        instrument(instrument_id="../escape").validate()


def test_approval_record_is_bound_to_exact_universe_review_method_and_spec(tmp_path):
    spec = PerformanceSpec(methodology_version="A1")
    universe = tmp_path / "universe.json"
    universe.write_text('{"status":"TEST FIXTURE ONLY"}')
    review, method = tmp_path / "review.txt", tmp_path / "method.txt"
    review.write_text("# Fictional test review\n| **Verdict** | **Accepted with limitations** |\n")
    method.write_text("# A1 TEST FIXTURE approval evidence\nNot an approval for real instruments.\n")
    common = {"approved_by": "TEST FIXTURE", "approved_at": "2026-11-25"}
    record = {
        "m5": {**common, "verdict": "Accepted with limitations",
               "diagnostic_manifest_sha256": sha256(DIAGNOSTIC / "manifest.json"),
               "evidence_path": str(review), "evidence_sha256": sha256(review)},
        "universe": {**common, "approved": True, "universe_sha256": sha256(universe)},
        "methodology": {**common, "status": "approved", "version": "A1",
                        "performance_spec_sha256": sha256(PACKAGE / "performance_spec.py"),
                        "evidence_path": str(method), "evidence_sha256": sha256(method)},
    }
    p = tmp_path / "approvals.json"
    p.write_text(json.dumps(record))
    assert validate_approvals(p, universe, DIAGNOSTIC, spec=spec) == record
    universe.write_text('{"status":"TEST FIXTURE ONLY"} ')
    with pytest.raises(ValueError, match="exact universe"):
        validate_approvals(p, universe, DIAGNOSTIC, spec=spec)
    record["universe"]["universe_sha256"] = sha256(universe)
    method.write_text("# A1 DRAFT\n")
    record["methodology"]["evidence_sha256"] = sha256(method)
    p.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="draft"):
        validate_approvals(p, universe, DIAGNOSTIC, spec=spec)


def test_empirical_writer_cannot_bypass_approvals(tmp_path, fixture):
    u, inst, bench, prices, fx, labels, schedule, rf, age, bp, relabel, _ = fixture
    with pytest.raises(ValueError, match="original universe and approval evidence"):
        save_performance_run(tmp_path, u, inst, bench, prices, fx, labels, schedule,
                             rf, age, bp, relabel, synthetic=False, approvals={"approved": True})
    assert not list(tmp_path.iterdir())


def test_central_reader_reindexes_native_gaps_and_rejects_unfinished_fx(monkeypatch, january):
    s, _ = january
    s = s.loc["2024-01-02":"2024-01-08"]
    i = instrument(currency="EUR", listing_start="2024-01-02",
                   fx_series_id="SYNTH_FX", fx_direction="usd_per_local",
                   timezone="America/New_York", fx_timezone="UTC", fx_valuation_time="18:00",
                   fx_max_age_seconds=14400)
    benchmark = instrument(instrument_id="SYNTH_BENCH", price_series_id="SYNTH_BENCH.adj_close",
                           role="benchmark", listing_start="2024-01-02")
    def central_frame(series_id):
        return pd.DataFrame({"observation_date": s.index, "value": np.arange(len(s)) + 100.,
                             "provider_id": "test_fixture", "source_series_id": series_id, "field_id": "level",
                             "ingested_at": pd.Timestamp("2024-01-09T22:00Z"), "dq_status": "ok",
                             "availability_ts": pd.Timestamp("2024-01-09T22:00Z"),
                             "pit_reliable": False, "bronze_id": np.arange(len(s))})
    stored = {i.price_series_id: central_frame(i.price_series_id).drop(index=1),
              benchmark.price_series_id: central_frame(benchmark.price_series_id),
              i.fx_series_id: central_frame(i.fx_series_id).assign(value=1.1)}
    stored[i.fx_series_id].loc[2, "ingested_at"] = pd.Timestamp("2024-01-04T17:00Z")
    closed = []
    class FakeDB:
        def __init__(self, *, read_only):
            assert read_only

        def get(self, identity, **kwargs):
            assert kwargs["include_estimates"] is False
            return stored[identity].copy()

        def close(self):
            closed.append(True)
    monkeypatch.setattr("macrodb.MacroDB", FakeDB)
    prices, fx, provenance = load_central_inputs((i,), benchmark, end="2024-01-08")
    assert closed and len(prices[i.instrument_id]) == len(s)
    assert pd.isna(prices[i.instrument_id].level.iloc[1])
    assert fx[i.instrument_id].bar_status.iloc[2] == "native_close_not_final"
    result = native_returns(prices[i.instrument_id], i, fx[i.instrument_id])
    assert result.raw_return.iloc[:3].isna().all()
    assert pd.notna(result.raw_return.iloc[-1])
    assert "ingested_at" in provenance[i.instrument_id]


def test_heatmap_area_is_linear_and_insufficient_cells_stay_hollow(fixture):
    import matplotlib.pyplot as plt
    result = run_analysis(fixture)
    sizes = bubble_area([.05, .15, .30])
    np.testing.assert_allclose(sizes / sizes[0], [1, 3, 6])
    fig = bubble_heatmap(result["metrics"], fixture[1], sample="own_life", overlay="all",
                         variant="base", comparison_group="funded_total_return",
                         run_id="SYNTHETIC_TEST", synthetic=True)
    assert "SYNTHETIC" in fig.axes[0].get_title()
    assert any("n/a" == text.get_text() for text in fig.axes[0].texts)
    assert any("first hold 2019-01-02" == text.get_text() for text in fig.axes[0].texts)
    fig.canvas.draw()
    for text in fig.texts:
        assert text.get_window_extent(fig.canvas.get_renderer()).x1 <= fig.bbox.x1
    plt.close(fig)


def test_fixture_run_is_sealed_hashes_match_and_detector_is_unchanged(tmp_path, fixture):
    universe, instruments, benchmark, prices, fx, labels, schedule, rf, age, bench, relabel, spec = fixture
    run = save_performance_run(
        tmp_path, universe, instruments, benchmark, prices, fx, labels, schedule, rf, age, bench, relabel,
        spec=replace(spec, bootstrap_draws=8), synthetic=True, run_id="SYNTHETIC_TEST", render_plots=False)
    manifest = verify_run(run)
    assert manifest["synthetic"] and not manifest["approved_universe"]
    assert manifest["diagnostic_manifest_sha256"] == sha256(DIAGNOSTIC / "manifest.json")
    for name in ("spec.py", "data.py", "marketregime.py", "run.py"):
        assert sha256(PACKAGE / name) == sha256(DIAGNOSTIC / "code/research/market_regime" / name)
    assert "exclusions.json" in manifest["input_hashes"]
    assert (run / "inputs/labels_ex_own_00.parquet").exists()
    with pytest.raises(FileExistsError):
        save_performance_run(
            tmp_path, universe, instruments, benchmark, prices, fx, labels, schedule, rf, age, bench, relabel,
            synthetic=True, run_id="SYNTHETIC_TEST", render_plots=False)
    artifact = run / "metrics.csv"
    artifact.chmod(0o644)
    artifact.write_text("changed")
    with pytest.raises(ValueError, match="artifact changed"):
        verify_run(run)
    for path in run.rglob("*"):
        path.chmod(0o755 if path.is_dir() else 0o644)
    run.chmod(0o755)
