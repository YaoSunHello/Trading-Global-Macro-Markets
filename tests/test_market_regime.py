"""Causality and approved v1.2 boundary semantics, without network or database writes."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from macrodb.refdata import _holiday_map
from research.market_regime.data import align_events, confirm_bars, prepare_versions, rule_times
from research.market_regime.marketregime import (
    _standardize, classify, context_panel, detect, feature_values, native_events,
)
from research.market_regime.spec import DetectorSpec, InputSpec


@pytest.fixture
def schedule():
    import exchange_calendars as xcals
    return xcals.get_calendar("XNYS", start="2023-12-01", end="2024-08-01").schedule


def source(sid, dates, values, *, pit=False):
    return pd.DataFrame({
        "series_id": sid, "provider_id": "yahoo" if sid.endswith(".close") else "fred",
        "observation_date": dates, "value": values,
        "availability_ts": pd.Timestamp("2026-11-25"), "availability_basis": "vintage" if pit else "ingestion_only",
        "pit_reliable": pit, "realtime_start": pd.NaT, "published_at": pd.NaT,
        "ingested_at": pd.Timestamp("2026-11-25"), "bronze_id": np.arange(len(dates)) + 1,
        "dq_status": "ok", "dq_flags": [[] for _ in dates],
    })


def calendars():
    return pd.DataFrame({"calendar_id": pd.Series(dtype=str), "cal_date": pd.Series(dtype="datetime64[ns]"),
                         "is_business_day": pd.Series(dtype=bool)})


@pytest.fixture
def small_spec():
    return replace(DetectorSpec(), long_window=4, ratio_window=3, z_min=5, z_window=20,
                   stress_window=5, vol_window=3, growth_mean_window=3)


@pytest.fixture
def panel(schedule, small_spec):
    dates = schedule.index[:90]
    frames = []
    for j, requirement in enumerate(small_spec.inputs):
        x = np.arange(len(dates), dtype=float)
        values = 100 + x ** 1.15 + 8 * np.sin(x / (3 + j / 5) + j)
        f = source(requirement.series_id, dates, values)
        f["bronze_id"] += j * 1000
        frames.append(prepare_versions(f, requirement, schedule, calendars())[0])
    return pd.concat(frames, ignore_index=True)


def label_columns(frame):
    return frame[["regime", "regime_raw", "stressed", "growth_state", "inflation_state", "valid"]]


def test_reconstructed_times_preserve_originals_and_pit_is_not_backdated(schedule):
    f = source("SPX.close", pd.to_datetime(["2024-01-05"]), [10.])
    prepared, _ = prepare_versions(f, InputSpec("SPX.close", "yahoo", "yahoo_midnight"), schedule, calendars())
    row = prepared.iloc[0]
    assert row.usable_ts == pd.Timestamp("2024-01-06T05:00Z")
    assert row.original_availability_ts == pd.Timestamp("2026-11-25", tz="UTC")
    assert row.ingested_at == row.original_availability_ts
    assert row.reconstructed and not row.pit_reliable
    f["pit_reliable"] = True
    f["availability_basis"] = "publication_ts"
    f["published_at"] = pd.Timestamp("2024-01-08T15:00Z")
    f["availability_ts"] = f.published_at
    prepared, _ = prepare_versions(f, InputSpec("SPX.close", "yahoo", "yahoo_midnight"), schedule, calendars())
    assert prepared.usable_ts.iloc[0] == pd.Timestamp("2024-01-08T15:00Z")
    assert not prepared.reconstructed.iloc[0]


def test_fred_next_session_18_and_brent_seven_day_floor(schedule):
    dates = pd.to_datetime(["2024-01-05"])
    assert rule_times(dates, "fred_next_session_18", schedule)[0] == pd.Timestamp("2024-01-08T23:00Z")
    assert rule_times(dates, "brent_seven_days", schedule)[0] == pd.Timestamp("2024-01-12T05:00Z")
    f = source("OIL.BRENT.SPOT", dates, [80.], pit=True)
    f["realtime_start"] = pd.Timestamp("2024-01-06")
    f["availability_ts"] = pd.Timestamp("2024-01-06")
    p, _ = prepare_versions(f, InputSpec("OIL.BRENT.SPOT", "fred", "brent_seven_days"), schedule, calendars())
    assert p.usable_ts.iloc[0] == pd.Timestamp("2024-01-12T05:00Z")


def test_unapproved_reconstruction_and_unfinished_bars_are_rejected(schedule):
    dates = pd.to_datetime(["2024-01-05"])
    f = source("US.CPI.CORE.SA", dates, [100.])
    p, rejected = prepare_versions(f, InputSpec("US.CPI.CORE.SA", "fred", "vintage_only"), schedule, calendars())
    assert p.empty and rejected.exclusion_reason.eq("no_approved_reconstruction").all()
    f = source("SPX.close", dates, [100.])
    f["ingested_at"] = pd.Timestamp("2024-01-05T15:00Z")
    p, rejected = prepare_versions(f, InputSpec("SPX.close", "yahoo", "yahoo_midnight"), schedule, calendars())
    assert p.empty and rejected.exclusion_reason.eq("bar_not_final").all()


def test_archived_refresh_confirms_unchanged_bar_without_rewriting_original_time(schedule):
    f = source("SPX.close", pd.to_datetime(["2024-01-05"]), [100.])
    f["ingested_at"] = pd.Timestamp("2024-01-05T15:00Z")
    proof = pd.DataFrame({"observation_date": pd.to_datetime(["2024-01-05"] * 2), "value": [100., 100.]})
    f["bar_verified_at"] = confirm_bars(f, proof, pd.Timestamp("2024-01-06"))
    p, _ = prepare_versions(f, InputSpec("SPX.close", "yahoo", "yahoo_midnight"), schedule, calendars())
    assert len(p) == 1
    assert p.ingested_at.iloc[0] == pd.Timestamp("2024-01-05T15:00Z")
    assert p.bar_verified_at.iloc[0] == pd.Timestamp("2024-01-06", tz="UTC")


@pytest.mark.parametrize("limit", [5, 12])
def test_staleness_boundary_and_strict_before_open(schedule, limit):
    sessions = schedule.iloc[20:40]
    e = pd.DataFrame({"usable_ts": [sessions.open.iloc[0]], "observation_date": [sessions.index[0]],
                      "bronze_id": [1], "max_stale": [limit], "value": [1.]})
    a = align_events(e, sessions)
    assert a.value.isna().iloc[0]
    assert a.value.iloc[limit] == 1.
    assert a.input_status.iloc[limit + 1] == "stale"


def test_explicit_missing_is_not_resurrected_and_holiday_null_is_classified(schedule):
    sessions = schedule.iloc[20:30]
    e = pd.DataFrame({"usable_ts": sessions.open.iloc[:2] - pd.Timedelta(seconds=1),
                      "observation_date": sessions.index[:2], "bronze_id": [1, 2],
                      "max_stale": 5, "value": [1., np.nan]})
    a = align_events(e, sessions)
    assert a.value.iloc[0] == 1 and a.value.iloc[1:3].isna().all()
    assert a.input_status.iloc[1] == "explicit_missing"
    f = source("US.TREASURY.CMT.10Y", pd.to_datetime(["2024-01-15"]), [np.nan])
    cal = pd.DataFrame({"calendar_id": ["US_BANK"], "cal_date": pd.to_datetime(["2024-01-15"]),
                        "is_business_day": [False]})
    p, r = prepare_versions(f, InputSpec("US.TREASURY.CMT.10Y", "fred", "fred_next_session_18"), schedule, cal)
    assert p.empty and r.exclusion_reason.iloc[0] == "source_holiday_nonpublication"


def test_england_calendar_contains_brent_easter_and_summer_holidays():
    dates = _holiday_map("UK_BANK", [2026])
    assert pd.Timestamp("2026-04-06").date() in dates
    assert pd.Timestamp("2026-08-31").date() in dates


def test_future_perturbation_and_same_day_shock_do_not_change_labels(panel, schedule, small_spec):
    cutoff = schedule.index[60]
    original = detect(panel, schedule.iloc[:80], small_spec)["labels"]
    changed = panel.copy()
    changed.loc[changed.observation_date >= cutoff, "value"] *= 20
    after = detect(changed, schedule.iloc[:80], small_spec)["labels"]
    pd.testing.assert_frame_equal(label_columns(original.loc[:cutoff]), label_columns(after.loc[:cutoff]))
    truncated = panel[panel.usable_ts < schedule.open.loc[cutoff]]
    earlier = detect(truncated, schedule.loc[:cutoff], small_spec)["labels"]
    pd.testing.assert_frame_equal(label_columns(original.loc[:cutoff]), label_columns(earlier))
    assert original.valid.any()
    assert (original.loc[original.valid, "input_usable_cutoff"] <
            original.loc[original.valid, "decision_ts"]).all()


def test_warmup_and_zero_vs_quiet_variance(small_spec):
    values = pd.Series(100. + np.arange(20) ** 1.3)
    raw, z = feature_values(values, "g_spx", small_spec)
    assert raw.iloc[:3].isna().all()
    assert z.iloc[:7].isna().all() and pd.notna(z.iloc[7])
    assert _standardize(pd.Series([1.] * 10), 5, 5, 1e-12).isna().all()
    quiet = _standardize(pd.Series(1. + 1e-8 * np.arange(10)), 5, 5, 1e-12)
    assert quiet.iloc[4:].notna().all()


def scores(g, i=None, s=None, mean=None):
    n = len(g)
    return pd.DataFrame({"G": g, "I": [-1.] * n if i is None else i,
                         "S": [1.] * n if s is None else s,
                         "G_mean63": [0.] * n if mean is None else mean},
                        index=pd.bdate_range("2024-01-02", periods=n))


def test_deadband_equalities_and_recession_equality():
    r = classify(scores([1., -.25, -.251, .25, .251]))
    assert r.growth_state.tolist() == ["strong", "strong", "weak", "weak", "strong"]
    r = classify(scores([-1.], mean=[-1.]))
    assert r.regime.iloc[0] == "LATE_RECESSION"
    r = classify(scores([0.], i=[0.]))
    assert r.regime.iloc[0] == "OVERHEATING"


def test_five_session_dwell_and_stress_off_equality():
    r = classify(scores([1.] + [-1.] * 4 + [1.] + [-1.] * 5))
    assert r.regime.iloc[:10].eq("GOLDILOCKS").all()
    assert r.regime.iloc[10] == "EARLY_RECESSION"
    r = classify(scores([1.] * 7, s=[2., 2.1, 2., 2., 2., 2., 2.]))
    assert r.stressed.tolist() == [False, True, True, True, True, True, False]


def test_undefined_resets_all_states_and_no_labels_across_missing_axis():
    r = classify(scores([1., np.nan, -.1], i=[1., 1., -.1], s=[3., 1., 1.]))
    assert r.regime.iloc[1] == "UNDEFINED"
    assert r.growth_state.iloc[2] == "weak" and r.inflation_state.iloc[2] == "low"
    assert r.regime.iloc[2] == "EARLY_RECESSION" and not r.stressed.iloc[2]


def test_source_windows_are_not_carried_sessions(panel, small_spec):
    rows = panel[panel.series_id.eq("SPX.close")].copy()
    daily = native_events(rows, "g_spx", ("SPX.close",), small_spec)
    rows["usable_ts"] = rows.usable_ts.dt.ceil("7D")
    batched = native_events(rows, "g_spx", ("SPX.close",), small_spec)
    np.testing.assert_allclose(daily.raw, batched.raw, equal_nan=True)
    np.testing.assert_allclose(daily.value, batched.value, equal_nan=True)


def test_pit_revision_changes_only_after_release(schedule, small_spec):
    dates = schedule.index[:30]
    f = source("OIL.BRENT.SPOT", dates, 80 + np.arange(30) ** 1.2, pit=True)
    f["realtime_start"] = f.observation_date + pd.Timedelta(days=8)
    f["availability_ts"] = f.realtime_start
    req = InputSpec("OIL.BRENT.SPOT", "fred", "brent_seven_days", 12)
    initial, _ = prepare_versions(f, req, schedule, calendars())
    revision = f.iloc[[10]].copy()
    revision["value"] = 200.
    revision["bronze_id"] = 9999
    revision["realtime_start"] = pd.Timestamp("2024-04-01")
    revision["availability_ts"] = revision.realtime_start
    revised, _ = prepare_versions(revision, req, schedule, calendars())
    first = native_events(initial, "i_oil", ("OIL.BRENT.SPOT",), small_spec)
    second = native_events(pd.concat([initial, revised]), "i_oil", ("OIL.BRENT.SPOT",), small_spec)
    pd.testing.assert_frame_equal(first, second[second.usable_ts < revised.usable_ts.iloc[0]].reset_index(drop=True))
    assert second.usable_ts.iloc[-1] >= revised.usable_ts.iloc[0]


def test_exclude_minima_determinism_and_no_outlier_or_adjusted_close_filter(panel, schedule, small_spec):
    sessions = schedule.iloc[:80]
    original = detect(panel, sessions, small_spec)["labels"]
    excluded = detect(panel, sessions, small_spec, exclude=["SPX.close"])["labels"]
    assert not excluded.live_inputs.str.contains("SPX.close", regex=False).any()
    reduced = detect(panel, sessions, small_spec, exclude=["i_oil"])["labels"]
    assert reduced.reduced.all()
    changed = panel.copy()
    changed["adj_close"] = 999999.
    changed["dq_flags"] = [["OUTLIER"] for _ in range(len(changed))]
    after = detect(changed, sessions, small_spec)["labels"]
    pd.testing.assert_frame_equal(original, after)
    assert original.to_csv(float_format="%.12g") == detect(panel, sessions, small_spec)["labels"].to_csv(float_format="%.12g")
    unrelated = original.assign(yield_2y=1., yield_10y=2., slope_2s10s=1., usd=3., nfci=4.,
                                hy_oas=5., cpi=6., nber=0, etf_return=1.)
    pd.testing.assert_frame_equal(label_columns(classify(unrelated, small_spec)),
                                  label_columns(classify(original, small_spec)))
    with pytest.raises(ValueError, match="Unknown excluded"):
        detect(panel, sessions, small_spec, exclude=["not_a_rule"])


def test_cpi_estimates_not_reconstructed_and_genuine_vintages_respected(schedule, small_spec):
    f = source("US.CPI.CORE.SA", pd.to_datetime(["2023-01-01", "2024-01-01"]), [100., 104.], pit=True)
    f["realtime_start"] = pd.to_datetime(["2023-02-15", "2024-02-15"])
    f["availability_ts"] = f.realtime_start
    p, _ = prepare_versions(f, InputSpec("US.CPI.CORE.SA", "fred", "vintage_only", 75), schedule, calendars())
    e = native_events(p, "cpi_core", ("US.CPI.CORE.SA",), small_spec, context=True)
    a = align_events(e, schedule)
    assert a.loc["2024-02-15", "value"] != 4.
    assert a.loc["2024-02-16", "value"] == pytest.approx(4.)
    assert not p.reconstructed.any()


def test_stored_estimates_are_explicitly_excluded_even_with_reconstruction_rule(schedule):
    f = source("SPX.close", pd.to_datetime(["2024-01-05"]), [100.])
    f["dq_flags"] = [["ESTIMATED"]]
    p, rejected = prepare_versions(f, InputSpec("SPX.close", "yahoo", "yahoo_midnight"), schedule, calendars())
    assert p.empty and rejected.exclusion_reason.iloc[0] == "stored_estimate_excluded"


def test_each_axis_minimum_and_ending_series_are_enforced(panel, schedule, small_spec):
    for removed, axis in [
        (["SPX.close", "IXIC.close", "HG.close"], "G"),
        (["OIL.BRENT.SPOT"], "I"),
        (["VIX.close", "US.CREDIT.BAA10Y.SPREAD"], "S"),
    ]:
        result = detect(panel[~panel.series_id.isin(removed)], schedule.iloc[:80], small_spec)["labels"]
        assert result[axis].isna().all()
        assert result.regime.eq("UNDEFINED").all()
    ended = panel[~(panel.series_id.eq("US.BREAKEVEN.5Y") &
                    (panel.observation_date > schedule.index[45]))]
    result = detect(ended, schedule.iloc[:80], small_spec)["labels"]
    assert result.valid.iloc[:55].any()
    assert result.regime.iloc[65:].eq("UNDEFINED").all()


def test_yield_level_translation_is_invariant_but_daily_changes_affect_stress(panel, schedule, small_spec):
    sessions = schedule.iloc[:80]
    original = detect(panel, sessions, small_spec)["labels"]
    changed = panel.copy()
    mask = changed.series_id.eq("US.TREASURY.CMT.10Y")
    changed.loc[mask, "value"] += 10
    after = detect(changed, sessions, small_spec)["labels"]
    pd.testing.assert_frame_equal(label_columns(original), label_columns(after))
    np.testing.assert_allclose(original.s_rates, after.s_rates, atol=1e-10, equal_nan=True)
    shock = mask & changed.observation_date.eq(schedule.index[40])
    changed.loc[shock, "value"] += 1000
    after = detect(changed, sessions, small_spec)["labels"]
    assert not np.allclose(original.S, after.S, equal_nan=True)


def test_equal_numeric_growth_updates_count_by_contributor_identity(panel, schedule, small_spec, monkeypatch):
    import research.market_regime.marketregime as module
    original = module.native_events

    def constant_features(*args, **kwargs):
        events = original(*args, **kwargs)
        events["value"] = .1
        return events

    monkeypatch.setattr(module, "native_events", constant_features)
    result = detect(panel, schedule.iloc[:60], small_spec)["labels"]
    live = result[result.G.notna()]
    assert live.G_mean63.iloc[:small_spec.growth_mean_window - 1].isna().all()
    assert live.G_mean63.iloc[small_spec.growth_mean_window - 1] == pytest.approx(.1)


def test_first_genuine_batch_initializes_known_native_history_not_pre_release(schedule, small_spec):
    dates = schedule.index[:30]
    f = source("OIL.BRENT.SPOT", dates, 80 + np.arange(30) ** 1.2, pit=True)
    f["realtime_start"] = pd.Timestamp("2024-03-01")
    f["availability_ts"] = f.realtime_start
    p, _ = prepare_versions(
        f, InputSpec("OIL.BRENT.SPOT", "fred", "brent_seven_days", 12), schedule, calendars())
    events = native_events(p, "i_oil", ("OIL.BRENT.SPOT",), small_spec)
    assert events.usable_ts.min() >= pd.Timestamp("2024-03-02", tz="UTC")
    assert pd.notna(events.value.iloc[-1])
    a = align_events(events, schedule)
    assert a.loc[:"2024-03-01", "value"].isna().all()
    assert pd.notna(a.loc["2024-03-04", "value"])


def test_context_native_windows_skip_missing_and_future_revision_keeps_prefix(schedule):
    dates = pd.date_range("2018-01-05", periods=262, freq="W-FRI")
    f = source("US.FINANCIAL_CONDITIONS.NFCI", dates, np.arange(262, dtype=float), pit=True)
    f.loc[10, "value"] = np.nan
    f["realtime_start"] = f.observation_date + pd.Timedelta(days=5)
    f["availability_ts"] = f.realtime_start
    req = InputSpec("US.FINANCIAL_CONDITIONS.NFCI", "fred", "vintage_only", 12)
    p, _ = prepare_versions(f, req, schedule, calendars())
    first = native_events(p, "nfci", (req.series_id,), context=True)
    assert first.value.iloc[:260].isna().all()
    assert first.value.iloc[260] == 1.
    revision = f.iloc[[0]].copy()
    revision["value"] = 1000.
    revision["bronze_id"] = 9999
    revision["realtime_start"] = pd.Timestamp("2024-05-01")
    revision["availability_ts"] = revision.realtime_start
    revised, _ = prepare_versions(revision, req, schedule, calendars())
    second = native_events(pd.concat([p, revised]), "nfci", (req.series_id,), context=True)
    pd.testing.assert_frame_equal(
        first, second[second.usable_ts < revised.usable_ts.iloc[0]].reset_index(drop=True))


def test_frozen_spec_and_run_seal_reject_overwrite_or_tampering(tmp_path):
    from research.market_regime.run import freeze_spec, seal, verify_run
    spec = DetectorSpec()
    frozen = freeze_spec(tmp_path / "spec", spec)
    assert freeze_spec(frozen.parent, spec) == frozen
    with pytest.raises(FileExistsError, match="Frozen specification differs"):
        freeze_spec(frozen.parent, replace(spec, dead_band=.15))
    run = tmp_path / "run"
    run.mkdir()
    artifact = run / "labels.csv"
    artifact.write_text("date,regime\n2024-01-02,GOLDILOCKS\n")
    seal(run, {"performance_computed": False})
    assert verify_run(run)["performance_computed"] is False
    artifact.chmod(0o644)
    artifact.write_text("changed")
    with pytest.raises(ValueError, match="artifact changed"):
        verify_run(run)
    run.chmod(0o755)


def test_v13_marks_only_pre_archive_first_batch_brent_as_reconstructed(schedule):
    from research.market_regime.brent_v13 import reconstruct_early_brent
    dates = pd.to_datetime(["2005-01-03", "2011-04-05"])
    f = source("OIL.BRENT.SPOT", dates, [50., 120.], pit=True)
    f["realtime_start"] = pd.Timestamp("2011-04-06")
    f["availability_ts"] = pd.Timestamp("2011-04-06")
    out, n = reconstruct_early_brent(f)
    assert n == 1
    assert list(out.pit_reliable) == [False, True]
    p, _ = prepare_versions(out, InputSpec("OIL.BRENT.SPOT", "fred", "brent_seven_days", 12), schedule, calendars())
    assert p.usable_ts.iloc[0] == pd.Timestamp("2005-01-10T05:00Z")
    assert p.reconstructed.iloc[0] and not p.reconstructed.iloc[1]
