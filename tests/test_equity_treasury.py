import json

import numpy as np
import pandas as pd
import pytest

from test_policy_cycles import events
from research.calendar_pit import Calendar
from research.data import ts
from research.policy_cycles.states import classify_events, cycles, panel
from research.equity_treasury import feature as F, outcomes as O, spec as S


def equity_versions(calendar):
    rates = {"XLY": .01, "XLI": .02, "XLB": 0.0, "XLP": .001, "XLV": .002, "XLU": .003}
    return {symbol: pd.DataFrame({
        "observation_date": calendar, "value": 100 * (1 + rate) ** np.arange(len(calendar)),
        "ingested_at": pd.Timestamp("2025-01-01"), "availability_ts": pd.Timestamp("2025-01-01"),
        "dq_status": "ok", "bronze_id": np.arange(len(calendar)) + i * len(calendar) + 1,
    }) for i, (symbol, rate) in enumerate(rates.items())}


def test_equal_weight_daily_total_return_ratio_and_42_sessions():
    cal = pd.bdate_range("2024-01-01", periods=80)
    versions = equity_versions(cal)
    result = F.build_feature(versions, cal, cal[42:45])
    assert pd.isna(result.feature.iloc[0])
    assert result.feature.iloc[1] == pytest.approx((1.01 / 1.002) ** 42 - 1)
    assert result.feature_start.iloc[1] == cal[0]
    assert result.feature_end.iloc[1] == cal[42]
    assert len(json.loads(result.input_bronze_ids.iloc[1])) == 6 * 43
    assert result.market_known_at_assumed.iloc[1] <= result.decision_ts.iloc[1]
    assert result.max_source_available_at.iloc[1] > result.decision_ts.iloc[1]
    assert not result.strict_pit_available.iloc[1]
    # Daily equal-sector rebalancing is not a buy-and-hold weighted endpoint return.
    buy_hold = np.mean([1.01 ** 42, 1.02 ** 42, 1]) / np.mean([1.001 ** 42, 1.002 ** 42, 1.003 ** 42]) - 1
    assert result.feature.iloc[1] != pytest.approx(buy_hold)


def test_formation_close_price_cannot_change_prior_session_feature():
    cal = pd.bdate_range("2024-01-01", periods=80)
    versions = equity_versions(cal)
    before = F.build_feature(versions, cal, cal[50:52])
    versions["XLY"].loc[50, "value"] *= 2
    after = F.build_feature(versions, cal, cal[50:52])
    assert before.feature.iloc[0] == after.feature.iloc[0]
    assert before.feature.iloc[1] != after.feature.iloc[1]


@pytest.mark.parametrize("bad_value", [np.nan, 0.0, -1.0])
def test_missing_or_invalid_constituent_invalidates_full_window_without_fill(bad_value):
    cal = pd.bdate_range("2024-01-01", periods=80)
    versions = equity_versions(cal)
    versions["XLY"].loc[25, "value"] = bad_value
    result = F.build_feature(versions, cal, cal[50:72])
    assert result.feature.loc[cal[50:69]].isna().all()
    assert pd.notna(result.feature.loc[cal[69]])


def test_incomplete_daily_bar_is_not_a_completed_total_return_observation():
    cal = pd.bdate_range("2024-01-01", periods=80)
    versions = equity_versions(cal)
    versions["XLY"].loc[42, "ingested_at"] = ts(cal[42], 15).tz_convert("UTC").tz_localize(None)
    result = F.build_feature(versions, cal, cal[43:44])
    assert result.feature.isna().all()


def cpi_versions():
    return pd.DataFrame([
        {"observation_date": pd.Timestamp(date), "value": value,
         "availability_ts": pd.Timestamp(release), "availability_basis": "vintage",
         "bronze_id": i + 1, "dq_status": "ok"}
        for i, (date, value, release) in enumerate([
            ("2022-01-01", 100, "2023-02-01"), ("2022-04-01", 100, "2023-02-01"),
            ("2023-01-01", 103, "2023-02-01"), ("2023-04-01", 105, "2023-05-10")])])


def test_inflation_vintage_day_future_revision_missing_month_and_staleness():
    data = cpi_versions()
    decisions = pd.to_datetime(["2023-05-10", "2023-05-11", "2023-08-31"])
    result = F.inflation_panel(data, decisions)
    assert result.inflation_group.tolist() == ["inflation_unknown", "high_rising", "inflation_unknown"]
    assert result.inflation_yoy.iloc[1] == pytest.approx(5)
    assert result.inflation_dyoy3.iloc[1] == pytest.approx(2)
    assert result.inflation_max_known_at.iloc[1] <= ts(decisions[1], 16).tz_convert("UTC")
    revision = data.iloc[-1].copy()
    revision["value"], revision["availability_ts"], revision["bronze_id"] = 101, pd.Timestamp("2023-06-01"), 99
    revised = pd.concat([data, revision.to_frame().T], ignore_index=True)
    pd.testing.assert_frame_equal(F.inflation_panel(revised, decisions[:2]), result.iloc[:2])
    missing = F.inflation_panel(data.drop(index=1), decisions[1:2])
    assert missing.inflation_group.iloc[0] == "inflation_unknown"


def market_fixture():
    sessions = pd.bdate_range("2023-11-01", "2024-10-31")
    markets = {key: pd.Series(4.0, index=sessions) for key in ["y2", "y5", "y10"]}
    markets["bills"] = pd.Series(3.0, index=sessions)
    history = classify_events(events([("2023-11-01", 3.25, 3.25, True, "2:00 p.m. EST")]))
    decisions = Calendar(sessions, lag=1).formation
    features = panel(history, decisions)
    features["feature"], features["strict_pit_available"], features["inflation_group"] = .01, False, "high_rising"
    return features, cycles(history), markets, sessions


def test_forward_excess_and_yield_endpoints_execution_lag_and_censoring():
    features, cycle_table, markets, sessions = market_fixture()
    markets["y5"].loc["2024-01-31"] = 9.0
    markets["y10"].loc["2024-01-31"] = 9.0
    grid = O.forward_grid(features, cycle_table, markets, sessions)
    row = grid[(grid.decision_date == "2024-01-31") & (grid.target == "SYN8Y") &
               (grid.horizon_months == 3)].iloc[0]
    assert row.execution_date == pd.Timestamp("2024-02-01")
    assert row.end_date == pd.Timestamp("2024-05-01")
    assert row.excess_pp == pytest.approx((row.treasury_total_return - row.bills_return) * 100)
    assert row.treasury_total_return > row.bills_return > 0
    assert row.yield_change_bp == 0
    assert row.control_end == pd.Timestamp("2024-01-29")
    assert row.trailing_yield_change_bp == 0
    assert row.control_known_at_assumed <= row.decision_ts
    assert grid.loc[grid.decision_date == features.index[-1], "excess_pp"].isna().all()


def test_missing_yield_path_or_stale_bill_does_not_create_zero_excess():
    features, cycle_table, markets, sessions = market_fixture()
    markets["y2"].loc["2024-02-15"] = np.nan
    grid = O.forward_grid(features, cycle_table, markets, sessions)
    rows = grid[(grid.decision_date == "2024-01-31") & (grid.horizon_months == 3)].set_index("target")
    assert pd.isna(rows.loc["SYN2Y", "excess_pp"])
    assert pd.notna(rows.loc["SYN8Y", "excess_pp"])
    assert rows.loc["SYN2Y", "yield_change_bp"] == 0
    markets["bills"] = markets["bills"].drop(pd.bdate_range("2024-02-01", "2024-02-15"))
    grid = O.forward_grid(features, cycle_table, markets, sessions)
    row = grid[(grid.decision_date == "2024-01-31") & (grid.horizon_months == 3) &
               (grid.target == "SYN8Y")].iloc[0]
    assert pd.isna(row.bills_return) and pd.isna(row.excess_pp)
    assert pd.notna(row.treasury_total_return)


def regression_fixture(n_cycles=6):
    rng = np.random.default_rng(42)
    rows = []
    for cycle in range(n_cycles):
        x = rng.normal(size=12)
        control = rng.normal(size=12)
        for i in range(12):
            rows.append({"decision_date": pd.Timestamp("2000-01-31") + pd.DateOffset(months=cycle * 12 + i),
                         "feature_pp": x[i], "excess_pp": 1 + .3 * control[i] - .7 * x[i],
                         "yield_change_bp": -20 + 10 * x[i], "trailing_yield_change_bp": control[i],
                         "cycle_id": f"C{cycle}", "cycle_complete": True, "cycle_fully_observed": True,
                         "within_cycle": True, "state": "hiking", "inflation_group": "high_rising",
                         "sample": "design" if cycle < 3 else "reserved", "target": "SYN8Y",
                         "horizon_months": 3, "strict_pit_available": False})
    return pd.DataFrame(rows)


def test_overlapping_months_do_not_substitute_for_independent_completed_cycles():
    data = regression_fixture(1)
    result = O.regression(pd.concat([data] * 100), "excess_pp")
    assert result["observations"] == 1200
    assert result["independent_complete_cycles"] == 1
    assert pd.isna(result["effect_ci_low"])
    data = regression_fixture()
    data.loc[data.cycle_id == "C0", "cycle_fully_observed"] = False
    assert O.regression(data, "excess_pp")["independent_complete_cycles"] == 5


def test_cycle_bootstrap_and_one_incremental_comparison_on_common_rows(monkeypatch):
    monkeypatch.setitem(S.SPEC["dependence"], "bootstrap_reps", 40)
    data = regression_fixture()
    fitted = O.regression(data, "excess_pp", controls=["trailing_yield_change_bp"])
    assert fitted["beta_feature"] == pytest.approx(-.7)
    assert fitted["effect_1pp_weaker"] == pytest.approx(.7)
    assert fitted["bootstrap_valid_draws"] == 40
    assert fitted["effect_ci_low"] == pytest.approx(.7)
    assert fitted["effect_ci_high"] == pytest.approx(.7)
    data.loc[0, "trailing_yield_change_bp"] = np.nan
    output = O.summarize(data)
    comparison = output["incremental_comparison"]
    assert comparison["sample"].tolist() == ["all", "reserved"]
    assert comparison.observations.iloc[0] == len(data) - 1
    assert comparison.delta_r_squared.iloc[0] > 0
    assert comparison.beta_feature.iloc[0] == pytest.approx(-.7)
    assert pd.isna(comparison.effect_ci_low.iloc[1])


def test_cross_cycle_returns_are_descriptive_not_independent_cycle_evidence():
    features, cycle_table, markets, sessions = market_fixture()
    cycle_table["end_known_at"] = pd.to_datetime(cycle_table.end_known_at, utc=True)
    cycle_table.loc[0, "end_known_at"] = ts("2024-04-01", 14).tz_convert("UTC")
    cycle_table.loc[0, "complete"] = True
    grid = O.forward_grid(features, cycle_table, markets, sessions)
    row = grid[(grid.decision_date == "2024-01-31") & (grid.horizon_months == 3)].iloc[0]
    assert not row.within_cycle
    assert pd.notna(row.excess_pp)
    # A cycle that began before the first usable feature is left-truncated, not fully covered.
    assert not grid.cycle_fully_observed.any()


def test_freeze_gate_rejects_input_or_feature_changes_before_returns(tmp_path, monkeypatch):
    hashes = {"equity": "original", "markets": "original"}
    with pytest.raises(RuntimeError, match="Freeze"):
        O.compute(tmp_path, hashes, None, None, None, None)
    S.freeze(tmp_path, hashes)
    frozen = (tmp_path / "spec_frozen.json").read_text()
    S.freeze(tmp_path, hashes)
    assert (tmp_path / "spec_frozen.json").read_text() == frozen
    with pytest.raises(RuntimeError, match="changed"):
        O.compute(tmp_path, {**hashes, "equity": "revised"}, None, None, None, None)
    monkeypatch.setitem(S.FEATURE, "lookback_sessions", 43)
    with pytest.raises(RuntimeError, match="changed"):
        O.compute(tmp_path, hashes, None, None, None, None)
