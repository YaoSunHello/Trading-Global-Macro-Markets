"""Causal risk-validation contracts, v1.0.0; exploratory, not trading advice.

Callers own the source/release calendar and target maturity. No acquisition or
state fitting occurs here. Losses and event dates never enter live signals.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.preprocessing import StandardScaler


def forward_risk_targets(levels, horizon=21):
    """Complete-calendar close(t)->close(t+h) targets; never fill missing bars."""
    if not isinstance(horizon, int) or horizon < 1 or levels.index.has_duplicates or not levels.index.is_monotonic_increasing:
        raise ValueError('Need positive integer horizon and ordered unique native calendar')
    x = levels.to_numpy(dtype=float)
    rows = []
    for i in range(len(x)):
        row = dict(variance=np.nan, downside=np.nan, drawdown=np.nan, price_return=np.nan,
                   target_end=pd.NaT, complete=False)
        if i+horizon < len(x):
            row['target_end'] = levels.index[i+horizon]
            w = x[i:i+horizon+1]
            if np.isfinite(w).all() and (w > 0).all():
                r = np.diff(np.log(w))
                wealth = w/w[0]
                row.update(variance=float(252/horizon*np.square(r).sum()),
                           downside=float(252/horizon*np.square(np.minimum(r, 0)).sum()),
                           drawdown=float((wealth/np.maximum.accumulate(wealth)-1).min()),
                           price_return=float(w[-1]/w[0]-1), complete=True)
        rows.append(row)
    return pd.DataFrame(rows, index=levels.index)


def canonical_risk_states(posterior, targets, means, variances, shrinkage=21):
    """Rank current-fit states on mature training outcomes; exact ties pooled.

    Returns state risk, effective weights and groups of original indices.
    Permuting original state indices cannot change canonical probability columns.
    Means/variances must be in original feature units for deterministic ties.
    """
    q = np.asarray(posterior, float); y = np.asarray(targets, float)
    mu = np.asarray(means, float); var = np.asarray(variances, float)
    if q.ndim != 2 or y.shape != (len(q),) or mu.shape != var.shape or mu.shape[0] != q.shape[1]:
        raise ValueError('Inconsistent state/target shapes')
    if not len(q) or not np.isfinite(q).all() or not np.isfinite(y).all() or (y < 0).any() or shrinkage <= 0:
        raise ValueError('Need mature finite nonnegative targets and posteriors')
    if not np.allclose(q.sum(1), 1) or (q < 0).any() or not np.isfinite(mu).all() or not np.isfinite(var).all():
        raise ValueError('Invalid state parameters/probabilities')
    weights = q.sum(0); pool = y.mean()
    # Sum each column independently so column permutation cannot change its estimate.
    risk = (np.sum(q*y[:, None], axis=0)+shrinkage*pool)/(weights+shrinkage)
    keys = [(float(risk[k]), *mu[k].tolist(), *var[k].tolist()) for k in range(q.shape[1])]
    groups = []
    for key in sorted(set(keys)):
        groups.append([k for k, item in enumerate(keys) if item == key])
    return dict(risk=risk.tolist(), weight=weights.tolist(), groups=groups,
                low_occupancy=(weights < shrinkage).tolist(), pool=float(pool))


def canonical_probabilities(posterior, mapping):
    q = np.asarray(posterior, float)
    out = np.zeros_like(q)
    for i, group in enumerate(mapping['groups']):
        out[:, i] = q[:, group].sum(axis=1)
    return out


def state_risk_score(posterior, mapping):
    return np.asarray(posterior, float) @ np.asarray(mapping['risk'])


class FixedRiskModel:
    """Fixed ridge log-variance or L2 logistic; serializable fitted artifacts."""
    def __init__(self, kind):
        if kind not in ('variance', 'event'):
            raise ValueError('Unknown model kind')
        self.kind = kind

    def fit(self, x, y):
        x = np.asarray(x, float); y = np.asarray(y, float)
        if not np.isfinite(x).all() or not np.isfinite(y).all() or len(x) != len(y) or not len(y):
            raise ValueError('Complete training data required')
        self.scaler = StandardScaler().fit(x)
        z = self.scaler.transform(x)
        self.constant = None
        self.floor_count = 0
        if self.kind == 'variance':
            self.floor_count = int((y < 1e-12).sum())
            target = np.log(np.maximum(y, 1e-12))
            self.model = Ridge(alpha=1, solver='svd').fit(z, target)
            self.smear = float(np.exp(target-self.model.predict(z)).mean())
        elif np.unique(y).size == 1:
            self.constant = float(y[0]); self.model = None
        else:
            self.model = LogisticRegression(C=1, solver='lbfgs', max_iter=1000,
                                            class_weight=None, random_state=7).fit(z, y)
            if self.model.n_iter_[0] >= 1000:
                raise RuntimeError('Logistic iteration limit: no silent convergence claim')
        return self

    def predict(self, x):
        z = self.scaler.transform(np.asarray(x, float))
        if self.kind == 'variance':
            v = np.exp(self.model.predict(z))*self.smear
            if not np.isfinite(v).all():
                raise FloatingPointError('Nonfinite variance forecasts')
            return np.maximum(v, 1e-12)
        return (np.full(len(z), self.constant) if self.constant is not None
                else self.model.predict_proba(z)[:, 1])

    def artifact(self):
        return dict(kind=self.kind, scaler_mean=self.scaler.mean_.tolist(),
                    scaler_scale=self.scaler.scale_.tolist(), constant=self.constant,
                    coefficients=None if self.model is None else self.model.coef_.tolist(),
                    intercept=None if self.model is None else np.asarray(self.model.intercept_).tolist(),
                    smearing=getattr(self, 'smear', None), numerical_target_floors=self.floor_count,
                    solver='svd' if self.kind == 'variance' else 'lbfgs',
                    ridge_alpha=1 if self.kind == 'variance' else None,
                    logistic_C=1 if self.kind == 'event' else None)


def forecast_losses(y, variance, event, probability):
    y, v, e, p = map(lambda a: np.asarray(a, float), (y, variance, event, probability))
    ratio = np.maximum(y, 1e-12)/np.maximum(v, 1e-12)
    pc = np.clip(p, 1e-12, 1-1e-12)
    return dict(qlike=ratio-np.log(ratio)-1, brier=(p-e)**2,
                log_loss=-e*np.log(pc)-(1-e)*np.log(1-pc))


def confirmed_warnings(condition, available=None, confirmations=3):
    """Three-observation entries/exits, no backdating; gaps break confirmation.

    An unavailable observation preserves an active warning but never creates an
    entry/exit. Caller retains coverage and separately censors missing spells.
    """
    c = np.asarray(condition, bool)
    valid = np.ones(len(c), bool) if available is None else np.asarray(available, bool)
    active = False; on = off = 0; rows = []
    for value, known in zip(c, valid):
        entry = exit_ = False
        if known:
            on = on+1 if value else 0; off = off+1 if not value else 0
            if not active and on >= confirmations: active = True; entry = True
            if active and off >= confirmations: active = False; exit_ = True
        else:
            on = off = 0
        rows.append((active, entry, exit_))
    return pd.DataFrame(rows, columns=['active', 'entry', 'exit'])


def sustained_risk_events(variance, high, low, confirmations=5):
    """Retrospective event ledger; freeze thresholds from FIRST crossing.

    Threshold-only starts are flagged. Missing variance resets pending counts and
    censors an active event: no inference across an unknown risk interval.
    """
    v, hi, lo = map(lambda a: np.asarray(a, float), (variance, high, low))
    events = []; start = confirmation = None; down = 0; frozen_hi = frozen_lo = None
    for i in range(len(v)):
        if not np.isfinite(v[i]) or (start is None and not (np.isfinite(hi[i]) and np.isfinite(lo[i]))):
            if confirmation is not None:
                events.append(dict(onset=start, confirmation=confirmation, end=i-1, gap_censored=True,
                                   threshold_only=threshold_only, high=frozen_hi, low=frozen_lo))
            start = confirmation = None; down = 0
            continue
        if start is None:
            if v[i] > hi[i]:
                start = i; frozen_hi, frozen_lo = hi[i], lo[i]
                threshold_only = bool(i and np.isfinite(hi[i-1]) and v[i] <= hi[i-1])
            continue
        if confirmation is None:
            if v[i] <= frozen_hi:
                start = None
                continue
            if i-start+1 >= confirmations: confirmation = i
        else:
            down = down+1 if v[i] < frozen_lo else 0
            if down >= confirmations:
                events.append(dict(onset=start, confirmation=confirmation, end=i, gap_censored=False,
                                   threshold_only=threshold_only, high=frozen_hi, low=frozen_lo))
                start = confirmation = None; down = 0
    if confirmation is not None:
        events.append(dict(onset=start, confirmation=confirmation, end=len(v)-1, gap_censored=True,
                           threshold_only=threshold_only, high=frozen_hi, low=frozen_lo))
    return pd.DataFrame(events, columns=['onset','confirmation','end','gap_censored','threshold_only','high','low'])


def match_risk_events(events, warnings, available, window=21):
    """Chronological one-to-one matching; all eligible events retain misses."""
    known = np.asarray(available, bool); entries = np.flatnonzero(warnings.entry)
    used = set(); rows = []
    for event_id, e in events.iterrows():
        onset = int(e.onset); left, right = onset-window, onset+window
        censored = left < 0 or right >= len(known) or not known[max(0,left):min(len(known),right+1)].all()
        options = [int(a) for a in entries if left <= a <= right and a not in used]
        alarm = options[0] if options and not censored else None
        if alarm is not None: used.add(alarm)
        rows.append(dict(event_id=int(event_id), onset=onset, confirmation=int(e.confirmation),
                         alarm=alarm, lag=None if alarm is None else alarm-onset,
                         confirmation_lag=None if alarm is None else alarm-int(e.confirmation),
                         censored=bool(censored), matched=alarm is not None,
                         already_active=bool(warnings.active.iloc[onset] and not options),
                         event_gap_censored=bool(e.gap_censored), threshold_only=bool(e.threshold_only)))
    unmatched = [int(a) for a in entries if a not in used and a-window >= 0 and a+window < len(known)
                 and known[a-window:a+window+1].all()]
    return pd.DataFrame(rows), unmatched
