"""Past-only daily Gaussian HMM tools (exploratory contract 1.0.0).

Model parameters must be fitted strictly before the evaluation interval.
Missing calendar rows propagate the chain without an emission. This filter
never calls predict_proba over a full held-out sequence (which would smooth).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import logsumexp


def bounded_feature_carry(frame, eligible, limit=1):
    """Carry at most `limit` rows, only into explicitly eligible missing cells.

    Noneligible cells remain missing and break carry chains. Callers supply
    exchange-session rows and availability-safe features, not raw prices.
    No interpolation, backfill, inception or stale-gap resurrection.
    """
    if limit < 1 or not frame.index.is_monotonic_increasing or frame.index.has_duplicates:
        raise ValueError("Need ordered unique sessions and positive carry limit")
    if not frame.index.equals(eligible.index) or not frame.columns.equals(eligible.columns):
        raise ValueError("Eligibility must have identical axes")
    clean = frame.astype(float).replace([np.inf, -np.inf], np.nan).copy()
    filled = pd.DataFrame(False, index=frame.index, columns=frame.columns)
    for col in frame:
        last, age = np.nan, 0
        for day in frame.index:
            value = clean.at[day, col]
            if pd.notna(value):
                last, age = value, 0
            elif bool(eligible.at[day, col]) and pd.notna(last) and age < limit:
                age += 1
                clean.at[day, col], filled.at[day, col] = last, True
            else:
                last, age = np.nan, 0
    return clean, filled


def sequence_lengths(complete):
    """Lengths for training rows selected by a full-calendar complete mask."""
    mask = np.asarray(complete, dtype=bool)
    edges = np.diff(np.r_[False, mask, False].astype(int))
    return (np.flatnonzero(edges == -1) - np.flatnonzero(edges == 1)).tolist()


def causal_hmm_filter(values, startprob, transmat, means, variances, prior=None):
    """Return filtered P(z_t|x_<=t) and per-step predictive log density.

    `prior`, when supplied, is the posterior at the immediately preceding
    session. A partly missing row ignores ALL emissions for that session.
    No transition is applied before row zero when prior is omitted.
    """
    x = np.asarray(values, dtype=float)
    a, mu, var = map(lambda v: np.asarray(v, dtype=float), (transmat, means, variances))
    p = np.asarray(startprob if prior is None else prior, dtype=float).copy()
    k = len(p)
    if (x.ndim != 2 or mu.shape != var.shape or mu.shape != (k, x.shape[1])
            or a.shape != (k, k) or not np.isfinite(mu).all()
            or not np.isfinite(var).all() or (var <= 0).any()
            or not np.isfinite(a).all() or (a < 0).any()
            or not np.allclose(a.sum(axis=1), 1)
            or not np.isfinite(p).all() or (p < 0).any() or not np.isclose(p.sum(), 1)):
        raise ValueError("Invalid Gaussian HMM parameters or feature dimensions")
    out, likelihood = [], []
    for i, row in enumerate(x):
        if i or prior is not None:
            p = p @ a
        density = np.nan
        if np.isfinite(row).all():
            emission = -.5 * (np.log(2 * np.pi * var) + (row - mu) ** 2 / var).sum(axis=1)
            with np.errstate(divide='ignore'):
                weighted = np.log(p) + emission
            density = logsumexp(weighted)
            p = np.exp(weighted - density)
        out.append(p.copy())
        likelihood.append(density)
    return np.asarray(out).reshape(-1, k), np.asarray(likelihood)


def forecast_probabilities(posterior, transmat, horizon):
    if not isinstance(horizon, int) or horizon < 1:
        raise ValueError("Horizon must be a positive number of sessions")
    return np.asarray(posterior) @ np.linalg.matrix_power(np.asarray(transmat), horizon)
