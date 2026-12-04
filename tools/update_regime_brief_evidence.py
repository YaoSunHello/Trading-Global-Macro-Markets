"""Dated reconstructed regime evidence using the unchanged accepted detector.

Refresh MacroDB separately. This runner reads it only and preserves the saved prefix.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from research.market_regime.data import load_data, frame_digest
from research.market_regime.marketregime import detect
from research.market_regime.monthly_delivery import combine_scores
from research.market_regime.run import sha256, verify_run
from research.market_regime.spec import DetectorSpec

BASELINE = Path('research/market_regime/actual_runs/20261125T231059Z-6fbd7372')


def main(out, day):
    out = Path(out)
    out.mkdir(exist_ok=False, parents=True)
    verify_run(BASELINE)
    cutoff = pd.Timestamp(day, tz='UTC') + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    # Same assessment convention as the previous brief: evaluate at the dated cutoff,
    # with Yahoo next-ET-midnight and FRED conservative release floors retained.
    bundle = load_data(end=day)
    specs = [i for i in DetectorSpec().inputs if i.role == 'detector']
    versions = bundle.versions[bundle.versions.series_id.isin([i.series_id for i in specs])].copy()
    versions = versions[(versions.observation_date <= pd.Timestamp(day)) & (versions.usable_ts < cutoff)]
    old = pd.read_parquet(BASELINE / 'live_snapshot/prior_scores.parquet')
    old = pd.concat([old, pd.read_parquet(BASELINE / 'live_snapshot/assessment.parquet')])
    schedule = bundle.schedule.loc[bundle.schedule.index > old.index[-1]].copy()
    schedule.attrs = dict(bundle.schedule.attrs)
    if schedule.empty or schedule.index[-1] != pd.Timestamp(day):
        raise ValueError('Target must be a completed XNYS session after the saved baseline')
    schedule.loc[pd.Timestamp(day), 'open'] = cutoff
    result = detect(versions, schedule)
    combined = combine_scores(old, result['labels'])
    pd.testing.assert_frame_equal(combined.loc[old.index, ['regime', 'stressed']], old[['regime', 'stressed']], check_dtype=False)
    current = combined.iloc[-1]
    if not current.valid:
        raise ValueError('Target regime unavailable under the fixed missing/staleness rules')
    details = result['aligned_features']
    date_col = details.columns[0]
    live = details[pd.to_datetime(details[date_col]) == pd.Timestamp(day)].copy()
    if not (pd.to_datetime(live.loc[live.input_status.eq('live'), 'usable_ts'], utc=True) < cutoff).all():
        raise AssertionError('Feature crosses the assessment cutoff')
    def save(frame, name, index=True):
        frame = frame.copy(); frame.attrs = {}; frame.to_parquet(out / name, index=index)
    save(versions, 'versions.parquet', False)
    save(schedule, 'schedule.parquet')
    save(combined, 'labels.parquet')
    save(bundle.exclusions, 'exclusions.parquet', False)
    live.to_csv(out / 'freshness.csv', index=False)
    change = combined.regime.ne(combined.regime.shift())
    summary = {'assessment_session': day, 'assessment_cutoff': cutoff.isoformat(),
               'retrieved_at': datetime.now(timezone.utc).isoformat(),
               'status': 'RECONSTRUCTED_DATED_ASSESSMENT', 'historical_live_or_pit_claim': False,
               'regime': current.regime, 'regime_raw': current.regime_raw, 'stressed': bool(current.stressed),
               **{k: float(current[k]) for k in ['G', 'G_mean63', 'I', 'S']},
               'persisted_state_start': str(combined.index[change][-1].date()),
               'baseline': str(BASELINE), 'baseline_manifest_sha256': sha256(BASELINE / 'manifest.json'),
               'accepted_prefix_preserved': True,
               'timing_policy': 'Fixed conservative source clocks; collected after target date; reconstructed not historical live/PIT.',
               'methodology': DetectorSpec().configuration()}
    (out / 'summary.json').write_text(json.dumps(summary, indent=2, default=str)+'\n')
    (out / 'input_identities.json').write_text(json.dumps({s: frame_digest(f) for s, f in versions.groupby('series_id')}, indent=2, default=str)+'\n')
    print(json.dumps({k: summary[k] for k in ['assessment_session','regime','regime_raw','stressed','G','G_mean63','I','S','persisted_state_start']}, indent=2))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True); parser.add_argument('--day',required=True)
    args=parser.parse_args(); main(args.out,args.day)
