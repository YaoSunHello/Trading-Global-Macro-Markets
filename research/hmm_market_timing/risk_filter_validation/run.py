"""Frozen, causal input-risk validation. No collection or allocation backtest."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import shutil
import warnings
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
import yaml
from research.hmm_market_timing.run import ROOT, CONFIG, _fit, sha
from research.hmm_market_timing.diagnostics import validate_source
from research_library import resolve_component
from research_library.risk_validation import canonical_probabilities, state_risk_score
from signal_backtest.provenance import FrozenRun, frame_hash

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'experiments/20261204T105839062209Z'
FEATURES=list(CONFIG['feature_order'])
CONTROL_NAMES=['rv1','rv5','rv21','return21','trend50_200']
HORIZONS=[21,5]
COMPONENT_NAMES=['causal_hmm_filter','forward_risk_targets','canonical_risk_states','FixedRiskModel',
                 'forecast_losses','confirmed_warnings','sustained_risk_events','match_risk_events','paired_block_mean']
C={name:resolve_component(name,'1.0.0') for name in COMPONENT_NAMES}


def json_file(path, value):
    path.write_text(json.dumps(value,indent=2,default=lambda x:x.item() if isinstance(x,np.generic) else str(x),allow_nan=False)+'\n')


def source_prices(versions, schedule, key):
    """Latest saved restated native values; source acceptance already frozen."""
    f=versions[versions.series_id.eq(key)].sort_values(['observation_date','usable_ts','bronze_id']).drop_duplicates('observation_date',keep='last').copy()
    f['observation_date']=pd.to_datetime(f.observation_date).dt.normalize()
    f['usable_ts']=pd.to_datetime(f.usable_ts,utc=True).astype('datetime64[ns, UTC]')
    f.loc[f.dq_status.isin(['missing','invalid']),'value']=np.nan
    return f.set_index('observation_date')


def prepare_inputs():
    validate_source(SOURCE)
    x=pd.read_parquet(SOURCE/'features_clean.parquet')
    schedule=pd.read_parquet(SOURCE/'schedule.parquet')
    versions=pd.read_parquet(SOURCE/'versions.parquet')
    spx=source_prices(versions,schedule,'SPX.close')
    levels=spx.value.reindex(schedule.index)
    # One bar on every expected XNYS date, retaining holes. No pct_change padding.
    r=np.log(levels).diff()
    controls=pd.DataFrame(index=schedule.index)
    for h in [1,5,21]: controls[f'rv{h}']=r.pow(2).rolling(h,min_periods=h).sum()*252/h
    controls['return21']=np.log(levels/levels.shift(21))
    controls['trend50_200']=np.log(levels.rolling(50,min_periods=50).mean()/levels.rolling(200,min_periods=200).mean())
    controls['below200']=levels<levels.rolling(200,min_periods=200).mean()
    controls['ma50_below200']=controls.trend50_200<0
    controls['source_usable_ts']=spx.usable_ts.reindex(schedule.index)
    events=controls.dropna(subset=['source_usable_ts']).sort_values('source_usable_ts').reset_index(drop=True)
    clock=pd.DataFrame({'date':schedule.index,'decision_ts':pd.to_datetime(schedule.open,utc=True).to_numpy()})
    aligned=pd.merge_asof(clock,events,left_on='decision_ts',right_on='source_usable_ts',direction='backward',allow_exact_matches=False).set_index('date')
    assert (aligned.source_usable_ts.dropna()<aligned.loc[aligned.source_usable_ts.notna(),'decision_ts']).all()
    source_days=aligned.source_usable_ts.dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize()
    age=schedule.index.searchsorted(aligned.index)-schedule.index.searchsorted(source_days)
    aligned['source_age_sessions']=age
    aligned.loc[age>5,CONTROL_NAMES]=np.nan
    targets={}
    for h in HORIZONS:
        f=C['forward_risk_targets'](levels=levels) if h==21 else resolve_component('forward_risk_targets','1.0.0',{'horizon':h})(levels=levels)
        # All prices in the target must have been released/accepted before calibration.
        native_usable=spx.usable_ts.reindex(schedule.index)
        maturity=[]
        for i in range(len(f)):
            w=native_usable.iloc[i:i+h+1]
            maturity.append(w.max() if len(w)==h+1 and w.notna().all() else pd.NaT)
        f['mature_at']=pd.to_datetime(maturity,utc=True)
        targets[h]=f
    return x,schedule,versions,spx,levels,aligned,targets


def params_for_fit(record, train, seed=None):
    if seed is None:
        a=np.load(SOURCE/record['artifact'])
        assert record['feature_order']==FEATURES
        assert frame_hash(train)==record['training_hash']
        return {k:a[k] for k in ['startprob','transmat','means','variances','scaler_mean','scaler_scale']},record
    config={**CONFIG,'seeds':[seed]}
    scaler,model,selected,diagnostics,lengths=_fit(train,config)
    p=dict(startprob=model.startprob_,transmat=model.transmat_,means=model.means_,variances=np.diagonal(model.covars_,axis1=1,axis2=2),scaler_mean=scaler.mean_,scaler_scale=scaler.scale_)
    return p,{**record,'seed':selected,'diagnostics':diagnostics,'sequence_lengths':lengths}


def filtered(values, p, prior=None):
    z=(values.to_numpy()-p['scaler_mean'])/p['scaler_scale']
    return C['causal_hmm_filter'](values=z,**{k:p[k] for k in ['startprob','transmat','means','variances']},prior=prior)


def calibrate_fold(train, test, p, controls, targets, cutoff, fit_id, run, tag):
    qt,_=filtered(train,p);qv,ll=filtered(test,p,prior=qt[-1])
    common=pd.concat([train,controls.reindex(train.index)[CONTROL_NAMES]],axis=1)
    test_common=pd.concat([test,controls.reindex(test.index)[CONTROL_NAMES]],axis=1)
    complete=common.notna().all(axis=1)
    mature21=targets[21].reindex(train.index)
    rank_mask=complete & mature21.complete & mature21.mature_at.lt(cutoff)
    if not rank_mask.any(): raise RuntimeError('No mature training targets for canonical risk mapping')
    mu=p['means']*p['scaler_scale']+p['scaler_mean']
    var=p['variances']*p['scaler_scale']**2
    mapping=C['canonical_risk_states'](posterior=qt[rank_mask],targets=mature21.loc[rank_mask,'variance'],means=mu,variances=var)
    canonical_train=canonical_probabilities(qt,mapping);canonical_test=canonical_probabilities(qv,mapping)
    # Runtime invariance check with a fixed permutation (not a fitted ordering).
    perm=np.arange(qt.shape[1])[::-1]
    other=C['canonical_risk_states'](posterior=qt[rank_mask][:,perm],targets=mature21.loc[rank_mask,'variance'],means=mu[perm],variances=var[perm])
    assert np.allclose(canonical_test,canonical_probabilities(qv[:,perm],other),atol=1e-12)
    model_records=[];rows=[]
    for h in HORIZONS:
        f=targets[h].reindex(train.index)
        known=complete & f.complete & f.mature_at.lt(cutoff)
        if known.sum()<100: raise RuntimeError('Insufficient mature training rows')
        y=f.loc[known,'variance'].to_numpy()
        threshold=float(np.quantile(y,.8,method='linear'))
        event=(y>threshold).astype(int)
        dd=(f.loc[known,'drawdown'].to_numpy()<=-.10).astype(int)
        base_x=common.loc[known].to_numpy();aug_x=np.c_[base_x,canonical_train[known]]
        test_ok=test_common.notna().all(axis=1)
        bx=test_common.loc[test_ok].to_numpy();ax=np.c_[bx,canonical_test[test_ok]]
        out=pd.DataFrame(index=test.index)
        for method,xx,vx in [('baseline',base_x,bx),('hmm',aug_x,ax)]:
            for kind,target,name in [('variance',y,'variance'),('event',event,'event'),('event',dd,'drawdown')]:
                model=resolve_component('FixedRiskModel','1.0.0',{'kind':kind})().fit(xx,target)
                out.loc[test_ok,f'{method}_{name}']=model.predict(vx) if len(vx) else np.array([])
                model_records.append(dict(horizon=h,method=method,target=name,training_rows=int(known.sum()),
                    latest_target_origin=str(train.index[known][-1]),latest_target_maturity=str(f.loc[known,'mature_at'].max()),
                    feature_order=FEATURES+CONTROL_NAMES+([f'canonical_q{i}' for i in range(5)] if method=='hmm' else []),**model.artifact()))
        # Standalone state-conditional estimates use the same matured rows.
        q=qt[known];weight=q.sum(0)
        vr=(np.sum(q*y[:,None],axis=0)+21*y.mean())/(weight+21)
        er=(np.sum(q*event[:,None],axis=0)+21*event.mean())/(weight+21)
        out['standalone_variance']=qv@vr;out['standalone_event']=qv@er
        out['frequency_variance']=y.mean();out['frequency_event']=event.mean()
        # HAR is a practical reference; it is not the matched information baseline.
        har=resolve_component('FixedRiskModel','1.0.0')().fit(common.loc[known,['rv1','rv5','rv21']],y)
        out.loc[test_ok,'har_variance']=har.predict(test_common.loc[test_ok,['rv1','rv5','rv21']])
        out['persistence_variance']=controls.reindex(test.index).rv21
        out['risk_score']=state_risk_score(qv,mapping)
        out['predictive_log_density']=ll
        out['probability_entropy']=-(qv*np.log(np.maximum(qv,1e-300))).sum(1)
        out['observation_complete']=test.notna().all(1)
        out['covariates_complete']=test_ok
        for i in range(5):out[f'canonical_q{i}']=canonical_test[:,i]
        out['variance_threshold']=threshold
        out['actual_variance']=targets[h].reindex(test.index).variance
        out['actual_drawdown']=targets[h].reindex(test.index).drawdown
        out['target_end']=targets[h].reindex(test.index).target_end
        out['target_mature_at']=targets[h].reindex(test.index).mature_at
        out['actual_event']=np.where(out.actual_variance.notna(),(out.actual_variance>threshold).astype(float),np.nan)
        out['actual_dd_event']=np.where(out.actual_drawdown.notna(),(out.actual_drawdown<=-.10).astype(float),np.nan)
        out['horizon']=h;out['fit_id']=fit_id;out['variant']=tag;out['decision_ts']=cutoff
        # decision_ts below is per origin, not merely the fold cutoff.
        out['training_cutoff']=cutoff
        rows.append(out.reset_index(names='date'))
    artifact=dict(fit_id=fit_id,variant=tag,mapping=mapping,training_start=str(train.index[0]),training_end=str(train.index[-1]),
        training_hash=frame_hash(train),cutoff=str(cutoff),rank_rows=int(rank_mask.sum()),
        rank_latest_maturity=str(mature21.loc[rank_mask,'mature_at'].max()),models=model_records)
    json_file(run.path/f'{tag}_{fit_id}_calibration.json',artifact)
    np.savez_compressed(run.path/f'{tag}_{fit_id}_posterior.npz',train=qt,test=qv,**p)
    return pd.concat(rows,ignore_index=True),artifact


def add_losses(predictions, schedule):
    f=predictions.copy();f['decision_ts']=f.date.map(schedule.open)
    f['eligible']=f.covariates_complete & f.observation_complete & f.actual_variance.notna()
    for method in ['baseline','hmm','standalone','frequency']:
        losses=C['forecast_losses'](y=f.actual_variance,variance=f[f'{method}_variance'],event=f.actual_event,probability=f[f'{method}_event'])
        for name,value in losses.items(): f[f'{method}_{name}']=np.where(f.eligible,value,np.nan)
    for method in ['har','persistence']:
        v=f[f'{method}_variance'].to_numpy();y=f.actual_variance.to_numpy()
        ratio=np.maximum(y,1e-12)/np.maximum(v,1e-12)
        f[f'{method}_qlike']=np.where(f.eligible,ratio-np.log(ratio)-1,np.nan)
    for method in ['baseline','hmm']:
        f[f'{method}_dd_brier']=np.where(f.eligible,(f[f'{method}_drawdown']-f.actual_dd_event)**2,np.nan)
    f['delta_qlike']=f.hmm_qlike-f.baseline_qlike
    f['delta_brier']=f.hmm_brier-f.baseline_brier
    return f


def summarize(predictions, run, calendar):
    rows=[];cal=[];separation=[]
    for (variant,h),g in predictions.groupby(['variant','horizon']):
        full=g.set_index('date').sort_index().reindex(calendar[(calendar>=g.date.min())&(calendar<=g.date.max())])
        for block in [63,21,126]:
            if not np.isfinite(full[['delta_qlike','delta_brier']]).any().all():continue
            b=resolve_component('paired_block_mean','1.0.0',dict(block_length=block,draws=6000,seed=20261204,confidence=.975))(values=full[['delta_qlike','delta_brier']].to_numpy())
            ci95=np.nanquantile(b['draws'],[.025,.975],axis=0).T
            for j,loss in enumerate(['qlike','brier']):
                rows.append(dict(variant=variant,horizon=int(h),block=block,loss=loss,n=int(full[f'delta_{loss}'].notna().sum()),
                    baseline=float(full[f'baseline_{loss}'].mean()),hmm=float(full[f'hmm_{loss}'].mean()),difference=float(b['mean'][j]),
                    low95=float(ci95[j,0]),high95=float(ci95[j,1]),low_adjusted=float(b['interval'][j,0]),high_adjusted=float(b['interval'][j,1])))
        g=g[g.eligible]
        for method in ['baseline','hmm','standalone','frequency']:
            for lo in np.arange(0,1,.1):
                a=g[(g[f'{method}_event']>=lo)&(g[f'{method}_event']<(lo+.1 if lo<.9 else 1.0000001))]
                if len(a):cal.append(dict(variant=variant,horizon=h,method=method,bin_low=float(lo),n=len(a),forecast=float(a[f'{method}_event'].mean()),event_rate=float(a.actual_event.mean())))
    scores=pd.DataFrame(rows);scores.to_csv(run.path/'paired_scores.csv',index=False)
    pd.DataFrame(cal).to_csv(run.path/'calibration_bins.csv',index=False)
    losses=[c for c in predictions if c.endswith(('_qlike','_brier'))]
    byyear=predictions.assign(year=predictions.date.dt.year).groupby(['variant','horizon','year'])[losses].agg(['mean','count'])
    byyear.to_csv(run.path/'scores_by_year.csv')
    loo=[]
    for (variant,h),g in predictions.groupby(['variant','horizon']):
        for year in sorted(g.date.dt.year.unique()):
            a=g[g.date.dt.year.ne(year)]
            loo.append(dict(variant=variant,horizon=h,excluded_year=int(year),delta_qlike=float(a.delta_qlike.mean()),delta_brier=float(a.delta_brier.mean())))
    pd.DataFrame(loo).to_csv(run.path/'leave_one_year_out.csv',index=False)
    return scores


def warning_audit(predictions, controls, schedule, run):
    f=predictions[predictions.variant.eq('reference') & predictions.horizon.eq(21)].set_index('date').reindex(schedule.index)
    hi=pd.Series(np.nan,index=schedule.index);lo=hi.copy();thresholds={};rows=[]
    for fit_id,g in f.dropna(subset=['fit_id']).groupby('fit_id',sort=False):
        start=g.index[0];cutoff=schedule.loc[start,'open']
        tr=controls.loc[controls.index<start,'rv21'].dropna()
        hi.loc[g.index]=tr.quantile(.8);lo.loc[g.index]=tr.quantile(.6)
        earlier=f[(f.index<start)&f.target_mature_at.lt(cutoff)&f.eligible.eq(True)]
        for quantile in [.5,.6,.7,.8,.9]:
            for method in ['hmm','baseline','rv21']:
                values=controls.loc[earlier.index,'rv21'] if method=='rv21' else earlier[f'{method}_event']
                threshold=float(values.quantile(quantile)) if values.notna().sum()>=126 else np.nan
                thresholds[(fit_id,method,quantile)]=threshold
                rows.append(dict(fit_id=fit_id,method=method,quantile=quantile,threshold=threshold,prior_oos_rows=int(values.notna().sum()),cutoff=cutoff))
    pd.DataFrame(rows).to_csv(run.path/'warning_thresholds.csv',index=False)
    events=C['sustained_risk_events'](variance=controls.rv21,high=hi,low=lo)
    for col in ['onset','confirmation','end']:events[f'{col}_date']=schedule.index[events[col].astype(int)]
    events.to_csv(run.path/'risk_events.csv',index=False)
    summaries=[];ledgers=[];matches=[]
    common=f[['hmm_event','baseline_event']].notna().all(1)&f.observation_complete.eq(True)&controls.rv21.notna()
    # Availability cannot depend on future outcome completeness; warning is live.
    for quantile in [.5,.6,.7,.8,.9]:
        methods={}
        avail=common.copy()
        for method in ['hmm','baseline','rv21']:
            thr=pd.Series([thresholds.get((fit_id,method,quantile),np.nan) for fit_id in f.fit_id],index=f.index)
            value=controls.rv21 if method=='rv21' else f[f'{method}_event']
            known=value.notna()&thr.notna();avail &=known
            methods[method]=(value>thr,known)
        # Same eligible history for all warning comparisons including fixed MA rules.
        for method in ['below200','ma50_below200']:methods[method]=(controls[method].fillna(False),controls.trend50_200.notna())
        for method,(cond,known) in methods.items():
            available=avail & known
            for confirmation in ([3,1] if method in ['below200','ma50_below200'] else [3]):
                w=resolve_component('confirmed_warnings','1.0.0',{'confirmations':confirmation})(condition=cond,available=available)
                w.index=f.index
                matched,unmatched=C['match_risk_events'](events=events,warnings=w,available=available)
                matched['method']=method;matched['quantile']=quantile;matched['confirmations']=confirmation
                matches.append(matched)
                entry_pos=np.flatnonzero(w.entry);exit_pos=np.flatnonzero(w.exit)
                duration=[];reversal=[]
                for i in entry_pos:
                    e=exit_pos[exit_pos>i]
                    if len(e) and available.iloc[i:e[0]+1].all():
                        duration.append(int(e[0]-i));following=entry_pos[entry_pos>e[0]]
                        reversal.append(bool(len(following) and following[0]-e[0]<=10))
                usable_events=matched[~matched.censored & ~matched.threshold_only]
                hit=usable_events[usable_events.matched]
                years=available.sum()/252
                boundary=f.fit_id.ne(f.fit_id.shift())
                recent_boundary=boundary.rolling(3,min_periods=1).max().astype(bool)
                rec=dict(method=method,quantile=quantile,confirmations=confirmation,known_days=int(available.sum()),events=len(usable_events),matched=len(hit),
                    recall=float(len(hit)/len(usable_events)) if len(usable_events) else None,
                    unmatched_alarms=len(unmatched),unmatched_per_year=float(len(unmatched)/years) if years else None,
                    median_lag=float(hit.lag.median()) if len(hit) else None,
                    lag_q25=float(hit.lag.quantile(.25)) if len(hit) else None,lag_q75=float(hit.lag.quantile(.75)) if len(hit) else None,
                    confirmation_median_lag=float(hit.confirmation_lag.median()) if len(hit) else None,
                    occupancy=float(w.loc[available,'active'].mean()) if available.any() else None,
                    entries=int((w.entry&available).sum()),median_duration=float(np.median(duration)) if duration else None,
                    short_spell_fraction=float(np.mean(np.asarray(duration)<=5)) if duration else None,
                    reversal_10_fraction=float(np.mean(reversal)) if reversal else None,
                    refit_adjacent_entries=int((w.entry & recent_boundary).sum()),
                    already_active_events=int(usable_events.already_active.sum()))
                summaries.append(rec)
                w['method']=method;w['quantile']=quantile;w['confirmations']=confirmation;w['available']=available
                w['fit_id']=f.fit_id;ledgers.append(w.reset_index(names='date'))
    pd.DataFrame(summaries).to_csv(run.path/'warning_summary.csv',index=False)
    pd.concat(matches,ignore_index=True).to_csv(run.path/'event_matches.csv',index=False)
    pd.concat(ledgers,ignore_index=True).to_parquet(run.path/'warning_ledger.parquet',index=False)
    return pd.DataFrame(summaries),events


def supporting_inputs(predictions, versions, schedule, run):
    """Descriptive update-native outcomes; no daily carried macro innovations."""
    ref=predictions[predictions.variant.eq('reference')&predictions.horizon.eq(21)].set_index('date')
    # Past-only OOS score quantile, fixed within a refit, not full-sample sorting.
    threshold=pd.Series(np.nan,index=ref.index)
    for fit_id,g in ref.groupby('fit_id',sort=False):
        past=ref.loc[ref.index<g.index[0],'risk_score'].dropna()
        if len(past)>=126:threshold.loc[g.index]=past.quantile(.8)
    rows=[];detail=[]
    latest={key:source_prices(versions,schedule,key) for key in versions.series_id.unique()}
    # Ratio observations require both native component prices on the same date.
    for name,a,b in [('XLY_XLP','XLY.close','XLP.close'),('HG_GC','HG.close','GC.close')]:
        f=latest[a][['value']].join(latest[b][['value']],lsuffix='_a',rsuffix='_b',how='outer')
        f['value']=f.value_a/f.value_b;latest[name]=f
    for key,source in latest.items():
        use=source.value
        macro=key.startswith('US.') or key=='VIX.close'
        multiplier=100 if key.startswith('US.') else 1
        # Include all actual release observations, even unchanged levels; do not invent business-day updates.
        for h in HORIZONS:
            for date,row in ref.iterrows():
                pos=schedule.index.get_indexer([date])[0]
                if pos+h>=len(schedule):continue
                end=schedule.index[pos+h]
                if not np.isfinite(threshold.loc[date]):continue
                before=use.loc[:date]
                future=use.loc[(use.index>date)&(use.index<=end)]
                if before.empty or len(future)<2 or future.isna().any() or pd.isna(before.iloc[-1]):continue
                path=pd.concat([before.iloc[-1:],future])
                changes=path.diff().dropna()*multiplier if macro else np.log(path.where(path>0)).diff().dropna()
                if len(changes)<2 or not np.isfinite(changes).all():continue
                # per-native-update second moment; not mislabeled annualized macro volatility.
                detail.append(dict(date=date,series=key,horizon=h,high_risk=bool(row.risk_score>threshold.loc[date]),
                    update_count=len(changes),second_moment=float(np.mean(np.square(changes))),
                    change=float(changes.sum()),unit='bp per native update' if key.startswith('US.') else 'VIX points per native update' if key=='VIX.close' else 'log price per native observation'))
    df=pd.DataFrame(detail);df.to_parquet(run.path/'supporting_input_targets.parquet',index=False)
    if len(df):df.groupby(['series','horizon','high_risk','unit']).agg(n=('second_moment','size'),mean_second_moment=('second_moment','mean'),mean_change=('change','mean'),mean_updates=('update_count','mean')).to_csv(run.path/'supporting_input_separation.csv')


def execute(seed_robustness=True):
    pd.options.mode.string_storage='python'
    x,schedule,versions,spx,levels,controls,targets=prepare_inputs()
    fits=json.loads((SOURCE/'fitted_models.json').read_text())
    files=[Path(__file__),HERE/'study_plan.yaml',HERE/'execution_plan.yaml',HERE/'FRAMEWORK.md',HERE/'data_requirements.yaml',
           HERE/'execution_data_catalog.csv',HERE/'execution_gap_assessment.json',ROOT/'research/components.yaml',
           ROOT/'src/research_library/risk_validation.py',ROOT/'src/research_library/hmm.py',ROOT/'src/research_library/validation.py',
           ROOT/'research/hmm_market_timing/run.py',ROOT/'tests/test_hmm_risk_validation.py']
    config=dict(study_id='hmm_input_risk_validation_v1',source=str(SOURCE.relative_to(ROOT)),horizons=HORIZONS,
        seed_robustness=seed_robustness,components=[v.provenance() for v in C.values()],
        source_sha256={str(p.relative_to(ROOT)):sha(p) for p in files},
        dependencies={p:version(p) for p in ['numpy','pandas','scipy','scikit-learn','hmmlearn','pyarrow']},
        protocol=yaml.safe_load((HERE/'study_plan.yaml').read_text()),execution=yaml.safe_load((HERE/'execution_plan.yaml').read_text()))
    inputs={'original_artifact_manifest':sha(SOURCE/'artifact_hashes.json'),'features':frame_hash(x),'versions':frame_hash(versions),'calendar':frame_hash(schedule)}
    run=FrozenRun.create(HERE/'experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'),config,inputs)
    for p in files:
        dest=run.path/'source'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    for h,f in targets.items():f.to_parquet(run.path/f'targets_{h}.parquet')
    controls.to_parquet(run.path/'matched_controls.parquet')
    # Source-level quality review: retain suspect rows, never hide them or fill targets.
    audit=versions.groupby(['series_id','dq_status'],dropna=False).size().rename('n').reset_index();audit.to_csv(run.path/'source_quality.csv',index=False)
    source_audit=[]
    for key,g in versions.groupby('series_id'):
        a=source_prices(versions,schedule,key)
        source_audit.append(dict(series=key,first=str(a.index.min()),last=str(a.index.max()),missing_values=int(a.value.isna().sum()),
            duplicate_versions=len(g)-len(a),reconstructed=int(g.reconstructed.sum()),pit_reliable=int(g.pit_reliable.sum()),
            decision='Reuse exact accepted original versions; null outcomes excluded, suspect retained and disclosed; no new collection.'))
    pd.DataFrame(source_audit).to_csv(run.path/'input_review.csv',index=False)
    source_forecast=pd.read_parquet(SOURCE/'forecasts.parquet');source_forecast=source_forecast[source_forecast.horizon.eq(1)].set_index('date')
    all_predictions=[];fit_diags=[];failures=[];max_replay=0.
    variants=[('reference',None)]+([(f'seed_{seed}',seed) for seed in [7,19,43]] if seed_robustness else [])
    print('Frozen run:',run.path,flush=True)
    with threadpool_limits(limits=1):
        for tag,seed in variants:
            for record in fits:
                train=x.loc[:record['training_end']];test=x.loc[record['evaluation_start']:record['evaluation_end']]
                cutoff=schedule.loc[test.index[0],'open']
                try:p,metadata=params_for_fit(record,train,seed)
                except RuntimeError as error:
                    if seed is None:raise
                    failures.append(dict(variant=tag,fit_id=record['fit_id'],reason=str(error)));continue
                out,artifact=calibrate_fold(train,test,p,controls,targets,cutoff,record['fit_id'],run,tag)
                if seed is None:
                    qt,_=filtered(train,p);qv,_=filtered(test,p,qt[-1])
                    expected=source_forecast.loc[test.index,[f'filtered_state_{i}' for i in range(5)]].to_numpy()
                    delta=float(np.max(np.abs(qv-expected)));max_replay=max(max_replay,delta)
                    assert delta<1e-10,'Saved filter replay mismatch'
                # State spell summaries are fit-local, immune to cross-fit ID permutations.
                q=np.load(run.path/f'{tag}_{record["fit_id"]}_posterior.npz')['test'];state=q.argmax(1)
                starts=np.flatnonzero(np.r_[True,state[1:]!=state[:-1]])
                durations=np.diff(np.r_[starts,len(state)])
                fit_diags.append(dict(variant=tag,fit_id=record['fit_id'],seed=metadata['seed'],train_rows=len(train),complete_train=int(train.notna().all(1).sum()),
                    low_occupancy_states=sum(artifact['mapping']['low_occupancy']),mean_entropy=float(out.probability_entropy.mean()),
                    fit_local_state_spells=len(durations),median_state_spell=float(np.median(durations)),boundary_spells_censored=True,
                    transition_diagonal=p['transmat'].diagonal().tolist(),seed_fit_diagnostics=metadata['diagnostics']))
                all_predictions.append(out)
                print(tag,record['fit_id'],'mature training:',artifact['models'][0]['training_rows'],flush=True)
    predictions=add_losses(pd.concat(all_predictions,ignore_index=True),schedule)
    predictions.to_parquet(run.path/'predictions.parquet',index=False)
    pd.DataFrame(fit_diags).to_json(run.path/'fit_diagnostics.json',orient='records',indent=2)
    json_file(run.path/'seed_fit_failures.json',failures)
    scores=summarize(predictions,run,schedule.index)
    warning_summary,events=warning_audit(predictions,controls,schedule,run)
    supporting_inputs(predictions,versions,schedule,run)
    ref=scores[scores.variant.eq('reference')&scores.horizon.eq(21)&scores.block.eq(63)]
    passed=bool(len(ref)==2 and (ref.high_adjusted<0).all())
    validation=dict(source_hashes_verified=True,saved_filter_max_absolute_error=max_replay,primary_co_losses_passed=passed,
        causal_controls_verified=True,target_maturity_strict=True,seed_failed_refits=len(failures),
        forecast_rows=len(predictions),primary_eligible=int((predictions.variant.eq('reference')&predictions.horizon.eq(21)&predictions.eligible).sum()),
        risk_events=len(events),status='exploratory_not_approved',portfolio_tested=False,
        prospective_tested=False,remaining_limitations=['Restated source prices and reconstructed availability','Original missing raw archives','Suspect source observations retained','Event proxy uses rolling volatility','Warning early sample unavailable','Other-input separation descriptive; no bond-return inference','Bootstrap conditions on fitted predictions'])
    json_file(run.path/'validation.json',validation)
    write_report(run,scores,warning_summary,validation,predictions)
    run.verify({},inputs)
    assert all(sha(ROOT/name)==digest for name,digest in config['source_sha256'].items())
    json_file(run.path/'artifact_hashes.json',{str(p.relative_to(run.path)):sha(p) for p in run.path.rglob('*') if p.is_file()})
    print(ref.to_string(index=False),flush=True);print('Completed:',run.path,flush=True)
    return run.path


def write_report(run,scores,warnings_,validation,predictions):
    lines=['# HMM input-market risk validation','','Exploratory historical study; no portfolio trades or research approval.','',
        'The primary comparison uses exactly the same ten detector features, source assets, lookbacks, before-open availability and five SPX risk/trend controls. Only canonical causal HMM probabilities are added.','',
        '## Primary one-month forecast result','','Lower loss is better. Differences are HMM-augmented minus all-input baseline; negative favors HMM. Adjusted intervals are 97.5% percentile paired block intervals (two co-primary tests), 6,000 draws, block 63.','',
        '| Loss | Origins | Baseline | HMM augmented | Difference | Adjusted interval |','|---|---:|---:|---:|---:|---|']
    for r in scores[scores.variant.eq('reference')&scores.horizon.eq(21)&scores.block.eq(63)].itertuples():
        lines.append(f'| {r.loss} | {r.n} | {r.baseline:.5f} | {r.hmm:.5f} | {r.difference:+.5f} | [{r.low_adjusted:+.5f}, {r.high_adjusted:+.5f}] |')
    lines+=['','Joint primary criterion: **'+('passed in this exploratory sample' if validation['primary_co_losses_passed'] else 'not passed; incremental forward-risk capability is not demonstrated jointly')+'**. This does not establish economic usefulness or prospective reliability.','','## One-week supporting comparison','','| Loss | Baseline | HMM augmented | Difference |','|---|---:|---:|---:|']
    for r in scores[scores.variant.eq('reference')&scores.horizon.eq(5)&scores.block.eq(63)].itertuples():lines.append(f'| {r.loss} | {r.baseline:.5f} | {r.hmm:.5f} | {r.difference:+.5f} |')
    lines+=['','## Warning recognition at the predeclared 80th-percentile threshold','','Thresholds use prior genuinely OOS mature forecasts, minimum 126 rows; early periods unavailable. Event onset requires five sustained high-volatility observations, with first crossing retained retrospectively. Signals require three observations and never backdate. Threshold quantiles do not guarantee equal realized alarm occupancy; inspect all five trade-off points in warning_summary.csv before claiming timing superiority.','','| Warning | Eligible events | Matched | Missed | Median lag, days | Alarm occupancy | Unmatched alarms/year |','|---|---:|---:|---:|---:|---:|---:|']
    for r in warnings_[warnings_['quantile'].eq(.8)&warnings_.confirmations.eq(3)].itertuples():
        lag='n/a' if pd.isna(r.median_lag) else f'{r.median_lag:.1f}'
        lines.append(f'| {r.method} | {r.events} | {r.matched} | {r.events-r.matched} | {lag} | {r.occupancy:.1%} | {r.unmatched_per_year:.2f} |')
    lines+=['','Negative lag denotes advance warning. Counts are small; medians omit missed events and must be read together with recall. The event definition favors rolling-volatility comparators. Refit-adjacent entries are flagged, not automatically attributed to genuine market shifts. No statistical timing-superiority claim is made from these point estimates.','','## Integrity and robustness','',
        f'- Original filtered probabilities replayed with maximum absolute error {validation["saved_filter_max_absolute_error"]:.3g}.',
        '- State ordering uses mature training risk, deterministic emission-based ties and exact-tie pooling. Runtime permutation checks passed.',
        '- Complete target windows and strictly mature training outcomes enforced. No target price filling; matched before-open SPX controls verified.',
        f'- Seed robustness failed refits: {validation["seed_failed_refits"]}. All attempted seeds and failures retained; no performance-based selection.',
        '- paired_scores.csv includes one-week results, all retained seed variants, and block lengths 21/63/126. scores_by_year.csv and leave_one_year_out.csv retain period concentration checks.',
        '- Calibration bins, per-origin losses, separate fitted risk-calibration artifacts, event matches, warning ledgers and source/target exclusions remain in this experiment.',
        '- supporting_input_separation.csv covers original price/rate/spread inputs using native observations and appropriate units. It is descriptive, not another set of primary significance tests.',
        '', '## Limits and next decision','',
        'Historical periods have already been inspected in earlier studies; these results are exploratory OOS, not an untouched confirmatory test. Restated prices, reconstructed release clocks, missing original raw archives, source suspect flags, limited crises and overlapping targets constrain conclusions. Intervals condition on fitted predictions; they do not include full re-estimation uncertainty.',
        '', 'A result against the matched feature baseline tests the incremental representation in this HMM, not superiority over every non-HMM sequential model. No allocation alpha, bond diversification result or trading-cost improvement is established. Keep the later same-market exposure/cost test separate. The earlier 2/3-state model grid is not reoptimized here.',
        '', 'Reproduce: `PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.risk_filter_validation.run`', '', 'Source experiment: '+str(SOURCE.relative_to(ROOT)), 'Run: '+str(run.path.relative_to(ROOT))]
    (run.path/'RESULTS.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--reference-only',action='store_true')
    execute(seed_robustness=not parser.parse_args().reference_only)
