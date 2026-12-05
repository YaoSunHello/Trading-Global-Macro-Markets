"""Three-state HMM versus current-volatility persistence; no collection."""
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
import json
import shutil
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
import yaml

from research.hmm_market_timing.run import ROOT, CONFIG, _fit, sha
from research.hmm_market_timing.diagnostics import validate_source
from research.hmm_market_timing.risk_filter_validation.run import source_prices
from research.market_regime.marketregime import native_events
from research.market_regime.data import align_events
from research.market_regime.spec import FEATURES, DetectorSpec
from research_library import resolve_component
from research_library.risk_validation import state_risk_score
from signal_backtest.provenance import FrozenRun, frame_hash

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'experiments/20261204T105839062209Z'
FIT_CONFIG={**CONFIG,'states':3,'horizons':[21]}


def prepare():
    """Reuse feature calculation, now aligned strictly to close plus one minute."""
    validate_source(SOURCE)
    schedule=pd.read_parquet(SOURCE/'schedule.parquet')
    versions=pd.read_parquet(SOURCE/'versions.parquet')
    clock=schedule.copy()
    clock['open']=(pd.to_datetime(schedule['close'],utc=True)+pd.Timedelta(minutes=1)).astype('datetime64[ns, UTC]')
    clock.attrs['age_calendar']=schedule.index
    raw=pd.DataFrame(index=schedule.index,columns=list(FEATURES),dtype=float)
    status=raw.astype(object);audit=[]
    for name,legs in FEATURES.items():
        events=native_events(versions,name,legs,DetectorSpec())
        aligned=align_events(events,clock)
        raw[name]=aligned.value
        status[name]=aligned.input_status
        aligned['feature']=name;audit.append(aligned.reset_index())
        known=aligned.usable_ts.notna()
        assert (aligned.loc[known,'usable_ts']<aligned.loc[known,'decision_ts']).all()
        print('Prepared',name,flush=True)
    clean,carried=resolve_component('bounded_feature_carry','1.0.0')(frame=raw,eligible=status.eq('explicit_missing'))
    risk=prepare_risk_inputs(versions,schedule,clock)
    return dict(schedule=schedule,clock=clock,versions=versions,raw=raw,features=clean,
                carried=carried,status=status,audit=pd.concat(audit,ignore_index=True),**risk)


def prepare_risk_inputs(versions,schedule,clock):
    """Original SPX target and persistence construction, shared by input variants."""
    spx=source_prices(versions,schedule,'SPX.close')
    prices=spx.value.reindex(schedule.index)
    daily=np.log(prices).diff()
    current=daily.pow(2).rolling(21,min_periods=21).sum()*252/21
    target=resolve_component('forward_risk_targets','1.0.0')(levels=prices)
    accepted=pd.to_datetime(spx.usable_ts.reindex(schedule.index),utc=True)
    maturity=pd.concat([accepted.rename('original_usable'),clock.open.rename('native_close_final')],axis=1).max(axis=1)
    maturity=maturity.where(prices.notna())
    target['mature_at']=pd.to_datetime([
        maturity.iloc[i:i+22].max() if len(maturity.iloc[i:i+22])==22 and maturity.iloc[i:i+22].notna().all() else pd.NaT
        for i in range(len(prices))],utc=True)
    return dict(prices=prices,current=current,target=target)


def filtered(frame, scaler_mean, scaler_scale, params, prior=None):
    return resolve_component('causal_hmm_filter','1.0.0')(
        values=(frame.to_numpy()-scaler_mean)/scaler_scale,prior=prior,**params)[0]


def map_future_risk(train, posterior, target, cutoff, params, scaler_mean, scaler_scale):
    """Only outcomes completely known by cutoff may interpret current-fit states."""
    y=target.reindex(train.index)
    known=train.notna().all(axis=1)&y.complete&y.mature_at.lt(cutoff)
    if known.sum()<100:raise RuntimeError('Too few complete mature training targets')
    mapping=resolve_component('canonical_risk_states','1.0.0')(
        posterior=posterior[known],targets=y.loc[known,'variance'],
        means=params['means']*scaler_scale+scaler_mean,
        variances=params['variances']*scaler_scale**2)
    assert y.loc[known,'mature_at'].max()<cutoff
    return mapping,known


def forecast(prepared, run, fit_config=None, first_evaluation=None):
    fit_config=FIT_CONFIG if fit_config is None else fit_config
    x=prepared['features'];target=prepared['target'];clock=prepared['clock']
    eligible=np.flatnonzero((x.notna().all(axis=1).cumsum()>=1260).to_numpy())
    if not len(eligible):raise RuntimeError('Insufficient initial training history')
    first=int(eligible[0])+1
    if first_evaluation is not None:first=max(first,int(x.index.searchsorted(pd.Timestamp(first_evaluation))))
    table=pd.DataFrame(index=x.index[first:])
    table['decision_ts']=clock.open.reindex(table.index)
    table['current_variance']=prepared['current'].reindex(table.index)
    table['actual_variance']=target.variance.reindex(table.index)
    table['target_end']=target.target_end.reindex(table.index)
    table['hmm_variance']=np.nan;table['fit_id']=''
    records=[];failures=[]
    for n,split in enumerate(range(first,len(x),63)):
        train=x.iloc[:split];test=x.iloc[split:split+63];cutoff=clock.open.iloc[split]
        fit_id=f'fit-{n:03d}';table.loc[test.index,'fit_id']=fit_id
        try:scaler,model,seed,diagnostics,lengths=_fit(train,fit_config)
        except RuntimeError as error:
            failures.append(dict(fit_id=fit_id,reason=str(error)));continue
        params=dict(startprob=model.startprob_,transmat=model.transmat_,means=model.means_,
                    variances=np.diagonal(model.covars_,axis1=1,axis2=2))
        qtrain=filtered(train,scaler.mean_,scaler.scale_,params)
        mapping,known=map_future_risk(train,qtrain,target,cutoff,params,scaler.mean_,scaler.scale_)
        qtest=filtered(test,scaler.mean_,scaler.scale_,params,prior=qtrain[-1])
        # Check the forecast does not depend on the arbitrary ordering of states.
        perm=np.array([2,0,1]);p2=dict(startprob=params['startprob'][perm],
            transmat=params['transmat'][np.ix_(perm,perm)],means=params['means'][perm],variances=params['variances'][perm])
        m2,_=map_future_risk(train,qtrain[:,perm],target,cutoff,p2,scaler.mean_,scaler.scale_)
        predicted=state_risk_score(qtest,mapping)
        assert np.allclose(predicted,state_risk_score(qtest[:,perm],m2),atol=1e-12)
        table.loc[test.index,'hmm_variance']=predicted
        for k in range(3):table.loc[test.index,f'probability_state_{k}']=qtest[:,k]
        record=dict(fit_id=fit_id,seed=seed,diagnostics=diagnostics,training_start=str(train.index[0]),
            training_end=str(train.index[-1]),training_hash=frame_hash(train),feature_order=list(x.columns),
            cutoff=str(cutoff),mature_training_rows=int(known.sum()),latest_target_maturity=str(target.reindex(train.index).loc[known,'mature_at'].max()),
            state_risk=mapping,sequence_lengths=lengths,evaluation_start=str(test.index[0]),evaluation_end=str(test.index[-1]))
        run.write_json(fit_id,record);records.append(record)
        np.savez_compressed(run.path/f'{fit_id}.npz',**params,scaler_mean=scaler.mean_,scaler_scale=scaler.scale_,
                            state_risk=np.asarray(mapping['risk']),train_probabilities=qtrain,test_probabilities=qtest,
                            feature_order=np.array(x.columns,dtype='U'))
        print(fit_id,train.index[-1].date(),'seed',seed,'mature targets',int(known.sum()),flush=True)
    table['features_complete']=x.reindex(table.index).notna().all(axis=1)
    valid=table[['current_variance','actual_variance','hmm_variance']].notna().all(axis=1)&table.features_complete
    table['eligible']=valid
    table['loss_hmm']=np.nan;table['loss_persistence']=np.nan
    for name,col in [('hmm','hmm_variance'),('persistence','current_variance')]:
        loss=resolve_component('forecast_losses','1.0.0')(
            y=table.loc[valid,'actual_variance'],variance=table.loc[valid,col],
            event=np.zeros(valid.sum()),probability=np.zeros(valid.sum()))['qlike']
        table.loc[valid,f'loss_{name}']=loss
    table['difference']=table.loss_hmm-table.loss_persistence
    for name,col in [('current','current_variance'),('actual','actual_variance'),('hmm','hmm_variance')]:
        table[f'{name}_volatility']=np.sqrt(table[col])
    for name in ['actual','hmm']:
        ratio=table[f'{name}_volatility']/table.current_volatility
        table[f'{name}_change']=np.select([ratio>1.2,ratio<.8,ratio.notna()],['increase','decrease','stable'],default='unavailable')
    return table,records,failures


def significance(table):
    rows=[]
    for block in [63,21,126]:
        result=resolve_component('paired_forecast_loss_test','1.0.0',{'block_length':block})(differences=table.difference.to_numpy())
        rows.append(result)
    return pd.DataFrame(rows)


def execute(prepared=None):
    pd.options.mode.string_storage='python'
    source_hash=sha(SOURCE/'artifact_hashes.json')
    data=prepare() if prepared is None else prepared
    files=[Path(__file__),HERE/'study_plan.yaml',HERE/'execution_plan.yaml',HERE/'data_requirements.yaml',
        HERE/'execution_data_catalog.csv',HERE/'execution_gap_assessment.json',
        ROOT/'research/components.yaml',ROOT/'src/research_library/hmm.py',ROOT/'src/research_library/risk_validation.py',ROOT/'src/research_library/validation.py',
        ROOT/'research/hmm_market_timing/run.py',ROOT/'research/market_regime/data.py',ROOT/'research/market_regime/marketregime.py',ROOT/'research/market_regime/spec.py']
    config=dict(study_id='hmm_3state_volatility_persistence_v1',model=FIT_CONFIG,
        protocol=yaml.safe_load((HERE/'study_plan.yaml').read_text()),execution=yaml.safe_load((HERE/'execution_plan.yaml').read_text()),
        source_sha256={str(p.relative_to(ROOT)):sha(p) for p in files},
        components=[resolve_component(name,'1.0.0').provenance() for name in ['causal_hmm_filter','canonical_risk_states','paired_forecast_loss_test','forward_risk_targets']],
        dependencies={p:version(p) for p in ['numpy','pandas','scipy','hmmlearn','scikit-learn','pyarrow']})
    identities=dict(original_manifest=source_hash,features=frame_hash(data['features']),calendar=frame_hash(data['schedule']),versions=frame_hash(data['versions']))
    run=FrozenRun.create(HERE/'experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'),config,identities)
    for p in files:
        dest=run.path/'source'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    for key in ['features','raw','carried','status','audit','target','clock']:
        f=data[key].copy();f.attrs={};f.to_parquet(run.path/f'{key}.parquet')
    pd.DataFrame({'price':data['prices'],'current_variance':data['current']}).to_parquet(run.path/'prices.parquet')
    data['versions'].groupby(['series_id','dq_status'],dropna=False).size().rename('n').to_csv(run.path/'source_quality.csv')
    with threadpool_limits(limits=1):table,records,failures=forecast(data,run)
    table.to_parquet(run.path/'predictions.parquet');table.to_csv(run.path/'predictions.csv')
    stats=significance(table);stats.to_csv(run.path/'significance.csv',index=False)
    valid=table[table.eligible]
    valid.groupby(valid.index.year)[['loss_hmm','loss_persistence','difference']].agg(['mean','count']).to_csv(run.path/'scores_by_year.csv')
    pd.crosstab(valid.actual_change,valid.hmm_change).to_csv(run.path/'change_labels.csv')
    floors=dict(actual=int((valid.actual_variance<1e-12).sum()),hmm=int((valid.hmm_variance<1e-12).sum()),persistence=int((valid.current_variance<1e-12).sum()))
    run.write_json('validation',dict(fits=len(records),failed_fits=failures,eligible=len(valid),calendar_rows=len(table),
        filled_feature_cells=int(data['carried'].sum().sum()),excluded_rows=int((~table.eligible).sum()),numerical_floors=floors,
        first_forecast=str(valid.index.min()),last_forecast=str(valid.index.max()),last_target_end=str(valid.target_end.max()),
        state_permutation_checks=True,strict_target_maturity=True,features_available_before_decision=True,
        result='exploratory',limitations=['Reconstructed availability and restated prices','Suspect source observations retained','Historical periods previously examined','Original conservative feature release lags retained']))
    main=stats[stats.block_length.eq(63)].iloc[0]
    lines=['# Three-state HMM volatility forecast','',f'Forecasts: {len(valid):,}. Target: next 21 trading days.','',
        '| Method | Average QLIKE loss |','|---|---:|',f'| Current volatility persists | {valid.loss_persistence.mean():.5f} |',f'| Three-state HMM | {valid.loss_hmm.mean():.5f} |','',
        f'Mean difference (HMM minus persistence): {main.mean_difference:+.5f}.',f'One-sided 95% upper bound: {main.upper_bound:+.5f}.',f'Approximate paired-block bootstrap p-value: {main.p_value:.4f}.','',
        ('H0 rejected: HMM has lower average forecasting loss in this exploratory sample.' if main.reject_h0 else 'H0 not rejected: lower average forecasting loss has not been established.'),'',
        'Primary block length: 63 trading days; 6,000 draws. See significance.csv for the fixed 21/126-day sensitivity checks.',
        '', 'Forecasts are produced after close plus one minute; features preserve their original release lags. Current volatility includes the final observed close. Future targets use complete actual price windows.',
        '', 'Source: retained Yahoo/FRED history. Restated data and reconstructed availability remain limitations.']
    (run.path/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    run.verify({},identities);assert all(sha(ROOT/name)==h for name,h in config['source_sha256'].items())
    run.write_json('artifact_hashes',{str(p.relative_to(run.path)):sha(p) for p in run.path.rglob('*') if p.is_file()})
    print('\n'.join(lines),flush=True);print(run.path,flush=True)
    return run.path


if __name__=='__main__':execute()
