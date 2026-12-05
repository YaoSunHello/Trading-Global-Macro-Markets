"""Matched probability baselines, retrospective timing, and a fixed HMM grid."""
from __future__ import annotations
from datetime import datetime,timezone
from importlib.metadata import version
from pathlib import Path
import json

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
import yaml

from research.hmm_market_timing.run import STUDY,ROOT,CONFIG,_fit,sha
from research.hmm_market_timing.horizon_comparison import SOURCE as HMM_SOURCE
from research.hmm_market_timing.portfolio_v2 import metrics
from research_library import resolve_component
from research_library.hmm import forecast_probabilities
from signal_backtest.provenance import FrozenRun,frame_hash

V2=STUDY/'v2_experiments/20261204T120144593139Z'
HORIZON=STUDY/'horizon_experiments/20261204T112019769699Z'
REGIMES=list(CONFIG['labels'])
DEFENSIVE=['STAGFLATION','EARLY_RECESSION','LATE_RECESSION']
GRID=[(756,2),(756,3),(2520,2),(2520,3)]


def validate_source(folder):
    m=json.loads((folder/'artifact_hashes.json').read_text())
    for name,digest in m.items():
        if sha(folder/name)!=digest:raise RuntimeError(f'Changed retained input {folder/name}')


def targets_from_probabilities(probabilities,sleeves,columns):
    """Identical v2 sleeve weights/core; replace only the probability vector."""
    out=pd.DataFrame(0.,index=pd.DatetimeIndex(probabilities.date),columns=columns)
    lookup={key:f.set_index('regime').loc[REGIMES] for key,f in sleeves.groupby('fit_id')}
    for row in probabilities.itertuples():
        if not row.observation_complete:
            out.loc[row.date]=np.nan;continue
        w=lookup[row.fit_id]
        assets=[c for c in columns if c!='SPY']
        vector=np.array([getattr(row,'p_'+name) for name in REGIMES])
        out.loc[row.date,assets]=.5*(vector@w[assets].to_numpy())
        out.loc[row.date,'SPY']+=.5
    return out.dropna()


def rolling_probabilities(features,labels,fits,window,states,run):
    """Reuse fitting/filter contracts; train only the requested trailing window."""
    name=f'{window//252}y_{states}states'
    rows=[];records=[]
    first_complete=features.dropna().index[0]
    component=resolve_component('causal_hmm_filter','1.0.0')
    config={**CONFIG,'states':states,'n_iter':1000}
    for fit in fits:
        cutoff=pd.Timestamp(fit['training_end'])
        if cutoff>=features.index[-1]:continue
        train=features.loc[:cutoff].iloc[-window:]
        test=features.loc[fit['evaluation_start']:fit['evaluation_end']]
        if test.empty:continue
        assert train.index[-1]<test.index[0]
        scaler,model,seed,diagnostics,lengths=_fit(train,config)
        var=np.diagonal(model.covars_,axis1=1,axis2=2)
        params=dict(startprob=model.startprob_,transmat=model.transmat_,means=model.means_,variances=var)
        tx=(train.to_numpy()-scaler.mean_)/scaler.scale_
        filtered,_=component(values=tx,**params)
        y=labels.reindex(train.index)
        known=y.isin(REGIMES).to_numpy()&train.notna().all(axis=1).to_numpy()
        onehot=np.column_stack([y.eq(label).to_numpy() for label in REGIMES]).astype(float)
        counts=filtered[known].T@onehot[known]+1.
        label_map=counts/counts.sum(axis=1,keepdims=True)
        vx=(test.to_numpy()-scaler.mean_)/scaler.scale_
        post,_=component(values=vx,prior=filtered[-1],**params)
        forecast=forecast_probabilities(post,model.transmat_,21)@label_map
        model_path=run.path/f'{name}-{fit["fit_id"]}.npz'
        np.savez_compressed(model_path,**params,scaler_mean=scaler.mean_,scaler_scale=scaler.scale_,
                            label_map=label_map,feature_order=np.array(features.columns),labels=np.array(REGIMES))
        record=dict(variant=name,fit_id=fit['fit_id'],artifact=model_path.name,artifact_sha256=sha(model_path),
            training_start=str(train.index[0].date()),training_end=str(train.index[-1].date()),
            first_usable_training_date=str(train.dropna().index[0].date()),training_hash=frame_hash(train),
            training_complete_rows=int(train.notna().all(axis=1).sum()),sequence_lengths=lengths,
            preprocessing_fit_scope='complete_training_rows_only',feature_order=list(features.columns),seed=seed,
            window=window,states=states,diagnostics=diagnostics,
            full_nominal_window_after_feature_inception=bool(len(train)==window and train.index[0]>=first_complete),
            evaluation_start=str(test.index[0].date()),evaluation_end=str(test.index[-1].date()))
        records.append(record)
        for i,day in enumerate(test.index):
            row=dict(date=day,fit_id=fit['fit_id'],observation_complete=bool(test.iloc[i].notna().all()),
                     full_nominal_window=record['full_nominal_window_after_feature_inception'])
            row.update({'p_'+label:float(forecast[i,j]) for j,label in enumerate(REGIMES)})
            rows.append(row)
        print(f'{name} {fit["fit_id"]} train through {cutoff.date()}',flush=True)
    result=pd.DataFrame(rows)
    result.to_parquet(run.path/f'{name}_probabilities.parquet')
    run.write_json(name+'_fitted_models',records)
    return result,records


def ratio_test(curve,baseline,cash,calendar,block=63,confidence=.95):
    dates=curve.index.intersection(baseline.index)
    grid=calendar[(calendar>=dates.min())&(calendar<=dates.max())]
    x=pd.DataFrame({'hmm':curve.net_return.reindex(grid)-cash.reindex(grid),
                    'baseline':baseline.net_return.reindex(grid)-cash.reindex(grid)})
    valid=x.notna().all(axis=1);x.loc[~valid]=np.nan
    component=resolve_component('paired_ratio_bootstrap','1.0.0',dict(block_length=block,draws=6000,seed=20261204,confidence=confidence))
    out=component(values=x.to_numpy())
    adjusted=np.nanquantile(out['difference_draws'],[.0125,.9875],axis=0).T
    grid_adjusted=np.nanquantile(out['difference_draws'],[.0025,.9975],axis=0).T
    rows=[]
    for j,metric in enumerate(['sharpe','sortino']):
        rows.append(dict(metric=metric,n=int(valid.sum()),block_length=block,hmm_ratio=float(out['observed'][0,j]),
            baseline_ratio=float(out['observed'][1,j]),difference=float(out['difference'][j]),
            lower95=float(out['interval'][j,0]),upper95=float(out['interval'][j,1]),
            lower_primary_adjusted=float(adjusted[j,0]),upper_primary_adjusted=float(adjusted[j,1]),
            lower_grid_adjusted=float(grid_adjusted[j,0]),upper_grid_adjusted=float(grid_adjusted[j,1]),
            approximate_centered_p=float(out['centered_two_sided_p'][j]),finite_bootstrap_draws=int(out['finite_draws'][j])))
    return pd.DataFrame(rows)


def persisted_binary(values,dwell=5):
    state=None;pending=None;count=0;out=[]
    for value in values:
        value=bool(value)
        if state is None:state=value
        elif value==state:pending=None;count=0
        else:
            pending,count=(pending,count+1) if pending==value else (value,1)
            if count>=dwell:state=value;pending=None;count=0
        out.append(state)
    return pd.Series(out,index=values.index)


def match_events(pivots,events,state,calendar,directional=True):
    """Retrospective, one-to-one matching; unmatched pivots remain in output."""
    used=set();rows=[]
    for pivot in pivots.itertuples():
        pos=int(calendar.get_indexer([pivot.pivot_date])[0]);desired=pivot.kind=='peak'
        already=bool(state.loc[pivot.pivot_date]==desired) if directional else False
        available=events[~events.index.isin(used)].copy()
        available['lag']=calendar.get_indexer(available.index)-pos
        available=available[available.lag.between(-63,63)]
        if directional:
            available=available[available.state.eq(desired)]
            available=available[available.lag.le(0)] if already else available[available.lag.ge(0)]
            available=available.sort_values('lag',ascending=not already)
        else:available=available.assign(distance=available.lag.abs()).sort_values(['distance','lag'])
        record=dict(kind=pivot.kind,pivot_date=pivot.pivot_date,confirmation_date=pivot.confirmation_date,
                    followup_sessions=len(calendar)-1-pos,right_censored=len(calendar)-1-pos<63,
                    already_in_desired_state=already,matched=False,event_date=pd.NaT,lag=np.nan)
        if len(available):
            selected=available.iloc[0];day=available.index[0];used.add(day)
            record.update(matched=True,event_date=day,lag=int(selected.lag),fit_boundary=bool(selected.get('fit_boundary',False)))
        rows.append(record)
    return pd.DataFrame(rows)


def timing_audit(probabilities,rule,prices,calendar,run):
    f=probabilities.set_index('date').reindex(calendar).ffill()
    combined=f[['p_'+r for r in DEFENSIVE]].sum(axis=1)
    defensive=persisted_binary(combined.ge(.5))
    argmax=f[['p_'+r for r in REGIMES]].idxmax(axis=1).str.removeprefix('p_')
    changes=argmax.ne(argmax.shift());changes.iloc[0]=False
    named_events=pd.DataFrame({'state':argmax,'fit_boundary':f.fit_id.ne(f.fit_id.shift())})[changes]
    event_mask=defensive.ne(defensive.shift());event_mask.iloc[0]=False
    probability_events=pd.DataFrame({'state':defensive,'fit_boundary':f.fit_id.ne(f.fit_id.shift())})[event_mask]
    raw_defensive=combined.ge(.5)
    raw_change=raw_defensive.ne(raw_defensive.shift());raw_change.iloc[0]=False
    raw_events=pd.DataFrame({'state':raw_defensive,'fit_boundary':f.fit_id.ne(f.fit_id.shift())})[raw_change]
    rule_state=rule.reindex(calendar).isin(DEFENSIVE)
    rchange=rule_state.ne(rule_state.shift());rchange.iloc[0]=False
    rule_events=pd.DataFrame({'state':rule_state,'fit_boundary':False},index=calendar)[rchange]
    all_matches=[];all_pivots=[]
    for threshold in [.10,.20]:
        component=resolve_component('retrospective_turning_points','1.0.0',{'reversal':threshold})
        pivots=component(levels=prices.loc[:calendar[-1]].dropna())
        pivots=pivots[pivots.pivot_date.between(calendar[0],calendar[-1])].copy()
        pivots['threshold']=threshold;all_pivots.append(pivots)
        for name,events,state,directional in [('hmm_defensive_probability',probability_events,defensive,True),
                ('hmm_defensive_raw',raw_events,raw_defensive,True),
                ('hmm_named_category',named_events,argmax,False),('rule_defensive_category',rule_events,rule_state,True)]:
            match=match_events(pivots,events,state,calendar,directional)
            match['threshold']=threshold;match['stream']=name;all_matches.append(match)
    matches=pd.concat(all_matches,ignore_index=True);pivots=pd.concat(all_pivots,ignore_index=True)
    summaries=[]
    for (threshold,stream,kind),g in matches.groupby(['threshold','stream','kind']):
        good=g[g.matched.eq(True)]
        summaries.append(dict(threshold=threshold,stream=stream,kind=kind,pivots=len(g),matched=len(good),
            unmatched=int((~g.matched).sum()),unmatched_right_censored=int((~g.matched & g.right_censored).sum()),already_in_desired_state=int(g.already_in_desired_state.sum()),
            mean_signed_lag=good.lag.mean(),median_signed_lag=good.lag.median(),
            minimum_lag=good.lag.min(),maximum_lag=good.lag.max(),late_events=int(good.lag.gt(0).sum()),
            leading_events=int(good.lag.lt(0).sum())))
    for name,events in [('named',named_events),('defensive',probability_events)]:events.to_csv(run.path/f'hmm_{name}_shift_events.csv')
    matches.to_csv(run.path/'timing_matches.csv',index=False);pivots.to_csv(run.path/'price_pivots.csv',index=False)
    pd.DataFrame(summaries).to_csv(run.path/'timing_summary.csv',index=False)
    # Separate the monthly policy calendar from model-response lags.
    valuation=pd.read_csv(V2/'hmm_1m_curve.csv',parse_dates=['date']).date
    formations=pd.DatetimeIndex(valuation.iloc[::21]);delay=[]
    for day in probability_events.index:
        next_idx=formations.searchsorted(day)
        if next_idx>=len(formations):continue
        form=formations[next_idx];ix=pd.DatetimeIndex(valuation).get_indexer([form])[0]
        if ix+1>=len(valuation):continue
        fill=valuation.iloc[ix+1]
        delay.append(dict(shift_date=day,next_formation=form,next_potential_fill=fill,
            formation_lag=int(calendar.get_indexer([form])[0]-calendar.get_indexer([day])[0]),
            potential_fill_lag=int(calendar.get_indexer([fill])[0]-calendar.get_indexer([day])[0])))
    pd.DataFrame(delay).to_csv(run.path/'formation_delay.csv',index=False)
    return pivots,matches,pd.DataFrame(summaries)


def gap_accounting(hmm,spy,prices,pivots,run):
    common=hmm.index.intersection(spy.index)
    daily=pd.DataFrame({'hmm_return':hmm.loc[common,'net_return'],'spy_return':spy.loc[common,'net_return']})
    daily['log_difference']=np.log1p(daily.hmm_return)-np.log1p(daily.spy_return)
    daily['spy_direction']=np.where(daily.spy_return>=0,'SPY_up','SPY_down')
    primary=pivots[pivots.threshold.eq(.10)].sort_values('pivot_date')
    bucket=pd.Series('other',index=common)
    calendar=pd.read_parquet(HMM_SOURCE/'schedule.parquet').index
    for row in primary.itertuples():
        ordinal=calendar.get_indexer([row.pivot_date])[0]
        end=calendar[min(len(calendar)-1,ordinal+63)]
        bucket.loc[(bucket.index>row.pivot_date)&(bucket.index<=end)]='after_'+row.kind
    daily['window']=bucket
    years=(common[-1]-common[0]).days/365.25
    for group in ['spy_direction','window']:
        summary=daily.groupby(group).agg(observations=('log_difference','size'),log_gap=('log_difference','sum'))
        summary['annual_log_growth_gap_pp']=100*summary.log_gap/years
        summary.to_csv(run.path/f'gap_by_{group}.csv')
    daily.to_csv(run.path/'gap_daily.csv')
    result=dict(hmm_cagr=float((1+daily.hmm_return).prod()**(1/years)-1),
                spy_cagr=float((1+daily.spy_return).prod()**(1/years)-1),
                annual_log_growth_gap_pp=float(100*daily.log_difference.sum()/years),
                causally_explained_by_lag=False)
    run.write_json('uncapped_gap',result)


def execute():
    for folder in [V2,HMM_SOURCE,HORIZON]:validate_source(folder)
    returns=pd.read_parquet(V2/'returns.parquet');cash=pd.read_parquet(V2/'cash.parquet').cash
    rule=pd.read_parquet(V2/'labels.parquet').regime
    sleeves=pd.read_csv(V2/'regime_sleeves.csv')
    features=pd.read_parquet(HMM_SOURCE/'features_clean.parquet').loc[:returns.index[-1]]
    labels=pd.read_parquet(HMM_SOURCE/'labels.parquet').regime
    fits=json.loads((HMM_SOURCE/'fitted_models.json').read_text())
    probabilities=pd.read_parquet(HORIZON/'forecasts.parquet')
    probabilities=probabilities[probabilities.horizon.eq(21)&probabilities.date.le(returns.index[-1])].copy()
    full_calendar=pd.read_parquet(HMM_SOURCE/'schedule.parquet').index
    start=probabilities.date.min();end=returns.index[-1]
    files=[Path(__file__),STUDY/'diagnostic_study_plan.yaml',STUDY/'diagnostic_data_catalog.csv',
        STUDY/'diagnostic_gap_assessment.json',ROOT/'src/research_library/validation.py',
        ROOT/'src/research_library/turning_points.py',ROOT/'src/research_library/portfolio.py',
        ROOT/'research/components.yaml',STUDY/'run.py',STUDY/'portfolio_v2.py',
        ROOT/'src/research_library/hmm.py',ROOT/'src/research_library/__init__.py',
        ROOT/'src/signal_backtest/provenance.py',ROOT/'src/research_reporting/__init__.py',ROOT/'yao-secret-theme.md']
    config={'plan':yaml.safe_load((STUDY/'diagnostic_study_plan.yaml').read_text()),
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in files},
        'dependencies':{p:version(p) for p in ['numpy','pandas','scipy','hmmlearn','scikit-learn']}}
    inputs={str(folder.relative_to(ROOT)):sha(folder/'artifact_hashes.json') for folder in [V2,HMM_SOURCE,HORIZON]}
    run=FrozenRun.create(STUDY/'diagnostic_experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'),config,inputs)
    for p in files:
        dest=run.path/'source'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
    print('Frozen diagnostic study:',run.path,flush=True)
    columns=[*returns.columns,'CASH']
    first=probabilities.sort_values('date').iloc[0]
    static=probabilities.copy();expanding=probabilities.copy()
    for r in REGIMES:
        static['p_'+r]=float(first['base_'+r]);expanding['p_'+r]=expanding['base_'+r]
    static_target=targets_from_probabilities(static,sleeves,columns)
    expanding_target=targets_from_probabilities(expanding,sleeves,columns)
    hmm_target=pd.read_parquet(V2/'targets_hmm_1m.parquet')
    static_target.to_parquet(run.path/'targets_static.parquet')
    run.write_json('static_initial_probabilities',{r:float(first['base_'+r]) for r in REGIMES})
    portfolio=resolve_component('native_index_portfolio','1.0.0')
    curves={};comparison=[];summary=[]
    for name,target in [('reference_5state_expanding',hmm_target),('static_initial',static_target),('expanding_frequencies',expanding_target)]:
        for overlay in [True,False]:
            suffix='cap' if overlay else 'no_cap';key=name+'_'+suffix
            result=portfolio(returns=returns,cash=cash,targets=target,start=start,end=end,overlay=overlay,buy_hold=False)
            curve=result['curve'];curves[key]=curve;curve.to_csv(run.path/f'{key}_curve.csv')
            summary.append(dict(variant=name,overlay=suffix,**metrics(curve,cash)))
            if name=='reference_5state_expanding':
                old=pd.read_csv(V2/('hmm_1m_curve.csv' if overlay else 'hmm_1m_no_cap_curve.csv'),index_col='date',parse_dates=True)
                np.testing.assert_allclose(curve.equity,old.equity,rtol=1e-10,atol=1e-12)
    print('Original capped/uncapped portfolio paths reproduced.',flush=True)
    for suffix in ['cap','no_cap']:
        for baseline in ['static_initial','expanding_frequencies']:
            for block in ([63,21,126] if suffix=='cap' and baseline=='static_initial' else [63]):
                table=ratio_test(curves['reference_5state_expanding_'+suffix],curves[baseline+'_'+suffix],cash,full_calendar,block)
                table['variant']='reference_5state_expanding';table['overlay']=suffix;table['baseline']=baseline
                comparison.append(table)
    grid_metadata=[];grid_probabilities={}
    with threadpool_limits(limits=1):
        for window,states in GRID:
            name=f'{window//252}y_{states}states'
            forecast,records=rolling_probabilities(features,labels,fits,window,states,run)
            grid_metadata.extend(records);grid_probabilities[name]=forecast
            target=targets_from_probabilities(forecast,sleeves,columns)
            target.to_parquet(run.path/f'{name}_targets.parquet')
            curve=portfolio(returns=returns,cash=cash,targets=target,start=start,end=end,overlay=True,buy_hold=False)['curve']
            curve.to_csv(run.path/f'{name}_curve.csv');curves[name+'_cap']=curve
            summary.append(dict(variant=name,overlay='cap',**metrics(curve,cash)))
            table=ratio_test(curve,curves['static_initial_cap'],cash,full_calendar)
            table['variant']=name;table['overlay']='cap';table['baseline']='static_initial';comparison.append(table)
    summary=pd.DataFrame(summary);summary.to_csv(run.path/'portfolio_summary.csv',index=False)
    comparison=pd.concat(comparison,ignore_index=True);comparison.to_csv(run.path/'paired_ratio_tests.csv',index=False)
    pd.DataFrame(grid_metadata).drop(columns=['diagnostics','sequence_lengths']).to_csv(run.path/'fit_window_audit.csv',index=False)
    complete_dates=[]
    for name in ['10y_2states','10y_3states']:
        f=grid_probabilities[name];complete_dates.append(f.loc[f.full_nominal_window,'date'].min())
    strict_start=max(complete_dates)
    strict=[]
    for name,curve in curves.items():
        if not name.endswith('_cap') or name.endswith('_no_cap'):continue
        selected=curve.loc[strict_start:].copy()
        previous=float(curve.equity.shift().loc[selected.index[0]])
        strict.append(dict(strategy=name,start=str(selected.index[0].date()),**metrics(selected,cash,initial=previous)))
    pd.DataFrame(strict).to_csv(run.path/'full_ten_year_subperiod.csv',index=False)
    for name in ['reference_5state_expanding_cap','3y_2states_cap','3y_3states_cap','10y_2states_cap','10y_3states_cap']:
        table=ratio_test(curves[name].loc[strict_start:],curves['static_initial_cap'].loc[strict_start:],cash,full_calendar)
        table['variant']=name;table['period']='full_ten_year_available'
        table.to_csv(run.path/f'{name}_strict_ratio_test.csv',index=False)
    prices=pd.read_parquet(V2/'prices.parquet').SPY
    calendar=full_calendar[(full_calendar>=start)&(full_calendar<=end)]
    pivots,matches,timing=timing_audit(probabilities,labels,prices,calendar,run)
    spy=pd.read_csv(V2/'spy_buy_hold_curve.csv',index_col='date',parse_dates=True)
    gap_accounting(curves['reference_5state_expanding_no_cap'],spy,prices,pivots,run)
    run.write_json('study_receipt',dict(original_v2_paths_replayed=True,evaluation_start=str(start.date()),evaluation_end=str(end.date()),
        valuation_observations=len(curves['static_initial_cap']),grid_variants=4,new_fits=len(grid_metadata),
        full_ten_year_subperiod_start=str(strict_start.date()),exact_Ledoit_Wolf_test=False,independent_holdout=False,
        native_currency_approximation=True,FX_conversion=False,alpha_established=False))
    run.verify({},inputs)
    assert all(sha(ROOT/p)==digest for p,digest in config['source_sha256'].items())
    run.write_json('artifact_hashes',{str(p.relative_to(run.path)):sha(p) for p in run.path.rglob('*') if p.is_file()})
    print(summary[['variant','overlay','cagr','sharpe','maximum_drawdown']].to_string(index=False),flush=True)
    print(comparison[['variant','overlay','baseline','block_length','metric','difference','lower95','upper95']].to_string(index=False),flush=True)
    print(timing.to_string(index=False),flush=True);print('Completed diagnostics:',run.path,flush=True)
    return run.path


if __name__=='__main__':execute()
