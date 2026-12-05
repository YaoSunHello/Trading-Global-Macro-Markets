"""Daily data audit and expanding-window HMM experiment; no data downloads.

Run from repository root: PYTHONPATH=src:. python -m research.hmm_market_timing.run
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from hmmlearn.hmm import GaussianHMM
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from research.hmm_market_timing.data import load_inputs
from research.market_regime.marketregime import detect
from research.market_regime.spec import DetectorSpec, FEATURES, REGIMES
from research_library import resolve_component
from research_library.hmm import forecast_probabilities, sequence_lengths
from signal_backtest.provenance import FrozenRun, frame_hash

ROOT = Path(__file__).resolve().parents[2]
STUDY = Path(__file__).resolve().parent
CONFIG = dict(start='2000-01-01', end='2026-12-03', states=5, min_train=1260,
              refit_sessions=63, seeds=[7, 19, 43], covariance_type='diag',
              n_iter=300, tol=.01, min_covar=.01, horizons=[1, 21], carry_limit=1,
              feature_order=list(FEATURES), labels=list(REGIMES[1:]),
              availability='unchanged_detector_v1.2_S1', allocation='not_tested')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(end):
    """Reuse the existing release-aware detector unchanged; export audit evidence."""
    spec = DetectorSpec()
    ids = {s for legs in FEATURES.values() for s in legs}
    spec = replace(spec, inputs=tuple(i for i in spec.inputs if i.series_id in ids))
    bundle = load_inputs(spec, start=CONFIG['start'], end=end)
    result = detect(bundle.versions, bundle.schedule, spec)
    features = result['labels'][list(FEATURES)].copy()
    details = result['aligned_features']
    status = details.pivot(index='date', columns='feature', values='input_status').reindex(
        index=features.index, columns=features.columns)
    # ONLY isolated explicit-missing feature updates can be carried. Existing
    # as-of alignment already handles normal publication lags/source holidays.
    carry = resolve_component('bounded_feature_carry', '1.0.0', {'limit': CONFIG['carry_limit']})
    clean, filled = carry(frame=features, eligible=status.eq('explicit_missing'))
    rows = []
    for sid, source in bundle.versions.groupby('series_id'):
        latest = source.sort_values(['observation_date', 'usable_ts', 'bronze_id']).drop_duplicates(
            'observation_date', keep='last')
        delta = latest.set_index('observation_date').value.pct_change(fill_method=None)
        rows.append(dict(series_id=sid, first=str(latest.observation_date.min().date()),
                         last=str(latest.observation_date.max().date()), rows=len(latest),
                         null_values=int(latest.value.isna().sum()),
                         nonpositive=int(latest.value.le(0).sum()),
                         extreme_fractional_change_gt_50pct=int(delta.abs().gt(.5).sum()),
                         suspect=int(latest.dq_status.eq('suspect').sum()),
                         reconstructed=int(latest.reconstructed.sum()),
                         historical_versions=len(source)-len(latest)))
    quality = pd.DataFrame(rows)
    # Raw duplicate revisions are expected and retained; conflicting usable-time
    # identities and missing observations are visible in the saved source frame.
    return bundle, result, features, clean, filled, status, quality, carry


def _fit(train, config):
    complete = train.notna().all(axis=1)
    scaler = StandardScaler().fit(train.loc[complete])
    if (scaler.var_ < 1e-12).any():
        raise RuntimeError('Constant training feature; fail rather than alter features after outcomes')
    x = scaler.transform(train.loc[complete])
    lengths = sequence_lengths(complete)
    candidates, diagnostics = [], []
    for seed in config['seeds']:
        model = GaussianHMM(n_components=config['states'], covariance_type='diag',
                            min_covar=config['min_covar'], n_iter=config['n_iter'],
                            tol=config['tol'], random_state=seed)
        try:
            with warnings.catch_warnings(record=True) as caught:
                model.fit(x, lengths=lengths)
            history = list(model.monitor_.history)
            # hmmlearn's converged flag can also mean iteration limit. Require
            # actual small, nonnegative (within numerical tolerance) last gain.
            gain = history[-1]-history[-2] if len(history)>1 else np.inf
            valid = np.isfinite(model.score(x, lengths=lengths)) and -1e-5 <= gain < config['tol']
            variances = np.diagonal(model.covars_, axis1=1, axis2=2)
            valid = valid and np.isfinite(variances).all() and (variances>0).all()
            score = float(model.score(x, lengths=lengths))
            diagnostics.append(dict(seed=seed, log_likelihood=score, iterations=model.monitor_.iter,
                                    last_gain=float(gain), accepted=bool(valid),
                                    warnings=[str(w.message) for w in caught]))
            if valid: candidates.append((score, seed, model))
        except (ValueError, FloatingPointError) as error:
            diagnostics.append(dict(seed=seed, accepted=False, error=str(error)))
    if not candidates:
        raise RuntimeError(f'No converged HMM fit; no silent fallback: {diagnostics}')
    _, seed, model = max(candidates, key=lambda item: item[0])
    return scaler, model, seed, diagnostics, lengths


def walk_forward(clean, labels, run, config):
    """All fitted state and economic mappings are training-only per refit."""
    filter_component = resolve_component('causal_hmm_filter', '1.0.0')
    complete_count = clean.notna().all(axis=1).cumsum()
    eligible = np.flatnonzero(complete_count.to_numpy() >= config['min_train'])
    if not len(eligible) or eligible[0]+1 >= len(clean):
        raise RuntimeError('Not enough complete training history for an out-of-sample fold')
    first = int(eligible[0])+1
    forecasts, fit_records = [], []
    for split in range(first, len(clean), config['refit_sessions']):
        stop = min(split+config['refit_sessions'], len(clean))
        train, test = clean.iloc[:split], clean.iloc[split:stop]
        assert train.index[-1] < test.index[0]
        scaler, model, seed, diagnostics, lengths = _fit(train, config)
        var = np.diagonal(model.covars_, axis1=1, axis2=2)
        params = dict(startprob=model.startprob_, transmat=model.transmat_, means=model.means_, variances=var)
        # NaNs intentionally remain; partial rows contribute no emission.
        tx = (train.to_numpy()-scaler.mean_) / scaler.scale_
        filtered, _ = filter_component(values=tx, **params)
        y = labels.reindex(train.index)
        known = y.isin(config['labels']).to_numpy() & train.notna().all(axis=1).to_numpy()
        onehot = np.column_stack([y.eq(label).to_numpy() for label in config['labels']]).astype(float)
        counts = filtered[known].T @ onehot[known] + 1.0  # fixed Laplace shrinkage
        label_map = counts / counts.sum(axis=1, keepdims=True)
        base = (onehot[known].sum(axis=0)+1) / (known.sum()+len(config['labels']))
        vx = (test.to_numpy()-scaler.mean_) / scaler.scale_
        post, likelihood = filter_component(values=vx, prior=filtered[-1], **params)
        fit_id = f'fit-{len(fit_records):03d}'
        model_path = run.path / f'{fit_id}.npz'
        np.savez_compressed(model_path, **params, scaler_mean=scaler.mean_, scaler_scale=scaler.scale_,
                            label_map=label_map, feature_order=np.array(clean.columns), labels=np.array(config['labels']))
        record = dict(fit_id=fit_id, artifact=model_path.name, artifact_sha256=sha(model_path),
                      training_start=str(train.index[0].date()), training_end=str(train.index[-1].date()),
                      training_hash=frame_hash(train), training_complete_rows=int(train.notna().all(axis=1).sum()),
                      preprocessing_fit_scope='complete_training_rows_only', sequence_lengths=lengths,
                      feature_order=list(clean.columns), seed=seed, diagnostics=diagnostics,
                      evaluation_start=str(test.index[0].date()), evaluation_end=str(test.index[-1].date()),
                      train_state_occupancy=filtered[known].mean(axis=0).tolist(),
                      transition_matrix=model.transmat_.tolist(),
                      state_label_map=label_map.tolist(),
                      expected_duration_sessions=(1 / np.maximum(1-model.transmat_.diagonal(), 1e-12)).tolist())
        run.write_json(fit_id, record)
        fit_records.append(record)
        for horizon in config['horizons']:
            projected = forecast_probabilities(post, model.transmat_, horizon)
            named = projected @ label_map
            for i, date in enumerate(test.index):
                pos = split+i
                target_pos = pos+horizon
                target = clean.index[target_pos] if target_pos<len(clean) else pd.NaT
                current = labels.loc[date]
                actual = labels.loc[target] if pd.notna(target) else 'UNDEFINED'
                available = bool(test.iloc[i].notna().all())
                row = dict(date=date, target_date=target, horizon=horizon, fit_id=fit_id,
                           current_label=current, actual_label=actual, observation_complete=available,
                           predictive_log_density=float(likelihood[i]),
                           latent_change_probability=float(1-np.sum(post[i]*np.diag(np.linalg.matrix_power(model.transmat_, horizon)))))
                for j, name in enumerate(config['labels']):
                    row['p_'+name] = float(named[i,j]); row['base_'+name] = float(base[j])
                for j in range(config['states']):
                    row[f'filtered_state_{j}'] = float(post[i,j]); row[f'future_state_{j}'] = float(projected[i,j])
                if available and current in config['labels'] and actual in config['labels']:
                    truth = np.array([actual==name for name in config['labels']], dtype=float)
                    persist = np.array([current==name for name in config['labels']], dtype=float)
                    row.update(brier_hmm=float(np.square(named[i]-truth).sum()),
                               brier_persistence=float(np.square(persist-truth).sum()),
                               brier_frequency=float(np.square(base-truth).sum()),
                               transition_target=bool(actual!=current))
                forecasts.append(row)
        print(f'{fit_id}: train through {train.index[-1].date()}, evaluate through {test.index[-1].date()}', flush=True)
    return pd.DataFrame(forecasts), fit_records


def execute(end=CONFIG['end'], prepared=None):
    config = {**CONFIG, 'end': end}
    bundle, result, raw, clean, filled, status, quality, carry = prepare(end) if prepared is None else prepared
    filter_component = resolve_component('causal_hmm_filter', '1.0.0')
    sources = [Path(__file__), STUDY/'data.py', ROOT/'src/research_library/hmm.py', ROOT/'research/components.yaml',
               STUDY/'study_plan.yaml', STUDY/'data_requirements.yaml', ROOT/'config/catalog.yaml',
               ROOT/'config/providers.yaml', ROOT/'research/market_regime/spec.py',
               ROOT/'research/market_regime/data.py', ROOT/'research/market_regime/marketregime.py']
    config['source_sha256'] = {str(p.relative_to(ROOT)):sha(p) for p in sources}
    config['dependencies'] = {p:version(p) for p in ['numpy','pandas','scipy','scikit-learn','hmmlearn','exchange-calendars','duckdb']}
    config['components'] = [carry.provenance(), filter_component.provenance()]
    input_hashes = {'raw_features':frame_hash(raw), 'clean_features':frame_hash(clean),
                    'versions':frame_hash(bundle.versions), 'calendar':frame_hash(bundle.schedule),
                    'labels':frame_hash(result['labels']), 'source_identities':bundle.identities}
    run = FrozenRun.create(STUDY/'experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'), config, input_hashes)
    # Recoverable code snapshots are explicit allowlisted files, never .env.
    for p in sources:
        dest=run.path/'source'/p.relative_to(ROOT); dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(p.read_bytes())
    for name, frame in [('versions',bundle.versions), ('schedule',bundle.schedule), ('features_raw',raw),
                        ('features_clean',clean), ('imputed',filled), ('input_status',status),
                        ('labels',result['labels']), ('aligned_features',result['aligned_features']),
                        ('exclusions',bundle.exclusions), ('finality',bundle.finality)]:
        saved = frame.copy()
        saved.attrs = {}
        saved.to_parquet(run.path/f'{name}.parquet')
    quality.to_csv(run.path/'data_quality.csv', index=False)
    audit = pd.DataFrame({'missing_before':raw.isna().sum(), 'filled_cells':filled.sum(),
                          'missing_after':clean.isna().sum()})
    audit.to_csv(run.path/'feature_quality.csv')
    print(f'Frozen inputs and configuration: {run.path}', flush=True)
    with threadpool_limits(limits=1):
        forecasts, fits = walk_forward(clean, result['labels'].regime, run, config)
    forecasts.to_parquet(run.path/'forecasts.parquet')
    scored = forecasts.dropna(subset=['brier_hmm'])
    summary = scored.groupby('horizon')[['brier_hmm','brier_persistence','brier_frequency']].agg(['mean','count'])
    summary.to_csv(run.path/'forecast_scores.csv')
    scored.assign(year=pd.to_datetime(scored.date).dt.year).groupby(['horizon','year'])[
        ['brier_hmm','brier_persistence','brier_frequency']].mean().to_csv(run.path/'scores_by_year.csv')
    scored.groupby(['horizon','transition_target'])[['brier_hmm','brier_persistence','brier_frequency']].agg(
        ['mean','count']).to_csv(run.path/'scores_by_transition.csv')
    run.write_json('fitted_models', fits)
    run.write_json('audit_summary', dict(sessions=len(raw), complete_sessions=int(clean.notna().all(axis=1).sum()),
                                      filled_cells=int(filled.sum().sum()), fits=len(fits), scored_rows=len(scored),
                                      actual_feature_end=str(raw.index[-1].date()),
                                      data_requested_end=end, allocation_tested=False,
                                      validation_status='exploratory_not_approved'))
    # Verify frozen inputs remain intact and all source files still match.
    run.verify({}, {k:v for k,v in input_hashes.items()})
    assert all(sha(ROOT/name)==value for name,value in config['source_sha256'].items())
    run.write_json('artifact_hashes', {str(p.relative_to(run.path)):sha(p) for p in run.path.rglob('*') if p.is_file()})
    print(summary.to_string(), flush=True)
    print(f'Completed exploratory run: {run.path}', flush=True)
    return run.path


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--end', default=CONFIG['end'])
    execute(parser.parse_args().end)
