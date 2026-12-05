"""Three-class next-month risk direction versus always-stable persistence."""
from datetime import datetime,timezone
from pathlib import Path
from importlib.metadata import version
import shutil
import json
import numpy as np
import pandas as pd
import yaml
from research.hmm_market_timing.run import ROOT,sha
from research.hmm_market_timing.diagnostics import validate_source
from research_library import resolve_component
from research_library.risk_direction import LABELS
from signal_backtest.provenance import FrozenRun,frame_hash

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'three_state_volatility/experiments/20261204T234239795464Z'


def execute():
    pd.options.mode.string_storage='python'
    validate_source(SOURCE)
    features=pd.read_parquet(SOURCE/'features.parquet')
    target=pd.read_parquet(SOURCE/'target.parquet')
    original=pd.read_parquet(SOURCE/'predictions.parquet')
    files=[Path(__file__),HERE/'study_plan.yaml',HERE/'execution_plan.yaml',HERE/'data_requirements.yaml',HERE/'data_catalog.csv',HERE/'gap_assessment.json',
        ROOT/'src/research_library/risk_direction.py',ROOT/'src/research_library/validation.py',ROOT/'src/research_library/__init__.py',
        ROOT/'src/signal_backtest/provenance.py',ROOT/'research/components.yaml',ROOT/'tests/test_risk_direction.py']
    config=dict(study_id='hmm_3state_volatility_direction_v1',source=str(SOURCE.relative_to(ROOT)),
        protocol=yaml.safe_load((HERE/'study_plan.yaml').read_text()),execution=yaml.safe_load((HERE/'execution_plan.yaml').read_text()),
        source_sha256={str(p.relative_to(ROOT)):sha(p) for p in files},
        components=[resolve_component(c,'1.0.0').provenance() for c in ['state_direction_probabilities','risk_direction_labels','paired_forecast_loss_test']],
        dependencies={p:version(p) for p in ['numpy','pandas','pyarrow']})
    hashes=dict(source_manifest=sha(SOURCE/'artifact_hashes.json'),features=frame_hash(features),target=frame_hash(target),predictions=frame_hash(original))
    run=FrozenRun.create(HERE/'experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'),config,hashes)
    for p in files:
        dest=run.path/'source'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    table=original[['current_variance','actual_variance','target_end','eligible','fit_id','decision_ts']].copy()
    for label in LABELS:table[f'p_{label}']=np.nan
    records=[]
    for file in sorted(SOURCE.glob('fit-*.json')):
        record=json.loads(file.read_text());a=np.load(file.with_suffix('.npz'))
        train=features.loc[:record['training_end']]
        assert frame_hash(train)==record['training_hash']
        y=target.reindex(train.index);cutoff=pd.Timestamp(record['cutoff'])
        known=train.notna().all(axis=1)&y.complete&y.mature_at.lt(cutoff)
        qtrain=a['train_probabilities'][known]
        future=y.loc[known,'variance'].to_numpy()
        dates=table.index[table.fit_id.eq(record['fit_id'])]
        qt=a['test_probabilities'];assert len(qt)==len(dates)
        now=table.loc[dates,'current_variance'];valid_now=now.notna()&now.gt(0)
        fn=resolve_component('state_direction_probabilities','1.0.0')
        probabilities=fn(train_probabilities=qtrain,future_variances=future,
            test_probabilities=qt[valid_now],current_variances=now[valid_now])
        perm=[2,0,1]
        assert np.allclose(probabilities,fn(train_probabilities=qtrain[:,perm],future_variances=future,
            test_probabilities=qt[valid_now][:,perm],current_variances=now[valid_now]),atol=1e-12)
        table.loc[dates[valid_now],[f'p_{label}' for label in LABELS]]=probabilities
        latest=y.loc[known,'mature_at'].max();assert latest<cutoff
        rec=dict(fit_id=record['fit_id'],training_end=record['training_end'],cutoff=str(cutoff),
            latest_target_maturity=str(latest),training_rows=int(known.sum()),seed=record['seed'],
            original_fit_npz_sha256=sha(file.with_suffix('.npz')),training_hash=record['training_hash'])
        records.append(rec);run.write_json(record['fit_id'],rec)
        np.savez_compressed(run.path/f'{record["fit_id"]}_distribution.npz',
            train_probabilities=qtrain,future_variances=future,test_probabilities=qt,
            mature_training_mask=known.to_numpy(),current_variances=now.to_numpy())
    eligible=table.eligible&table[[f'p_{x}' for x in LABELS]].notna().all(axis=1)
    actual=resolve_component('risk_direction_labels','1.0.0')(
        current_variances=table.loc[eligible,'current_variance'],future_variances=table.loc[eligible,'actual_variance'])
    p=table.loc[eligible,[f'p_{x}' for x in LABELS]].to_numpy()
    # Deterministic near-tie order: stable, decrease, increase.
    priority=np.array([1,0,2]);near=p[:,priority]>=p.max(1)[:,None]-1e-12
    predicted=LABELS[priority[np.argmax(near,axis=1)]]
    table['actual']='unavailable';table['predicted']='unavailable'
    table.loc[eligible,'actual']=actual;table.loc[eligible,'predicted']=predicted
    table['eligible']=eligible;table['loss_hmm']=np.nan;table['loss_stable']=np.nan
    table.loc[eligible,'loss_hmm']=(predicted!=actual).astype(float)
    table.loc[eligible,'loss_stable']=(actual!='stable').astype(float)
    table['difference']=table.loss_hmm-table.loss_stable
    table.to_parquet(run.path/'predictions.parquet');table.to_csv(run.path/'predictions.csv')
    stats=pd.DataFrame([resolve_component('paired_forecast_loss_test','1.0.0',{'block_length':b})(differences=table.difference.to_numpy()) for b in [63,21,126]])
    stats.to_csv(run.path/'significance.csv',index=False)
    scored=table[eligible]
    confusion=pd.crosstab(scored.actual,scored.predicted).reindex(index=LABELS,columns=LABELS,fill_value=0).fillna(0).astype(int)
    confusion.to_csv(run.path/'confusion_matrix.csv')
    frequency=scored.actual.value_counts().reindex(LABELS,fill_value=0).rename('count').to_frame();frequency['fraction']=frequency['count']/len(scored)
    frequency.to_csv(run.path/'class_frequencies.csv')
    detail=[]
    for label in LABELS:
        tp=int(confusion.loc[label,label]);n=int(confusion.loc[label].sum());called=int(confusion[label].sum())
        detail.append(dict(label=label,n=n,correct=tp,recall=tp/n if n else None,precision=tp/called if called else None,predicted_count=called))
    pd.DataFrame(detail).to_csv(run.path/'class_metrics.csv',index=False)
    scored.groupby(scored.index.year)[['loss_hmm','loss_stable','difference']].agg(['mean','count']).to_csv(run.path/'scores_by_year.csv')
    main=stats[stats.block_length.eq(63)].iloc[0]
    accuracy=float(1-scored.loss_hmm.mean());baseline=float(1-scored.loss_stable.mean())
    gained=int(((scored.actual!='stable')&(scored.predicted==scored.actual)).sum())
    false=int(((scored.actual=='stable')&(scored.predicted!='stable')).sum())
    assert np.isclose(accuracy-baseline,(gained-false)/len(scored))
    run.write_json('validation',dict(n=len(scored),calendar_rows=len(table),fits=len(records),
        source_verified=True,permutation_checked=True,training_maturity_checked=True,
        actual_label_matches_existing=bool(np.array_equal(actual,original.loc[eligible,'actual_change'].to_numpy())),
        accuracy_hmm=accuracy,accuracy_always_stable=baseline,correct_change_calls=gained,false_change_calls=false,
        primary_reject_h0=bool(main.reject_h0),first_forecast=str(scored.index.min()),last_forecast=str(scored.index.max()),
        limitations=['Historically examined data; exploratory','Overlapping monthly outcomes and limited independent periods','Always-stable is a narrow benchmark, not a test against all simple classifiers','Original source revisions and reconstructed availability remain']))
    lines=['# Next-month volatility direction: three-state HMM','',
        'Fixed labels: decrease below 0.8 times current volatility; increase above 1.2 times; otherwise stable. Smoothed-feature HMM, direct class probabilities from past state-conditional distributions.','',
        '| Method | Correct forecasts | Accuracy |','|---|---:|---:|',f'| Always stable | {int((scored.actual=="stable").sum()):,} / {len(scored):,} | {baseline:.2%} |',f'| HMM direction | {int((scored.actual==scored.predicted).sum()):,} / {len(scored):,} | {accuracy:.2%} |','',
        f'Accuracy improvement: {(accuracy-baseline)*100:+.2f} percentage points.',
        f'Mean classification-loss difference (HMM minus stable): {main.mean_difference:+.5f}.',
        f'One-sided 95% upper bound: {main.upper_bound:+.5f}. Approximate p-value: {main.p_value:.4f}.','',
        ('H0 rejected: directional accuracy beats always-stable in this exploratory sample.' if main.reject_h0 else 'H0 not rejected: improved directional accuracy is not statistically established.'),'',
        f'Correct increase/decrease calls gained: {gained:,}. False change calls on genuinely stable windows: {false:,}. Net gain: {gained-false:+,} correct forecasts.','',
        '## Actual label frequencies','']
    for label,row in frequency.iterrows():lines.append(f'- {label}: {int(row["count"]):,} ({row["fraction"]:.1%})')
    lines+=['','Read confusion_matrix.csv and class_metrics.csv for directional strengths and weaknesses. The primary bootstrap uses 6,000 draws and 63-day blocks; 21/126-day results are retained in significance.csv.',
        '', 'This tests a particular directional classifier against unchanged risk. It does not isolate HMM information from ordinary mean reversion, prove every risk change is detected, or establish trading profitability. Historical source and availability limitations remain.']
    (run.path/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    run.verify({},hashes);assert all(sha(ROOT/name)==h for name,h in config['source_sha256'].items())
    run.write_json('artifact_hashes',{str(p.relative_to(run.path)):sha(p) for p in run.path.rglob('*') if p.is_file()})
    print('\n'.join(lines),flush=True);print(run.path,flush=True)
    return run.path


if __name__=='__main__':execute()
