"""Total-return construction from unadjusted NAV: share splits and reinvested distributions."""
from __future__ import annotations

import pandas as pd


def detect_splits(nav, shares, move=0.4, tolerance=0.02):
    """Find splits confirmed by BOTH the NAV jump and the share count.

    Returns {effective date: factor} where factor is new shares per old share (below 1 for a reverse
    split). A large NAV move without a matching share-count change is not treated as a split.
    """
    splits = {}
    ratio = nav / nav.shift(1)
    for date in ratio[(ratio < 1 - move) | (ratio > 1 / (1 - move))].index:
        position = nav.index.get_loc(date)
        previous = nav.index[position - 1]
        implied = nav[previous] / nav[date]
        factor = round(implied) if implied > 1 else 1 / round(1 / implied)
        share_ratio = shares.get(date, float("nan")) / shares.get(previous, float("nan"))
        if factor != 1 and abs(share_ratio / factor - 1) <= tolerance:
            splits[date] = float(factor)
    return splits


def total_return(nav, splits=None, distributions=None):
    """Return (split-adjusted NAV, total-return index starting at 1.0).

    Distributions are per share as paid on their ex-date and reinvested at that date's NAV; an
    ex-date without a NAV moves to the next NAV date. Inputs are not altered.
    """
    adjusted = nav.sort_index().astype(float).copy()
    paid = pd.Series(0.0, index=adjusted.index)
    if distributions is not None:
        for date, amount in distributions.items():
            later = adjusted.index[adjusted.index >= date]
            if len(later) and date >= adjusted.index[0]:
                paid[later[0]] += amount
    for date, factor in sorted((splits or {}).items()):
        before = adjusted.index < date
        adjusted[before] /= factor
        paid[before] /= factor
    growth = ((adjusted + paid) / adjusted.shift(1)).fillna(1.0)
    return adjusted, growth.cumprod()
