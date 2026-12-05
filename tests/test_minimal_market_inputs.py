import numpy as np
import pandas as pd
from numpy.testing import assert_allclose
from research_library.market_inputs import minimal_market_events


def versions(dates,values,releases=None):
    dates=pd.to_datetime(dates)
    release=pd.to_datetime(releases,utc=True) if releases is not None else dates.tz_localize('UTC')+pd.Timedelta(days=1)
    return pd.DataFrame(dict(series_id='x',observation_date=dates,value=values,usable_ts=release,
        bronze_id=np.arange(len(values)),max_stale=5,reconstructed=True,pit_reliable=False,
        original_availability_ts=release,ingested_at=release))


def test_native_returns_and_basis_points_are_not_price_level_differences():
    f=versions(['2020-01-02','2020-01-03','2020-01-06'],[100,110,99])
    cal=pd.bdate_range('2020-01-01','2020-01-10')
    e=minimal_market_events(f,'x','log_return',cal)
    assert np.isnan(e.value.iloc[0]);assert_allclose(e.value.iloc[1:],[np.log(1.1),np.log(.9)])
    rates=versions(['2020-01-02','2020-01-03'],[4,4.1])
    assert_allclose(minimal_market_events(rates,'x','difference_bp',cal).value.iloc[1],10)
    assert_allclose(minimal_market_events(rates,'x','level',cal).value,[4,4.1])


def test_missing_updates_and_calendar_gaps_do_not_manufacture_daily_returns():
    cal=pd.bdate_range('2020-01-01','2020-01-10')
    missing=versions(['2020-01-02','2020-01-03','2020-01-06'],[100,np.nan,110])
    e=minimal_market_events(missing,'x','log_return',cal)
    assert e.value.isna().all()
    gap=versions(['2020-01-02','2020-01-06'],[100,110])
    e=minimal_market_events(gap,'x','log_return',cal)
    assert e.transform_status.iloc[-1]=='native_calendar_gap' and np.isnan(e.value.iloc[-1])


def test_future_revision_cannot_rewrite_past_transformed_events():
    cal=pd.bdate_range('2020-01-01','2020-01-20')
    f=versions(['2020-01-02','2020-01-03','2020-01-02'],[100,110,105],
        ['2020-01-03','2020-01-04','2020-01-10'])
    prefix=minimal_market_events(f.iloc[:2],'x','log_return',cal)
    full=minimal_market_events(f,'x','log_return',cal)
    pd.testing.assert_frame_equal(prefix,full.iloc[:2].reset_index(drop=True))
    assert_allclose(full.value.iloc[-1],np.log(110/105))
    assert full.usable_ts.iloc[-1]==pd.Timestamp('2020-01-10',tz='UTC')


def test_new_late_historical_observation_does_not_leak_into_past_gap_decision():
    cal=pd.bdate_range('2020-01-01','2020-01-20')
    f=versions(['2020-01-02','2020-01-06','2020-01-03'],[100,110,105],
        ['2020-01-03','2020-01-07','2020-01-10'])
    prefix=minimal_market_events(f.iloc[:2],'x','log_return',cal)
    full=minimal_market_events(f,'x','log_return',cal)
    pd.testing.assert_frame_equal(prefix,full.iloc[:2].reset_index(drop=True))
    assert np.isnan(full.value.iloc[1]);assert_allclose(full.value.iloc[-1],np.log(110/105))
