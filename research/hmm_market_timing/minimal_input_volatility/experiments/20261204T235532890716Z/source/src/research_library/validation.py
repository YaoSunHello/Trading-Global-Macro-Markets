"""Dependence-aware paired mean inference; exploratory contract 1.0.0."""
from __future__ import annotations

import numpy as np


def paired_block_mean(values, block_length=126, draws=6000, seed=20261204, confidence=.95):
    """Circular moving-block bootstrap of aligned daily statistic columns.

    Supply a (calendar rows, statistics) matrix with NaN for unavailable rows;
    never compress gaps first. All columns share sampled calendar blocks.
    Returns observed means, percentile intervals and bootstrap mean draws.
    Assumes approximate stationarity; block choice, few episodes and circular
    boundary joins limit inference. No model refitting uncertainty is captured.
    """
    x = np.asarray(values, dtype=float)
    if x.ndim != 2 or not len(x) or np.isinf(x).any():
        raise ValueError('Need a nonempty 2D finite-or-NaN statistic matrix')
    if not isinstance(block_length, int) or not 1 <= block_length <= len(x):
        raise ValueError('Block length must lie within the calendar sample')
    if not isinstance(draws, int) or draws < 2 or not 0 < confidence < 1:
        raise ValueError('Invalid draw count or confidence')
    if not np.isfinite(x).any(axis=0).all():
        raise ValueError('Every statistic needs at least one observation')
    n, columns = x.shape
    estimates = np.full((draws, columns), np.nan)
    for begin, stop, indices in _circular_blocks(n, block_length, draws, seed):
        sample = x[indices]
        count = np.isfinite(sample).sum(axis=1)
        estimates[begin:stop] = np.divide(np.nansum(sample, axis=1), count,
                                         out=np.full((stop-begin, columns), np.nan), where=count>0)
    tail = (1-confidence)/2
    intervals = np.nanquantile(estimates, [tail, 1-tail], axis=0).T
    return dict(mean=np.nanmean(x, axis=0), interval=intervals, draws=estimates)


def _circular_blocks(n, block_length, draws, seed):
    """Shared paired calendar-block generator; preserves the original RNG order."""
    rng = np.random.default_rng(seed)
    blocks = int(np.ceil(n / block_length))
    for begin in range(0, draws, 128):
        stop = min(begin+128, draws)
        starts = rng.integers(n, size=(stop-begin, blocks))
        indices = ((starts[..., None] + np.arange(block_length)) % n).reshape(stop-begin, -1)[:, :n]
        yield begin, stop, indices


def _ratios(x):
    # x is (..., calendar rows, two strategy columns); paired NaNs retained.
    n = np.isfinite(x).sum(axis=-2)
    mean = np.nansum(x, axis=-2) / n
    centered = x - np.expand_dims(mean, -2)
    sd = np.sqrt(np.nansum(centered**2, axis=-2) / (n-1))
    downside = np.sqrt(np.nansum(np.minimum(x, 0)**2, axis=-2) / n)
    with np.errstate(divide='ignore', invalid='ignore'):
        sharpe = np.where(sd>1e-14, mean/sd*np.sqrt(252), np.nan)
        sortino = np.where(downside>1e-14, mean/downside*np.sqrt(252), np.nan)
    return np.stack([sharpe, sortino], axis=-1)


def paired_ratio_bootstrap(values, block_length=63, draws=6000, seed=20261204, confidence=.95):
    """Paired block percentile inference for cash-excess Sharpe/Sortino.

    Two columns: candidate then comparator. NaN rows must match across both.
    This is NOT the studentized Ledoit-Wolf test. It conditions on the realized
    strategies; it does not refit models or correct prior model selection.
    Zero variance/downside implies undefined ratios and is explicitly retained.
    """
    x = np.asarray(values, dtype=float)
    if x.ndim!=2 or x.shape[1]!=2 or np.isinf(x).any() or len(x)<3:
        raise ValueError('Need paired two-column calendar excess returns')
    if not np.array_equal(np.isnan(x[:,0]), np.isnan(x[:,1])):
        raise ValueError('Strategies must have identical missing-date masks')
    if np.isfinite(x[:,0]).sum()<3 or not isinstance(block_length,int) or not 1<=block_length<=len(x):
        raise ValueError('Insufficient observations or invalid block length')
    if not isinstance(draws,int) or draws<2 or not 0<confidence<1:
        raise ValueError('Invalid draws or confidence')
    observed = _ratios(x)
    estimates = np.empty((draws,2,2))
    for begin,stop,indices in _circular_blocks(len(x),block_length,draws,seed):
        estimates[begin:stop] = _ratios(x[indices])
    difference = observed[0]-observed[1]
    delta = estimates[:,0]-estimates[:,1]
    tail = (1-confidence)/2
    interval = np.nanquantile(delta,[tail,1-tail],axis=0).T
    # Center the bootstrap distribution at the observed difference for a null
    # tail diagnostic. CI evidence remains primary; this is not an exact p-value.
    centered = delta-difference
    p = (1+np.sum(np.abs(centered)>=np.abs(difference),axis=0))/(1+np.isfinite(delta).sum(axis=0))
    return dict(observed=observed,difference=difference,interval=interval,
                difference_draws=delta,centered_two_sided_p=p,
                finite_draws=np.isfinite(delta).sum(axis=0))


def paired_forecast_loss_test(differences, block_length=63, draws=6000,
                              seed=20261204, alpha=.05):
    """One-sided centered block-bootstrap test of mean loss difference < 0.

    Differences are candidate minus benchmark on the FULL forecast calendar;
    keep NaN gaps. Reports a basic one-sided upper bound and approximate null
    tail p-value. Uses paired_block_mean; not an exact finite-sample test and
    does not incorporate model-refitting or model-selection uncertainty.
    """
    if not 0 < alpha < .5:
        raise ValueError('Need a one-sided significance level between zero and .5')
    x = np.asarray(differences, float)
    if x.ndim != 1:
        raise ValueError('Need one loss difference per original calendar row')
    result = paired_block_mean(x[:, None], block_length=block_length, draws=draws,
                               seed=seed, confidence=1-alpha)
    observed = float(result['mean'][0])
    centered = result['draws'][:, 0]-observed
    finite = centered[np.isfinite(centered)]
    upper = float(observed-np.quantile(finite, alpha))
    p = float((1+np.sum(finite <= observed))/(1+len(finite)))
    return dict(mean_difference=observed, upper_bound=upper, p_value=p,
                reject_h0=bool(observed < 0 and upper < 0), n=int(np.isfinite(x).sum()),
                calendar_rows=len(x), finite_draws=len(finite), block_length=block_length,
                draws=draws, alpha=alpha, seed=seed)
