"""Study loader reusing original preparation without requiring missing raw files.

No acquisition here. Missing raw evidence is explicitly recorded; ingestion
clocks still gate finality, and no unverified unfinished bar is admitted.
"""
from pathlib import Path

import exchange_calendars as xcals
import pandas as pd

from macrodb import MacroDB
from macrodb.providers.base import SeriesRequest
from macrodb.providers.yahoo import BASE, YahooAdapter
from research.market_regime.data import (DataBundle, confirm_bars, frame_digest, prepare_versions)


def load_inputs(spec, start, end):
    stop = min(pd.Timestamp(end, tz='UTC')+pd.Timedelta(days=1), pd.Timestamp.now(tz='UTC'))
    calendar=xcals.get_calendar('XNYS',start='1950-01-01',end=stop.tz_localize(None).normalize()+pd.Timedelta(days=20))
    schedule=calendar.schedule
    sessions=schedule[(schedule['close']<stop)&(schedule.index>=pd.Timestamp(start))].copy()
    sessions.attrs['age_calendar']=schedule.index
    db=MacroDB(read_only=True)
    frames=[]; exclusions=[]; finality=[]; identities={}; raw_evidence=[]
    try:
        sources=db.con.execute("SELECT * FROM ref_calendar WHERE calendar_id IN ('US_BANK','UK_BANK') ORDER BY 1,2").fetchdf()
        identities['source_calendars']=frame_digest(sources)
        for requirement in spec.inputs:
            source=db.get(requirement.series_id,provider=requirement.provider,vintage='all',quality='all',include_estimates=False)
            if source.empty: raise ValueError(f'Missing central input: {requirement.series_id}')
            identities[requirement.series_id]=frame_digest(source)
            if requirement.provider=='yahoo':
                source=source.sort_values('bronze_id').drop_duplicates('observation_date',keep='last').copy()
                symbol=source.source_series_id.iloc[0]
                response=db.con.execute('SELECT response_id,fetched_at,content_sha256,archive_path FROM prov_raw_response WHERE request_url=? ORDER BY response_id DESC LIMIT 1',[f'{BASE}/{symbol}']).fetchone()
                source['bar_verified_at']=pd.to_datetime(source.ingested_at,utc=True)
                source['verification_response_id']=None
                if response:
                    present=(Path(db.settings.raw_dir)/response[3]).is_file()
                    raw_evidence.append(dict(series_id=requirement.series_id,response_id=response[0],content_sha256=response[2],archive_path=response[3],archive_present=present))
                    if present:
                        obs=YahooAdapter.parse(db.raw_response(response[0]),SeriesRequest('yahoo',symbol,['close'],'D'))
                        proof=pd.DataFrame({'observation_date':pd.to_datetime([o.observation_date for o in obs]),'value':[o.value_num for o in obs]})
                        source['bar_verified_at']=confirm_bars(source,proof,response[1])
                        source['verification_response_id']=response[0]
                finality.append(source[['series_id','observation_date','bronze_id','ingested_at','bar_verified_at','verification_response_id']])
            prepared,rejected=prepare_versions(source,requirement,schedule,sources)
            frames.append(prepared);exclusions.append(rejected)
    finally: db.close()
    identities['raw_evidence']=raw_evidence
    return DataBundle(pd.concat(frames,ignore_index=True),sessions,sources,pd.concat(exclusions,ignore_index=True),identities,pd.concat(finality,ignore_index=True),pd.DataFrame())
