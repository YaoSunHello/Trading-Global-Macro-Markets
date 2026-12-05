"""Minimally transformed, release-aware market observations; contract 1.0.0."""
from bisect import insort
import json
import numpy as np
import pandas as pd


def minimal_market_events(versions, series_id, transformation, expected_dates):
    """Native log returns, VIX-like levels or percent-to-bp differences.

    Never transform an as-of-filled price. Reconstruct the history known at each
    release; earlier versions never see later revisions. expected_dates must be
    a conservative native calendar supplied by caller. Gaps/nulls invalidate a
    change, rather than manufacturing a zero or a one-day multi-day return.
    Caller aligns events to its decision clock and owns the calendar assumption.
    """
    if transformation not in ('log_return','level','difference_bp'):
        raise ValueError('Unknown transformation')
    f=versions[versions.series_id.eq(series_id)].copy()
    if f.empty:raise ValueError('Missing source series')
    f['observation_date']=pd.to_datetime(f.observation_date).dt.normalize()
    f['usable_ts']=pd.to_datetime(f.usable_ts,utc=True).astype('datetime64[ns, UTC]')
    if f.usable_ts.isna().any():raise ValueError('Missing release timestamp')
    f=f.sort_values(['usable_ts','observation_date','bronze_id'])
    calendar=pd.DatetimeIndex(expected_dates).normalize().sort_values().unique()
    rows=[]
    # Preserve revisions: at each release, evaluate the latest known native date
    # and its predecessor, not the chronologically previous release value.
    history={};dates=[]
    for when,updates in f.groupby('usable_ts',sort=True):
        for row in updates.itertuples(index=False):
            date=row.observation_date
            if date not in history:insort(dates,date)
            history[date]=row
        current=history[dates[-1]];previous=history[dates[-2]] if len(dates)>1 else None
        value=float(current.value);reason='observed';prev_date=pd.NaT
        if not np.isfinite(value):
            value=np.nan;reason='missing_native_value'
        elif transformation!='level':
            if previous is None:
                value=np.nan;reason='first_observation'
            else:
                prev_date=previous.observation_date
                if not np.isfinite(previous.value):value=np.nan;reason='missing_predecessor'
                elif calendar.searchsorted(current.observation_date,side='left') > calendar.searchsorted(prev_date,side='right'):
                    value=np.nan;reason='native_calendar_gap'
                elif transformation=='log_return':
                    if current.value<=0 or previous.value<=0:value=np.nan;reason='nonpositive_price'
                    else:value=float(np.log(current.value/previous.value))
                else:value=float(100*(current.value-previous.value))
        rows.append(dict(name=series_id,series_id=series_id,sources=json.dumps([series_id]),
            observation_date=current.observation_date,previous_observation_date=prev_date,
            usable_ts=when,bronze_id=int(updates.bronze_id.max()),event_id=f'{series_id}:{int(updates.bronze_id.max())}',
            value=value,raw=value,source_missing=not np.isfinite(value),
            transformation=transformation,transform_status=reason,
            max_stale=current.max_stale,reconstructed=bool(current.reconstructed),
            pit_reliable=bool(current.pit_reliable),original_availability_ts=current.original_availability_ts,
            ingested_at=current.ingested_at))
    out=pd.DataFrame(rows)
    for c in ['usable_ts','original_availability_ts','ingested_at']:
        out[c]=pd.to_datetime(out[c],utc=True).astype('datetime64[ns, UTC]')
    return out
