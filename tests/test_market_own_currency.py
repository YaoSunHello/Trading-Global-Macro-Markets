from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from research.market_regime.cash_data import cash_calendar, reconstruct_cash
from research.market_regime.performance_data import native_returns, overnight_returns
from research.market_regime.performance_spec import Instrument


def instrument(currency="GBP"):
    return Instrument("OWN", "Actual own-currency line", "Equity", "Equity", "fund_total_return",
                      "OWN.adj_close", currency, "XLON", "2000-01-01", "2000-01-01",
                      mapping_rule="native_hold", circularity="none", return_basis="own_currency",
                      cash_currency=currency, cash_series_ids=("GBP.CASH.SONIA",),
                      quote_scale=100, cash_day_count=365 if currency == "GBP" else 360)


def test_pence_own_returns_never_converted_with_fx_or_mislabelled_usd():
    prices = pd.DataFrame({"observation_date": pd.to_datetime(["2026-11-23", "2026-11-24"]),
                           "close_ts": pd.to_datetime(["2026-11-23T16:30Z", "2026-11-24T16:30Z"]),
                           "level": [10000., 10100.]})
    ret = native_returns(prices, instrument(), fx=pd.DataFrame({"value": [999.]}))
    assert ret.raw_return.iloc[0] == pytest.approx(.01)
    assert ret.local_level.iloc[0] == 101
    assert ret.usd_level.isna().all()
    assert ret.fx_status.eq("own_currency_no_fx").all()
    with pytest.raises(ValueError, match="100x"):
        native_returns(prices.assign(level=[100., 10100.]), instrument())


def test_latest_known_cash_strict_clock_negative_rates_and_day_counts():
    intervals = pd.DataFrame({"start_ts": pd.to_datetime(["2026-11-24T16:30Z"]),
                              "calendar_days": [3]})
    events = pd.DataFrame({"usable_ts": pd.to_datetime(["2026-11-24T12:00Z", "2026-11-24T16:30Z"]),
                           "rate_decimal": [-.005, 99.], "observation_date": pd.to_datetime(
                               ["2026-11-23", "2026-11-24"])})
    age = pd.bdate_range("2026-11-01", "2026-12-01")
    expected = overnight_returns(intervals, events, age, day_count=360)
    assert expected.risk_free.iloc[0] == pytest.approx(-.005 * 3 / 360)
    changed = events.copy()
    changed.loc[1, "rate_decimal"] = -99.
    pd.testing.assert_frame_equal(expected, overnight_returns(intervals, changed, age, day_count=360))
    missing = events.copy(); missing.loc[0, "rate_decimal"] = np.nan
    assert overnight_returns(intervals, missing, age, day_count=360).risk_free.isna().all()


def test_cash_transition_uses_estr_warm_history_and_splits_new_year_interval():
    intervals = pd.DataFrame({"start_ts": pd.to_datetime(["2021-12-31T16:30Z", "2022-01-03T16:30Z"]),
                              "start_date": pd.to_datetime(["2021-12-31", "2022-01-03"]),
                              "calendar_days": [3, 1]})
    events = pd.DataFrame({"usable_ts": pd.to_datetime(["2021-12-31T12:00Z"] * 2),
                           "rate_decimal": [.02, -.005], "observation_date": pd.to_datetime(["2021-12-30"] * 2),
                           "cash_phase": ["EONIA", "ESTR"]})
    result = overnight_returns(intervals, events, pd.bdate_range("2021-12-01", "2022-02-01"), day_count=360)
    assert result.risk_free.iloc[0] == pytest.approx((.02 - 2 * .005) / 360)
    assert result.risk_free.iloc[1] == pytest.approx(-.005 / 360)


def test_public_sonia_delay_and_target_weekend_do_not_backdate_releases():
    f = pd.DataFrame({"observation_date": pd.to_datetime(["2026-11-20"]),
                      "availability_ts": ["2026-11-25T22:00Z"], "ingested_at": ["2026-11-25T22:00Z"],
                      "pit_reliable": [False], "value": [4.], "dq_status": ["valid"]})
    gbp = reconstruct_cash(f, "GBP.CASH.SONIA", cash_calendar("GBP", "2026-11-01", "2026-12-01"))
    assert gbp.usable_ts.iloc[0] == pd.Timestamp("2026-11-24T12:00Z")
    assert gbp.original_ingested_at.iloc[0] == pd.Timestamp("2026-11-25T22:00Z")
    assert gbp.availability_reconstructed.iloc[0]
    eur = reconstruct_cash(f, "EUR.CASH.ESTR", cash_calendar("EUR", "2026-11-01", "2026-12-01"))
    assert eur.usable_ts.iloc[0] == pd.Timestamp("2026-11-23T11:00Z")
    genuine = reconstruct_cash(f.assign(pit_reliable=True), "EUR.CASH.ESTR",
                               cash_calendar("EUR", "2026-11-01", "2026-12-01"))
    assert genuine.usable_ts.iloc[0] == pd.Timestamp("2026-11-25T22:00Z")
