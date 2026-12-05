"""Walk-forward Top-3 selection on the quarterly schedule (pure functions; no engine, no future data).

Decision dates: the last London session on or before the 15th of March, June, September and December. The regime at a decision is the
sealed run's label of that session (stamped 13:30 UTC on its own date, before the close). Ranking uses only returns up to and including
the decision session; each historical return is attributed to the label of the PRIOR session (the regime that was in force when the
position was held). An ETF is rankable in a regime only with >= MIN_OBS such sessions spread over >= MIN_EPISODES label episodes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

REGIMES = ["GOLDILOCKS", "OVERHEATING", "STAGFLATION", "EARLY_RECESSION", "LATE_RECESSION"]
ANN = 252
MIN_OBS = 126
MIN_EPISODES = 3
K = 3
STATIC_MIN_HISTORY = 756
DECISION_MONTHS = (3, 6, 9, 12)
DECISION_DAY = 15


def decision_dates(calendar, first, last):
    out = []
    for y in range(first.year, last.year + 1):
        for m in DECISION_MONTHS:
            target = pd.Timestamp(y, m, DECISION_DAY)
            ok = calendar[calendar <= target]
            if len(ok) and first <= ok[-1] <= last and ok[-1] not in out:
                out.append(ok[-1])
    return out


def _prior_label(regime):
    return regime.shift(1)


def stats_at(decision, hist_ret, hist_cash, hist_regime, regime):
    """Per-ETF statistics in `regime`, from returns up to and including `decision` only."""
    r = hist_ret.loc[:decision]
    cash = hist_cash.loc[:decision]
    lab = hist_regime.loc[:decision]
    gov = _prior_label(lab)                                   # label in force during each session's return
    runs = (lab != lab.shift()).cumsum()                      # episode id of the prior label
    ep = runs.shift(1)
    m = (gov == regime).to_numpy()
    x = r[m].sub(cash[m], axis=0)
    n = x.notna().sum()
    mean = x.mean() * ANN
    sd = x.std(ddof=1) * np.sqrt(ANN)
    episodes = pd.Series({c: ep[m][x[c].notna().to_numpy()].nunique() for c in x.columns})
    t = pd.DataFrame({"n": n, "episodes": episodes, "ann_excess": mean, "sharpe": mean / sd})
    return t[(t.n >= MIN_OBS) & (t.episodes >= MIN_EPISODES)].dropna()


def first_eligible_decision(dates, hist_ret, hist_cash, hist_regime):
    for d in dates:
        lab = hist_regime.loc[:d]
        gov = lab.shift(1)
        runs = (lab != lab.shift()).cumsum().shift(1)
        if all((gov == r).sum() >= MIN_OBS and runs[gov == r].nunique() >= MIN_EPISODES for r in REGIMES):
            return d
    raise RuntimeError("no eligible decision date")


def pick(table, metric):
    return list(table.sort_values([metric, "n"], ascending=[False, False]).head(K).index)


def static_selection(start, hist_ret, hist_cash):
    r = hist_ret.loc[:start].sub(hist_cash.loc[:start], axis=0)
    ok = r.columns[r.notna().sum() >= STATIC_MIN_HISTORY]
    mean = r[ok].mean() * ANN
    sharpe = mean / (r[ok].std(ddof=1) * np.sqrt(ANN))
    return {"sharpe": list(sharpe.sort_values(ascending=False).head(K).index), "return": list(mean.sort_values(ascending=False).head(K).index)}


def build_schedule(dates, hist_ret, hist_cash, hist_regime, spx):
    """Returns {portfolio: [(decision_date, regime, {asset: weight})]} and a ranking audit table."""
    start = dates[0]
    static = static_selection(start, hist_ret, hist_cash)
    sched = {"A": [(start, hist_regime.loc[start], {spx: 1.0})], "B": [], "C": [], "D": [], "D2": []}
    audit = []
    for d in dates:
        regime = hist_regime.loc[d]
        t = stats_at(d, hist_ret, hist_cash, hist_regime, regime)
        for key, metric in (("B", "ann_excess"), ("C", "sharpe")):
            s = pick(t, metric)
            sched[key].append((d, regime, {a: 1 / K for a in s}))
            for rank, a in enumerate(t.sort_values(metric, ascending=False).head(10).index, 1):
                audit.append({"decision": d, "regime": regime, "portfolio": key, "rank": rank, "asset": a, **t.loc[a].to_dict()})
        sched["D"].append((d, regime, {a: 1 / K for a in static["sharpe"]}))
        sched["D2"].append((d, regime, {a: 1 / K for a in static["return"]}))
    return sched, pd.DataFrame(audit), static


def leakage_check(dates, hist_ret, hist_cash, hist_regime, sample=6):
    """The selection at a date must not change when every later observation is removed."""
    bad = []
    for d in list(dates)[:: max(1, len(dates) // sample)]:
        r = hist_regime.loc[d]
        full = stats_at(d, hist_ret, hist_cash, hist_regime, r)
        cut = stats_at(d, hist_ret.loc[:d], hist_cash.loc[:d], hist_regime.loc[:d], r)
        if pick(full, "sharpe") != pick(cut, "sharpe") or pick(full, "ann_excess") != pick(cut, "ann_excess"):
            bad.append(d)
    return bad
