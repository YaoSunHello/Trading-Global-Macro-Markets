"""Tracking difference (TD) and tracking error (TE) from matched total-return levels.

Conventions (draft, config/etf_screening/research_universe_v1.yaml):
* only dates on which NAV, fund total return and benchmark all exist are used (no forward fill);
* TD = annualised fund return minus annualised benchmark return over the same endpoints (365.25 days);
* TE = sample standard deviation of periodic return differences times sqrt(periods per year);
  weekly and monthly use complete periods only;
* a daily |fund - benchmark| gap above ``spike_threshold`` is treated as a data fault: that day's
  return is left out of BOTH series. Input values are never altered; excluded days are returned.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

PERIODS = {"daily": 252, "weekly": 52, "monthly": 12}
RULES = {"weekly": "W-FRI", "monthly": "ME"}


def align(nav, fund, benchmark):
    """Match fund and benchmark on genuine NAV dates only."""
    dates = fund.index.intersection(benchmark.index).intersection(nav.index).sort_values()
    frame = pd.DataFrame({"fund": fund.reindex(dates), "benchmark": benchmark.reindex(dates)}).dropna()
    if (frame <= 0).any().any():
        raise ValueError("Total-return levels must be positive")
    return frame


def _complete_period_returns(levels, frequency):
    sampled = levels.resample(RULES[frequency]).last().dropna()
    end = levels.index[-1]
    if len(sampled) and len(pd.bdate_range(end + pd.Timedelta(days=1), sampled.index[-1])):
        sampled = sampled.iloc[:-1]
    return sampled.pct_change().dropna()


def tracking_statistics(frame, windows=(1, 3, 5), spike_threshold=0.05, review_threshold=0.01):
    """Return {'windows': [...], 'excluded': Series, 'review': Series} for an aligned level frame."""
    returns = frame.pct_change().dropna()
    gap = returns["fund"] - returns["benchmark"]
    excluded = gap[gap.abs() > spike_threshold]
    review = gap[(gap.abs() > review_threshold) & (gap.abs() <= spike_threshold)]
    kept = returns.copy()
    kept.loc[excluded.index] = 0.0
    levels = pd.concat([pd.DataFrame(1.0, index=frame.index[:1], columns=frame.columns), (1 + kept).cumprod()])
    daily = returns.drop(excluded.index)
    sampled = {name: _complete_period_returns(levels, name) for name in RULES}
    end, results = frame.index[-1], []
    for years in windows:
        earlier = frame.index[frame.index <= end - pd.DateOffset(years=years)]
        result = {"years": years, "end": end, "start": None, "status": "insufficient_history",
                  "fund_pct": None, "benchmark_pct": None, "td_bp": None, "excluded_days": None}
        result.update({f"te_{name}_bp": None for name in PERIODS})
        result.update({f"n_{name}": 0 for name in PERIODS})
        if len(earlier):
            start = earlier[-1]
            power = 365.25 / (end - start).days
            annual = (levels.loc[end] / levels.loc[start]) ** power - 1
            in_window = daily[daily.index > start]
            result.update(status="ok", start=start, fund_pct=annual["fund"] * 100,
                          benchmark_pct=annual["benchmark"] * 100,
                          td_bp=(annual["fund"] - annual["benchmark"]) * 1e4,
                          excluded_days=int((excluded.index > start).sum()))
            series = {"daily": in_window}
            for name, table in sampled.items():
                series[name] = table.iloc[-PERIODS[name] * years:] if len(table) >= PERIODS[name] * years else table.iloc[:0]
            for name, table in series.items():
                result[f"n_{name}"] = len(table)
                if len(table) > 1:
                    difference = table["fund"] - table["benchmark"]
                    result[f"te_{name}_bp"] = difference.std(ddof=1) * np.sqrt(PERIODS[name]) * 1e4
        results.append(result)
    return {"windows": results, "excluded": excluded, "review": review}


def annualised_to(levels, as_of, years, max_stale_days=7):
    """Annualised % return of a level series (or frame) over ``years`` ending at ``as_of``; None if not covered."""
    last = levels.index[levels.index <= as_of]
    first = levels.index[levels.index <= as_of - pd.DateOffset(years=years)]
    if not len(last) or not len(first) or (as_of - last[-1]).days > max_stale_days:
        return None
    return ((levels.loc[last[-1]] / levels.loc[first[-1]]) ** (1 / years) - 1) * 100


def reconcile_annualised(frame, published):
    """Rebuild issuer-published annualised returns from unaltered levels; differences in basis points."""
    rows = []
    for record in published:
        rebuilt = annualised_to(frame, record["as_of"], record["years"])
        if rebuilt is None:
            continue
        rows.append({**record,
                     "fund_diff_bp": (rebuilt["fund"] - record["fund_pct"]) * 100,
                     "benchmark_diff_bp": (rebuilt["benchmark"] - record["benchmark_pct"]) * 100})
    return rows
