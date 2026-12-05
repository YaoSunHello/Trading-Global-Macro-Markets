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
    rng = np.random.default_rng(seed)
    blocks = int(np.ceil(n / block_length))
    estimates = np.full((draws, columns), np.nan)
    # Batches bound memory even for long daily histories.
    for begin in range(0, draws, 128):
        stop = min(begin+128, draws)
        starts = rng.integers(n, size=(stop-begin, blocks))
        indices = ((starts[..., None] + np.arange(block_length)) % n).reshape(stop-begin, -1)[:, :n]
        sample = x[indices]
        count = np.isfinite(sample).sum(axis=1)
        estimates[begin:stop] = np.divide(np.nansum(sample, axis=1), count,
                                         out=np.full((stop-begin, columns), np.nan), where=count>0)
    tail = (1-confidence)/2
    intervals = np.nanquantile(estimates, [tail, 1-tail], axis=0).T
    return dict(mean=np.nanmean(x, axis=0), interval=intervals, draws=estimates)
