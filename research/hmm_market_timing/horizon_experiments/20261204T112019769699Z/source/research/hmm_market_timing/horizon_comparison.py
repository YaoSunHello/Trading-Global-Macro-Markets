"""Frozen-fit horizon comparison: no collection, refitting or changes to v1."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.hmm_market_timing.run import STUDY, ROOT, sha
from research_library import resolve_component
from research_library.hmm import forecast_probabilities
from signal_backtest.provenance import FrozenRun, frame_hash

HORIZONS = {1: 'Tomorrow', 5: 'One week', 21: 'One month', 63: 'Three months', 126: 'Six months'}
SOURCE = STUDY / 'experiments/20261204T105839062209Z'
CONFIG = dict(horizons=list(HORIZONS), source_run=str(SOURCE.relative_to(ROOT)),
              bootstrap_draws=6000, bootstrap_seed=20261204, bootstrap_block=126,
              sensitivity_blocks=[63,252], simultaneous_confidence=.995,
              selection='maximum minimum Brier skill against persistence/frequency on common origins',
              support='both simultaneous loss-difference upper bounds <0 and >=60% yearly wins against both',
              minimum_year_origins=100, outcome='future rule category, not next transition time',
              allocation_tested=False, status='exploratory_not_approved')


def load_source(source=SOURCE):
    source=Path(source)
    hashes=json.loads((source/'artifact_hashes.json').read_text())
    for name,digest in hashes.items():
        if sha(source/name)!=digest: raise RuntimeError(f'Source artifact changed: {name}')
    old=pd.read_parquet(source/'forecasts.parquet')
    labels=pd.read_parquet(source/'labels.parquet').regime
    schedule=pd.read_parquet(source/'schedule.parquet')
    fits=json.loads((source/'fitted_models.json').read_text())
    return old,labels,schedule,fits


def project_horizons(old,labels,schedule,fits,source=SOURCE,horizons=None):
    """Reuse origin posteriors, training maps and baseline probabilities exactly."""
    horizons=list(HORIZONS) if horizons is None else list(horizons)
    origin=old[old.horizon.eq(1)].sort_values('date').copy()
    label_names=list(np.load(Path(source)/fits[0]['artifact'],allow_pickle=False)['labels'])
    cal=schedule.index
    transition=labels.ne(labels.shift()) & labels.isin(label_names) & labels.shift().isin(label_names)
    records=[]
    for fit in fits:
        f=origin[origin.fit_id.eq(fit['fit_id'])].copy()
        model=np.load(Path(source)/fit['artifact'],allow_pickle=False)
        if sha(Path(source)/fit['artifact'])!=fit['artifact_sha256']: raise RuntimeError('Fitted artifact changed')
        assert pd.Timestamp(fit['training_end'])<f.date.min()
        k=model['transmat'].shape[0]
        posterior=f[[f'filtered_state_{j}' for j in range(k)]].to_numpy()
        positions=cal.get_indexer(pd.to_datetime(f.date))
        if (positions<0).any(): raise ValueError('Forecast origin missing from calendar')
        base=f[['base_'+name for name in label_names]].to_numpy()
        for h in horizons:
            projected=forecast_probabilities(posterior,model['transmat'],int(h)) @ model['label_map']
            for i,row in enumerate(f.itertuples()):
                pos=positions[i]+h
                target=cal[pos] if pos<len(cal) else pd.NaT
                actual=labels.loc[target] if pd.notna(target) else 'UNDEFINED'
                record=dict(date=row.date,target_date=target,horizon=h,fit_id=row.fit_id,
                            current_label=row.current_label,actual_label=actual,
                            observation_complete=bool(row.observation_complete),
                            target_transition=bool(transition.loc[target]) if pd.notna(target) else False,
                            origin_ordinal=int(positions[i]))
                for j,name in enumerate(label_names):
                    record['p_'+name]=float(projected[i,j]); record['base_'+name]=float(base[i,j])
                valid=record['observation_complete'] and row.current_label in label_names and actual in label_names
                if valid:
                    truth=np.array([actual==name for name in label_names],dtype=float)
                    persist=np.array([row.current_label==name for name in label_names],dtype=float)
                    record.update(brier_hmm=float(np.square(projected[i]-truth).sum()),
                                  brier_persistence=float(np.square(persist-truth).sum()),
                                  brier_frequency=float(np.square(base[i]-truth).sum()),
                                  hit_hmm=bool(label_names[np.argmax(projected[i])]==actual),
                                  hit_persistence=bool(row.current_label==actual),
                                  hit_frequency=bool(label_names[np.argmax(base[i])]==actual),
                                  transition_window=bool(actual!=row.current_label),
                                  largest_probability=float(projected[i].max()),
                                  distance_to_frequency=float(np.abs(projected[i]-base[i]).sum()))
                records.append(record)
    forecasts=pd.DataFrame(records).sort_values(['horizon','date']).reset_index(drop=True)
    # Exact original forecast replay on horizon-specific samples, not the shorter common sample.
    for h in [h for h in [1,21] if h in horizons]:
        a=old[old.horizon.eq(h)].sort_values('date').reset_index(drop=True)
        b=forecasts[forecasts.horizon.eq(h)].sort_values('date').reset_index(drop=True)
        cols=['p_'+name for name in label_names]+['brier_hmm','brier_persistence','brier_frequency']
        if not a.date.equals(b.date): raise RuntimeError('Original origin dates changed')
        np.testing.assert_allclose(a[cols].to_numpy(),b[cols].to_numpy(),rtol=1e-11,atol=1e-12,equal_nan=True)
        if not a.target_date.equals(b.target_date): raise RuntimeError('Original targets changed')
    return forecasts,label_names


def common_sample(forecasts,horizons):
    valid=forecasts.dropna(subset=['brier_hmm'])
    counts=valid.groupby('date').horizon.nunique()
    dates=counts.index[counts.eq(len(horizons))]
    sample=valid[valid.date.isin(dates)].copy()
    if sample.duplicated(['date','horizon']).any(): raise ValueError('Duplicate origin/horizon')
    if sample.empty: raise ValueError('No common sample')
    return sample


def summarise(frame,groups):
    rows=[]
    for keys,f in frame.groupby(groups,sort=True):
        keys=keys if isinstance(keys,tuple) else (keys,)
        row=dict(zip(groups,keys))
        row.update(n=len(f),brier_hmm=f.brier_hmm.mean(),brier_persistence=f.brier_persistence.mean(),
                   brier_frequency=f.brier_frequency.mean())
        for benchmark in ['persistence','frequency']:
            loss=row['brier_'+benchmark]
            row['skill_'+benchmark]=1-row['brier_hmm']/loss if loss>0 else np.nan
        row['minimum_skill']=min(row['skill_persistence'],row['skill_frequency'])
        for col in ['hit_hmm','hit_persistence','hit_frequency','largest_probability','distance_to_frequency']:
            if col in f: row[col]=f[col].mean()
        rows.append(row)
    return pd.DataFrame(rows)


def uncertainty(sample,schedule,config):
    calendar=schedule.index[(schedule.index>=sample.date.min()) & (schedule.index<=sample.date.max())]
    cols=[]; series=[]
    for h in config['horizons']:
        f=sample[sample.horizon.eq(h)].set_index('date')
        for model in ['hmm','persistence','frequency']:
            cols.append((h,model)); series.append(f['brier_'+model].reindex(calendar).to_numpy())
    matrix=np.column_stack(series)
    component=resolve_component('paired_block_mean','1.0.0',dict(block_length=config['bootstrap_block'],
                                draws=config['bootstrap_draws'],seed=config['bootstrap_seed'],confidence=.95))
    res=component(values=matrix)
    intervals=[]; sensitivity=[]
    for block in [config['bootstrap_block']]+config['sensitivity_blocks']:
        if block==config['bootstrap_block']: draws=res['draws']
        else:
            draws=resolve_component('paired_block_mean','1.0.0',dict(block_length=block,
                draws=config['bootstrap_draws'],seed=config['bootstrap_seed'],confidence=.95))(values=matrix)['draws']
        for h in config['horizons']:
            for benchmark in ['persistence','frequency']:
                j=cols.index((h,'hmm')); k=cols.index((h,benchmark))
                delta=draws[:,j]-draws[:,k]
                low,high=np.nanquantile(delta,[.025,.975])
                tail=(1-config['simultaneous_confidence'])/2
                slow,shigh=np.nanquantile(delta,[tail,1-tail])
                row=dict(horizon=h,benchmark=benchmark,block_length=block,
                         mean_difference=float(np.nanmean(matrix[:,j]-matrix[:,k])),
                         lower95=float(low),upper95=float(high),lower_simultaneous=float(slow),upper_simultaneous=float(shigh))
                sensitivity.append(row)
                if block==config['bootstrap_block']: intervals.append(row)
    skill_draws=[]
    for h in config['horizons']:
        hmm=res['draws'][:,cols.index((h,'hmm'))]
        a=res['draws'][:,cols.index((h,'persistence'))]
        b=res['draws'][:,cols.index((h,'frequency'))]
        skill_draws.append(np.minimum(1-hmm/a,1-hmm/b))
    return pd.DataFrame(intervals),pd.DataFrame(sensitivity),np.column_stack(skill_draws),component.provenance()


def calibration_table(sample,label_names):
    rows=[]
    for h,f in sample.groupby('horizon'):
        for name in label_names:
            pred=f['p_'+name].to_numpy(); actual=f.actual_label.eq(name).to_numpy()
            bins=np.minimum((pred*10).astype(int),9)
            for b in range(10):
                mask=bins==b
                if mask.any():
                    rows.append(dict(horizon=h,label=name,bin=b,n=int(mask.sum()),
                                     forecast_mean=float(pred[mask].mean()),actual_frequency=float(actual[mask].mean())))
    return pd.DataFrame(rows)


def analyse(forecasts,schedule,label_names,config):
    common=common_sample(forecasts,config['horizons'])
    common['year']=pd.to_datetime(common.date).dt.year
    summary=summarise(common,['horizon'])
    yearly=summarise(common,['horizon','year'])
    available=summarise(forecasts.dropna(subset=['brier_hmm']),['horizon'])
    transitions=summarise(common,['horizon','target_transition'])
    changes=summarise(common,['horizon','transition_window'])
    categories=summarise(common,['horizon','actual_label'])
    periods=summarise(common.assign(period=np.where(common.year<=2021,'2016-2021','2022-2026')),['horizon','period'])
    intervals,sensitivity,skill_draws,provenance=uncertainty(common,schedule,config)
    offsets=[]
    for h,f in common.groupby('horizon'):
        for offset in range(h):
            subsample=f[f.origin_ordinal.mod(h).eq(offset)]
            if len(subsample):
                item=summarise(subsample,['horizon']);item['offset']=offset;offsets.append(item)
    offsets=pd.concat(offsets,ignore_index=True)
    leaveout=[]
    for year in sorted(common.year.unique()):
        table=summarise(common[common.year.ne(year)],['horizon'])
        table['excluded_year']=int(year)
        table['rank']=table.minimum_skill.rank(ascending=False,method='min')
        leaveout.append(table)
    leaveout=pd.concat(leaveout,ignore_index=True)
    for i,row in summary.iterrows():
        h=int(row.horizon); ys=yearly[yearly.horizon.eq(h)&yearly.n.ge(config['minimum_year_origins'])]
        iv=intervals[intervals.horizon.eq(h)]
        summary.loc[i,'year_slices']=len(ys)
        summary.loc[i,'years_beating_both']=int(ys.minimum_skill.gt(0).sum())
        summary.loc[i,'year_win_fraction']=float(ys.minimum_skill.gt(0).mean())
        summary.loc[i,'simultaneous_evidence_both']=bool(iv.upper_simultaneous.lt(0).all())
        summary.loc[i,'supported_candidate']=bool(iv.upper_simultaneous.lt(0).all() and ys.minimum_skill.gt(0).mean()>=.6)
        summary.loc[i,'bootstrap_best_share']=float((np.argmax(skill_draws,axis=1)==config['horizons'].index(h)).mean())
        summary.loc[i,'leave_year_out_firsts']=int(leaveout[leaveout.horizon.eq(h)]['rank'].eq(1).sum())
    summary=summary.sort_values('minimum_skill',ascending=False).reset_index(drop=True)
    best=int(summary.iloc[0].horizon)
    best_idx=config['horizons'].index(best)
    ranking=[]
    for h in config['horizons']:
        if h==best: continue
        margin=skill_draws[:,best_idx]-skill_draws[:,config['horizons'].index(h)]
        lo,hi=np.nanquantile(margin,[.025,.975])
        ranking.append(dict(best_horizon=best,other_horizon=h,skill_margin_lower95=float(lo),skill_margin_upper95=float(hi)))
    outputs={'summary_common':summary,'summary_available':available,'by_year':yearly,'by_target_transition':transitions,
             'by_transition_window':changes,'by_category':categories,'by_period':periods,'loss_difference_intervals':intervals,
             'block_sensitivity':sensitivity,'nonoverlap_offsets':offsets,'leave_one_year_out':leaveout,
             'ranking_uncertainty':pd.DataFrame(ranking),'calibration':calibration_table(common,label_names)}
    return outputs,common,provenance


def render_chart(summary,path,as_of):
    from research_reporting import chart_style,register_fonts,export_chart,SERIES
    import matplotlib.pyplot as plt
    register_fonts(ROOT/'assets/fonts')
    s=summary.set_index('horizon').loc[list(HORIZONS)]
    with chart_style(require_fonts=True):
        fig,axes=plt.subplots(1,2,figsize=(12,5))
        x=np.arange(len(s))
        for i,(col,name) in enumerate([('brier_hmm','HMM'),('brier_persistence','Today continues'),('brier_frequency','Historical frequencies')]):
            axes[0].plot(x,s[col],marker='o',label=name,color=SERIES[i])
        axes[0].set(title='Forecast loss · lower is better',ylabel='Brier loss')
        axes[0].legend(fontsize=8)
        for col,name,color in [('skill_persistence','Versus today continues',SERIES[0]),('skill_frequency','Versus historical frequencies',SERIES[1])]:
            axes[1].plot(x,100*s[col],marker='o',label=name,color=color)
        axes[1].axhline(0,color='#5B6B7D',linewidth=.8)
        axes[1].set(title='Improvement over benchmarks',ylabel='Brier skill (%)')
        axes[1].legend(fontsize=8)
        for ax in axes:
            ax.set_xticks(x,list(HORIZONS.values()),rotation=25,ha='right')
        export_chart(fig,path,source='Frozen v1 Yahoo/FRED inputs; future rule-based regime labels; common forecast dates',as_of=as_of)
        plt.close(fig)


def execute(source=SOURCE):
    source=Path(source)
    old,labels,schedule,fits=load_source(source)
    config={**CONFIG,'source_run':str(source.relative_to(ROOT))}
    files=[Path(__file__), STUDY/'horizon_study_plan.yaml',STUDY/'data_requirements.yaml',
           STUDY/'horizon_data_catalog.csv',STUDY/'horizon_gap_assessment.json',ROOT/'research/components.yaml',
           ROOT/'src/research_library/hmm.py',ROOT/'src/research_library/validation.py',ROOT/'src/research_library/__init__.py',
           ROOT/'src/signal_backtest/provenance.py',ROOT/'src/research_reporting/__init__.py',ROOT/'yao-secret-theme.md']
    config['source_sha256']={str(p.relative_to(ROOT)):sha(p) for p in files}
    config['dependencies']={p:version(p) for p in ['numpy','pandas','scipy','hmmlearn','matplotlib']}
    identities={'source_spec':sha(source/'spec_frozen.json'),'source_artifact_manifest':sha(source/'artifact_hashes.json'),
                'forecasts':sha(source/'forecasts.parquet'),'labels':sha(source/'labels.parquet'),
                'schedule':sha(source/'schedule.parquet'), 'fits':{f['artifact']:sha(source/f['artifact']) for f in fits}}
    run=FrozenRun.create(STUDY/'horizon_experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'),config,identities)
    for p in files:
        target=run.path/'source'/p.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes())
    print('Frozen horizon plan:',run.path,flush=True)
    forecasts,names=project_horizons(old,labels,schedule,fits,source)
    forecasts.to_parquet(run.path/'forecasts.parquet')
    print('Original daily/monthly forecasts reproduced; evaluating five horizons.',flush=True)
    outputs,common,provenance=analyse(forecasts,schedule,names,config)
    common.to_parquet(run.path/'common_sample.parquet')
    for name,frame in outputs.items(): frame.to_csv(run.path/f'{name}.csv',index=False)
    run.write_json('bootstrap_component',provenance)
    summary=outputs['summary_common']
    best=int(summary.iloc[0].horizon)
    support=summary[summary.supported_candidate.eq(True)]
    recommendation=dict(descriptive_best_horizon=best,descriptive_best_name=HORIZONS[best],
        supported_candidates=[HORIZONS[int(h)] for h in support.horizon],
        unique_best_established=bool(len(support) and outputs['ranking_uncertainty'].skill_margin_lower95.gt(0).all()),
        common_origin_count=int(common.date.nunique()),first_origin=str(common.date.min().date()),last_origin=str(common.date.max().date()),
        source_label_end=str(labels.index[-1].date()),target='future rule-based category',
        prior_results_seen=True,independent_holdout=False,allocation_tested=False,
        source_hashes_verified=True,original_horizons_replayed=True)
    run.write_json('recommendation',recommendation)
    render_chart(summary,run.path/'horizon_comparison.png',str(labels.index[-1].date()))
    run.verify({},identities)
    assert all(sha(ROOT/p)==digest for p,digest in config['source_sha256'].items())
    run.write_json('artifact_hashes',{str(p.relative_to(run.path)):sha(p) for p in run.path.rglob('*') if p.is_file()})
    print(summary.to_string(index=False),flush=True)
    print(json.dumps(recommendation,indent=2),flush=True)
    print('Completed:',run.path,flush=True)
    return run.path


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,default=SOURCE)
    execute(parser.parse_args().source)
