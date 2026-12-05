"""Minimal market movements, three HMM states, persistence benchmark only."""
from datetime import datetime,timezone
from importlib.metadata import version
from pathlib import Path
import shutil
import numpy as np
import pandas as pd
import yaml
from threadpoolctl import threadpool_limits
from research.hmm_market_timing.run import ROOT,sha
from research.hmm_market_timing.diagnostics import validate_source
from research.hmm_market_timing.three_state_volatility.run import (
    SOURCE,FIT_CONFIG,prepare_risk_inputs,forecast,significance)
from research.market_regime.data import align_events
from research_library import resolve_component
from signal_backtest.provenance import FrozenRun,frame_hash

HERE=Path(__file__).resolve().parent
INPUTS=[('spx_return','SPX.close','log_return'),('nasdaq_return','IXIC.close','log_return'),
    ('xly_return','XLY.close','log_return'),('xlp_return','XLP.close','log_return'),
    ('copper_return','HG.close','log_return'),('gold_return','GC.close','log_return'),
    ('brent_return','OIL.BRENT.SPOT','log_return'),('vix_level','VIX.close','level'),
    ('yield10_change_bp','US.TREASURY.CMT.10Y','difference_bp'),
    ('breakeven5_change_bp','US.BREAKEVEN.5Y','difference_bp'),
    ('credit_change_bp','US.CREDIT.BAA10Y.SPREAD','difference_bp')]
MODEL_CONFIG={**FIT_CONFIG,'feature_order':[x[0] for x in INPUTS],
    'availability':'original_release_floors_after_close','input_variant':'minimal_native_movements'}


def prepare():
    validate_source(SOURCE)
    schedule=pd.read_parquet(SOURCE/'schedule.parquet')
    versions=pd.read_parquet(SOURCE/'versions.parquet')
    clock=schedule.copy();clock['open']=(pd.to_datetime(schedule['close'],utc=True)+pd.Timedelta(minutes=1)).astype('datetime64[ns, UTC]')
    clock.attrs['age_calendar']=schedule.index
    x=pd.DataFrame(index=schedule.index,columns=[i[0] for i in INPUTS],dtype=float)
    status=x.astype(object);audits=[];events=[]
    component=resolve_component('minimal_market_events','1.0.0')
    for name,series,kind in INPUTS:
        e=component(versions=versions,series_id=series,transformation=kind,expected_dates=schedule.index)
        e['feature']=name;events.append(e)
        a=align_events(e,clock)
        known=a.usable_ts.notna()
        assert (a.loc[known,'usable_ts']<a.loc[known,'decision_ts']).all()
        x[name]=a.value;status[name]=a.input_status;a['feature']=name;audits.append(a.reset_index())
        print('Prepared',name,'valid sessions',int(x[name].notna().sum()),flush=True)
    risk=prepare_risk_inputs(versions,schedule,clock)
    return dict(schedule=schedule,clock=clock,versions=versions,raw=x.copy(),features=x,
        status=status,carried=pd.DataFrame(False,index=x.index,columns=x.columns),
        audit=pd.concat(audits,ignore_index=True),events=pd.concat(events,ignore_index=True),**risk)


def execute(prepared=None):
    pd.options.mode.string_storage='python'
    data=prepare() if prepared is None else prepared
    # Identity check for the shared outcome/benchmark, not another model comparison.
    retained=HERE.parent/'three_state_volatility/experiments/20261204T234239795464Z'
    old_prices=pd.read_parquet(retained/'prices.parquet')
    assert np.allclose(data['current'],old_prices.current_variance,equal_nan=True)
    old_target=pd.read_parquet(retained/'target.parquet')
    assert np.allclose(data['target'].variance,old_target.variance,equal_nan=True)
    files=[Path(__file__),HERE/'study_plan.yaml',HERE/'execution_plan.yaml',HERE/'data_requirements.yaml',HERE/'data_catalog.csv',HERE/'gap_assessment.json',
        ROOT/'research/components.yaml',ROOT/'src/research_library/market_inputs.py',ROOT/'src/research_library/hmm.py',ROOT/'src/research_library/risk_validation.py',ROOT/'src/research_library/validation.py',ROOT/'src/research_library/__init__.py',
        ROOT/'src/signal_backtest/provenance.py',ROOT/'research/hmm_market_timing/run.py',ROOT/'research/hmm_market_timing/diagnostics.py',ROOT/'research/hmm_market_timing/risk_filter_validation/run.py',ROOT/'research/hmm_market_timing/three_state_volatility/run.py',ROOT/'research/market_regime/data.py',ROOT/'tests/test_minimal_market_inputs.py']
    config=dict(study_id='hmm_3state_minimal_inputs_vs_persistence_v1',model=MODEL_CONFIG,inputs=INPUTS,
        first_evaluation='2016-04-13',benchmark='current_variance_persistence_only',
        protocol=yaml.safe_load((HERE/'study_plan.yaml').read_text()),execution=yaml.safe_load((HERE/'execution_plan.yaml').read_text()),
        source_sha256={str(p.relative_to(ROOT)):sha(p) for p in files},
        components=[resolve_component(c,'1.0.0').provenance() for c in ['minimal_market_events','causal_hmm_filter','canonical_risk_states','forward_risk_targets','forecast_losses','paired_forecast_loss_test']],
        dependencies={p:version(p) for p in ['numpy','pandas','scipy','hmmlearn','scikit-learn','pyarrow']})
    hashes=dict(original_manifest=sha(SOURCE/'artifact_hashes.json'),features=frame_hash(data['features']),
        calendar=frame_hash(data['schedule']),versions=frame_hash(data['versions']))
    run=FrozenRun.create(HERE/'experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'),config,hashes)
    for p in files:
        dest=run.path/'source'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    for key in ['features','status','audit','events','target','clock']:
        f=data[key].copy();f.attrs={};f.to_parquet(run.path/f'{key}.parquet')
    pd.DataFrame({'price':data['prices'],'current_variance':data['current']}).to_parquet(run.path/'prices.parquet')
    data['events'].groupby(['series_id','transformation','transform_status']).size().rename('n').to_csv(run.path/'transformation_audit.csv')
    data['versions'].groupby(['series_id','dq_status']).size().rename('n').to_csv(run.path/'source_quality.csv')
    data['status'].apply(pd.Series.value_counts).fillna(0).to_csv(run.path/'input_missingness.csv')
    print('Frozen experiment:',run.path,flush=True)
    with threadpool_limits(limits=1):table,records,failed=forecast(data,run,fit_config=MODEL_CONFIG,first_evaluation='2016-04-13')
    table.to_parquet(run.path/'predictions.parquet');table.to_csv(run.path/'predictions.csv')
    stats=significance(table);stats.to_csv(run.path/'significance.csv',index=False)
    valid=table[table.eligible]
    valid.groupby(valid.index.year)[['loss_hmm','loss_persistence','difference']].agg(['mean','count']).to_csv(run.path/'scores_by_year.csv')
    pd.crosstab(valid.actual_change,valid.hmm_change).to_csv(run.path/'change_labels.csv')
    main=stats[stats.block_length.eq(63)].iloc[0]
    validation=dict(fits=len(records),failed_fits=failed,eligible=len(valid),calendar_rows=len(table),
        inputs=len(INPUTS),states=3,target_horizon=21,benchmark='current_variance_persistence_only',
        carried_input_cells=0,source_hashes_verified=True,target_and_benchmark_match_retained_values=True,
        strict_availability=True,strict_target_maturity=True,state_permutation_checked=True,
        first_forecast=str(valid.index.min()),last_forecast=str(valid.index.max()),last_target_end=str(valid.target_end.max()),
        numerical_floors={c:int((valid[c]<1e-12).sum()) for c in ['actual_variance','hmm_variance','current_variance']},
        primary_reject_h0=bool(main.reject_h0),exploratory=True,
        limitations=['Original conservative release floors','Retained suspect observations, restated history and reconstructed availability','Missing raw archive evidence','Conservative XNYS gap approximation can exclude valid source-holiday changes','No imputation of missing returns/changes; conclusions apply to common valid forecast rows'])
    run.write_json('validation',validation)
    lines=['# Minimally transformed inputs: HMM versus persistence','',f'Forecasts: {len(valid):,}. Three states. Target: next 21 trading days.','',
        '| Method | Average QLIKE loss |','|---|---:|',f'| Current volatility persists | {valid.loss_persistence.mean():.5f} |',f'| HMM with daily market movements | {valid.loss_hmm.mean():.5f} |','',
        f'Mean difference: {main.mean_difference:+.5f}.',f'One-sided 95% upper bound: {main.upper_bound:+.5f}.',f'Approximate bootstrap p-value: {main.p_value:.4f}.','',
        ('H0 rejected: lower HMM loss in this exploratory sample.' if main.reject_h0 else 'H0 not rejected: an HMM improvement over unchanged volatility is not established.'),'',
        'Inputs: seven native daily log-return series, VIX level, three yield/spread changes in basis points. No rolling indicators or additional forecasting regression.',
        '',f'Successful refits: {len(records)}. Failed refits: {len(failed)}. Missing inputs/targets are excluded identically for both scores.',
        '', 'Primary bootstrap: 6,000 draws, 63-day blocks. Significance.csv retains the predeclared 21/126-day sensitivity checks.',
        '', 'Sources: exact retained Yahoo/FRED observations, original release clocks, after-close decisions. Revised history and reconstructed availability remain limitations. Gap handling is conservative; see transformation_audit.csv.']
    (run.path/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    run.verify({},hashes);assert all(sha(ROOT/name)==digest for name,digest in config['source_sha256'].items())
    run.write_json('artifact_hashes',{str(p.relative_to(run.path)):sha(p) for p in run.path.rglob('*') if p.is_file()})
    print('\n'.join(lines),flush=True);print(run.path,flush=True)
    return run.path


if __name__=='__main__':execute()
