"""Regime Top-3 rotation vs S&P 500 buy-and-hold (GBP, total return, walk-forward, net of costs).

    PYTHONPATH=src:. python3 -m research.market_regime.regime_top3_backtest

READ-ONLY on the sealed run research/market_regime/actual_runs/20261125T231059Z-6fbd7372 (35 verified ETFs, regime labels with their
execution timing) and on data/macrodb.duckdb (FX.EURUSD.ECB_REF, FX.EURGBP.ECB_REF, GBP.CASH.SONIA). Writes a new timestamped folder.
No detector, label, ETF-universe or scoring change. Parameters below are frozen before any result is computed (config.json is
written first).

Conventions (see RESULTS.md for the full list):
  * GBP total return from the run's adjusted-close levels; USD lines / GBPUSD, EUR lines x EURGBP (ECB 14:15 CET reference).
  * Position for a session is set at the previous close for the regime that governs that session (the sealed run's own timing map,
    i.e. the first tradable close after the label is known). A rebalance happens only when the governing regime changes.
  * Ranking at a rebalance uses only sessions that ended before it, in the same regime, with >= MIN_OBS sessions and >= MIN_EPISODES
    distinct episodes for the asset. Ranking metric: annualised GBP excess return (return) or Sharpe, both against SONIA.
  * Evaluation starts when every one of the five regimes has the minimum history, so portfolios B/C are fully invested throughout.
  * src/signal_backtest's Backtrader engine needs OHLC next-open bars; the run provides adjusted closes only, so this study uses a
    close-to-close weight simulator and reuses the engine's declared cost defaults (10 bp commission + 10 bp slippage per side).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from signal_backtest.execution import ExecutionSpec

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "research/market_regime/actual_runs/20261125T231059Z-6fbd7372"
DB = ROOT / "data/macrodb.duckdb"
REGIMES = ["GOLDILOCKS", "OVERHEATING", "STAGFLATION", "EARLY_RECESSION", "LATE_RECESSION"]
ANN = 252
MIN_OBS = 126            # sessions of same-regime history an asset needs to be rankable
MIN_EPISODES = 3         # distinct regime episodes inside that history
K = 3
CAPITAL = 100_000.0
_ex = ExecutionSpec()
COST = _ex.commission_fraction + _ex.slippage_fraction    # one-way fraction of traded notional (0.002)
COST_SENS = [0.0, 0.0005, 0.001, COST]
STATIC_MIN_HISTORY = 756  # sessions before the evaluation start an asset needs to enter the static training selection
STATIC_REBAL = "annual"   # first session of each year
SPX = "ETF01"
PLACEBO_DRAWS = 500
BOOT_DRAWS = 2000
BOOT_BLOCK = 21
SEED = 20261202


# ---------------------------------------------------------------- data -----------------------------------------------------------
def load():
    ident = pd.read_csv(RUN / "identities.csv").set_index("instrument_id")
    iv = pd.read_parquet(RUN / "intervals.parquet", columns=["instrument_id", "variant", "end_date", "regime", "label_valid"])
    iv = iv[(iv.variant == "base") & iv.label_valid]
    ids = sorted(iv.instrument_id.unique())
    reg = iv.groupby("end_date").regime.agg(lambda s: s.mode()[0]).sort_index()
    reg.index = pd.to_datetime(reg.index)
    levels = {}
    for i in ids:
        p = pd.read_parquet(RUN / f"inputs/{i}_prices.parquet", columns=["observation_date", "level", "bar_status"])
        p = p[p.level.notna()]
        levels[i] = p.assign(observation_date=pd.to_datetime(p.observation_date)).drop_duplicates("observation_date", keep="last").set_index("observation_date").level
    con = duckdb.connect(str(DB), read_only=True)
    q = lambda s: con.sql(f"select observation_date d, value v from silver_observation where series_id='{s}'").df().assign(d=lambda x: pd.to_datetime(x.d)).set_index("d").v.sort_index()  # noqa: E731
    eurusd, eurgbp, sonia = q("FX.EURUSD.ECB_REF"), q("FX.EURGBP.ECB_REF"), q("GBP.CASH.SONIA")
    con.close()
    return ident, ids, reg, levels, eurusd, eurgbp, sonia


def build_panel(ident, ids, reg, levels, eurusd, eurgbp, sonia):
    cal = reg.index
    gbpusd = (eurusd / eurgbp).dropna()
    fx_usd = (1 / gbpusd).reindex(cal.union(gbpusd.index)).ffill().reindex(cal)       # GBP per USD
    fx_eur = eurgbp.reindex(cal.union(eurgbp.index)).ffill().reindex(cal)             # GBP per EUR
    gbp = {}
    for i in ids:
        lv = levels[i].reindex(cal.union(levels[i].index)).ffill(limit=5).reindex(cal)
        lv[lv.index < levels[i].index.min()] = np.nan
        cur = ident.loc[i, "currency"]
        gbp[i] = lv * (fx_usd if cur == "USD" else fx_eur if cur == "EUR" else 1.0)
    L = pd.DataFrame(gbp)
    ret = L.pct_change(fill_method=None)
    # SONIA accrual: fixing available two sessions earlier, ACT/365 over the calendar-day gap
    rate = (sonia.reindex(cal.union(sonia.index)).ffill().reindex(cal).shift(2) / 100)
    gap = pd.Series(cal, index=cal).diff().dt.days
    cash = (rate * gap / 365).fillna(0.0)
    cash.iloc[0] = 0.0
    ret = ret.iloc[1:]
    return ret, cash.loc[ret.index], reg.loc[ret.index], gbpusd


# ---------------------------------------------------------------- ranking ----------------------------------------------------------
def episodes(reg):
    return (reg != reg.shift()).cumsum()


def eval_start(reg):
    """First session at which every regime has >= MIN_OBS past sessions in >= MIN_EPISODES episodes (labels only; no returns)."""
    ep = episodes(reg)
    for pos in range(len(reg)):
        past = reg.iloc[:pos]
        pe = ep.iloc[:pos]
        if all((past == r).sum() >= MIN_OBS and pe[past == r].nunique() >= MIN_EPISODES for r in REGIMES):
            return reg.index[pos]
    raise RuntimeError("no start date")


class Ranker:
    def __init__(self, exc, reg):
        self.exc, self.reg, self.ep = exc, reg, episodes(reg)
        self._cache = {}

    def table(self, pos, regime):
        if (pos, regime) not in self._cache:
            self._cache[(pos, regime)] = self._table(pos, regime)
        return self._cache[(pos, regime)]

    def _table(self, pos, regime):
        """Per-asset stats on sessions strictly before position `pos` whose governing regime was `regime`."""
        m = (self.reg.iloc[:pos] == regime).to_numpy()
        x = self.exc.iloc[:pos][m]
        n = x.notna().sum()
        mean = x.mean() * ANN
        sd = x.std(ddof=1) * np.sqrt(ANN)
        eps = pd.Series({c: self.ep.iloc[:pos][m][x[c].notna().to_numpy()].nunique() for c in x.columns})
        t = pd.DataFrame({"n": n, "episodes": eps, "ann_excess": mean, "sharpe": mean / sd})
        return t[(t.n >= MIN_OBS) & (t.episodes >= MIN_EPISODES)].dropna()


def pick(table, metric):
    return list(table.sort_values([metric, "n"], ascending=[False, False]).head(K).index)


# ---------------------------------------------------------------- simulation ------------------------------------------------------
def simulate(ret, cash, target_fn, cost, start, rebal_dates=None):
    """target_fn(pos)->dict asset->weight (remainder in cash) is called on rebalance sessions. Returns daily net returns, NAV, weights, trades."""
    cols = list(ret.columns)
    idx = ret.index
    pos0 = idx.get_loc(start)
    nav, w = CAPITAL, pd.Series(0.0, index=cols)
    w_cash = 1.0
    rows, wrows, navs, traded_tot, cost_tot = [], [], [], 0.0, 0.0
    for p in range(pos0, len(idx)):
        d = idx[p]
        if rebal_dates(p):
            tgt = pd.Series(0.0, index=cols)
            for a, x in target_fn(p).items():
                tgt[a] = x
            tc = 1 - tgt.sum()
            if p == pos0:
                traded = tgt.sum() * nav                         # initial purchase
            else:
                traded = (tgt - w).abs().sum() * nav                                  # the cash leg is not charged
            fee = cost * traded
            nav -= fee
            traded_tot += traded
            cost_tot += fee
            w, w_cash = tgt, tc
            wrows.append((d, tgt.copy(), tc))
        r = ret.iloc[p].fillna(0.0)
        g = (w * r).sum() + w_cash * cash.iloc[p]
        nav *= 1 + g
        gr = 1 + r
        w = w * gr / (1 + g)
        w_cash = w_cash * (1 + cash.iloc[p]) / (1 + g)
        navs.append((d, nav))
    nav_s = pd.Series(dict(navs))
    return nav_s, wrows, traded_tot, cost_tot


def regime_change(reg, start):
    ch = (reg != reg.shift()).to_numpy()
    p0 = reg.index.get_loc(start)
    return lambda p: p == p0 or ch[p]


def annual_dates(idx, start):
    p0 = idx.get_loc(start)
    yr = idx.year.to_numpy()
    return lambda p: p == p0 or yr[p] != yr[p - 1]


# ---------------------------------------------------------------- metrics ----------------------------------------------------------
def metrics(nav, cash, traded, cost_paid, years):
    r = nav.pct_change().fillna(nav.iloc[0] / CAPITAL - 1)
    ex = r - cash.loc[r.index]
    dd = nav / nav.cummax() - 1
    return {"final_wealth_gbp": nav.iloc[-1], "ann_return": (nav.iloc[-1] / CAPITAL) ** (1 / years) - 1, "ann_vol": r.std(ddof=1) * np.sqrt(ANN),
            "sharpe": ex.mean() / ex.std(ddof=1) * np.sqrt(ANN), "max_drawdown": dd.min(),
            "turnover_per_year": traded / nav.mean() / years, "cost_paid_gbp": cost_paid}


def run_all(ret, cash, reg, start, ranker, cost):
    idx = ret.index
    exc = ranker.exc
    out, W = {}, {}
    # A: S&P 500
    nav, wr, tr, cp = simulate(ret, cash, lambda p: {SPX: 1.0}, cost, start, lambda p: p == idx.get_loc(start))
    out["A S&P 500 buy & hold"] = (nav, tr, cp); W["A"] = wr
    chg = regime_change(reg, start)
    for key, label, metric in (("B", "B Regime Top 3 (return)", "ann_excess"), ("C", "C Regime Top 3 (Sharpe)", "sharpe")):
        def tf(p, metric=metric):
            t = ranker.table(p, reg.iloc[p])
            s = pick(t, metric)
            return {a: 1 / K for a in s}
        nav, wr, tr, cp = simulate(ret, cash, tf, cost, start, chg)
        out[label] = (nav, tr, cp); W[key] = wr
    # D: static, selected on the training window before the evaluation start
    p0 = idx.get_loc(start)
    tr_ex = exc.iloc[:p0]
    ok = tr_ex.columns[tr_ex.notna().sum() >= STATIC_MIN_HISTORY]
    m = tr_ex[ok].mean() * ANN
    sh = m / (tr_ex[ok].std(ddof=1) * np.sqrt(ANN))
    sel = {"sharpe": list(sh.sort_values(ascending=False).head(K).index), "return": list(m.sort_values(ascending=False).head(K).index)}
    for key, label, s in (("D", "D Static Top 3 (Sharpe, training window)", sel["sharpe"]), ("D2", "D2 Static Top 3 (return, training window; supplementary)", sel["return"])):
        nav, wr, tr, cp = simulate(ret, cash, lambda p, s=s: {a: 1 / K for a in s}, cost, start, annual_dates(idx, start))
        out[label] = (nav, tr, cp); W[key] = wr
    return out, W, sel


def stationary_boot(d, draws, block, rng):
    n = len(d)
    x = d.to_numpy()
    res = np.empty(draws)
    for k in range(draws):
        starts = rng.integers(0, n, n // block + 1)
        s = np.concatenate([x[(st + np.arange(block)) % n] for st in starts])[:n]
        res[k] = s.mean() * ANN
    return res


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "research/market_regime/regime_top3_backtest" / stamp
    out.mkdir(parents=True)
    ident, ids, reg, levels, eurusd, eurgbp, sonia = load()
    ret, cash, reg, gbpusd = build_panel(ident, ids, reg, levels, eurusd, eurgbp, sonia)
    exc = ret.sub(cash, axis=0)
    start = eval_start(reg)
    cfg = {"run": RUN.name, "min_obs": MIN_OBS, "min_episodes": MIN_EPISODES, "k": K, "capital": CAPITAL, "cost_one_way": COST,
           "cost_sensitivity": COST_SENS, "static_min_history": STATIC_MIN_HISTORY, "static_rebalance": STATIC_REBAL, "eval_start": str(start.date()),
           "eval_end": str(ret.index[-1].date()), "seed": SEED, "placebo_draws": PLACEBO_DRAWS, "bootstrap_draws": BOOT_DRAWS,
           "bootstrap_block": BOOT_BLOCK, "universe": ids, "fx": "GBPUSD = FX.EURUSD.ECB_REF / FX.EURGBP.ECB_REF; EUR lines x FX.EURGBP.ECB_REF",
           "cash": "GBP.CASH.SONIA, ACT/365, fixing lagged 2 sessions"}
    (out / "config.json").write_text(json.dumps(cfg, indent=2))
    ranker = Ranker(exc, reg)
    years = (ret.index[-1] - start).days / 365.25

    res, W, sel = run_all(ret, cash, reg, start, ranker, COST)
    gross, Wg, _ = run_all(ret, cash, reg, start, ranker, 0.0)
    table = []
    for k, (nav, tr, cp) in res.items():
        m = metrics(nav, cash, tr, cp, years)
        g = metrics(gross[k][0], cash, gross[k][1], 0.0, years)
        table.append({"portfolio": k, **{f"net_{a}": b for a, b in m.items()}, "gross_final_wealth_gbp": g["final_wealth_gbp"], "gross_ann_return": g["ann_return"],
                      "gross_sharpe": g["sharpe"], "gross_max_drawdown": g["max_drawdown"], "gross_ann_vol": g["ann_vol"]})
    T = pd.DataFrame(table)
    T["net_final_vs_spx_gbp"] = T.net_final_wealth_gbp - T.net_final_wealth_gbp.iloc[0]
    T.to_csv(out / "1_comparison.csv", index=False)

    navs = pd.DataFrame({k: v[0] for k, v in res.items()})
    navs.to_csv(out / "2_nav_net.csv")
    pd.DataFrame({k: v[0] for k, v in gross.items()}).to_csv(out / "2_nav_gross.csv")
    # cost sensitivity
    sens = []
    for c in COST_SENS:
        r_, _, _ = run_all(ret, cash, reg, start, ranker, c)
        for k, (nav, tr, cp) in r_.items():
            sens.append({"cost_one_way_bp": c * 1e4, "portfolio": k, **metrics(nav, cash, tr, cp, years)})
    pd.DataFrame(sens).to_csv(out / "3_cost_sensitivity.csv", index=False)

    # weights history
    rows = []
    for k in ("A", "B", "C", "D", "D2"):
        for d, w, c in W[k]:
            for a, x in w[w > 0].items():
                rows.append({"portfolio": k, "date": d.date(), "regime": reg.loc[d], "instrument_id": a, "label": ident.loc[a, "display_label"], "ticker": ident.loc[a, "ticker"], "weight": x})
            if c > 1e-9:
                rows.append({"portfolio": k, "date": d.date(), "regime": reg.loc[d], "instrument_id": "CASH", "label": "GBP cash (SONIA)", "ticker": "", "weight": c})
    pd.DataFrame(rows).to_csv(out / "4_weights_history.csv", index=False)

    # per-regime performance (net daily returns, governing regime)
    rr = navs.pct_change().fillna(0.0)
    rr.iloc[0] = navs.iloc[0] / CAPITAL - 1
    regs = reg.loc[rr.index]
    pr = []
    for k in rr.columns:
        for R in REGIMES + ["ALL"]:
            m = (regs == R) if R != "ALL" else pd.Series(True, index=regs.index)
            x = rr.loc[m, k]
            e = x - cash.loc[x.index]
            ex_spx = x - rr.loc[m, rr.columns[0]]
            pr.append({"portfolio": k, "regime": R, "sessions": len(x), "ann_return": (1 + x).prod() ** (ANN / len(x)) - 1, "ann_vol": x.std(ddof=1) * np.sqrt(ANN),
                       "sharpe": e.mean() / e.std(ddof=1) * np.sqrt(ANN), "cumulative_return": (1 + x).prod() - 1, "ann_excess_vs_spx": ex_spx.mean() * ANN})
    pd.DataFrame(pr).to_csv(out / "5_by_regime.csv", index=False)

    # significance: block bootstrap of annualised net excess return vs S&P 500, and random-pick placebo
    rng = np.random.default_rng(SEED)
    boot = []
    for k in rr.columns[1:]:
        d = rr[k] - rr[rr.columns[0]]
        b = stationary_boot(d, BOOT_DRAWS, BOOT_BLOCK, rng)
        boot.append({"portfolio": k, "ann_excess_vs_spx": d.mean() * ANN, "ci95_low": np.quantile(b, .025), "ci95_high": np.quantile(b, .975), "share_boot_draws_positive": (b > 0).mean()})
    pd.DataFrame(boot).to_csv(out / "6_bootstrap_excess_vs_spx.csv", index=False)

    chg = regime_change(reg, start)
    plc = []
    for k in range(PLACEBO_DRAWS):
        def tf(p):
            t = ranker.table(p, reg.iloc[p])
            return {a: 1 / K for a in rng.choice(t.index.to_numpy(), K, replace=False)}
        nav, _, tr, cp = simulate(ret, cash, tf, COST, start, chg)
        m = metrics(nav, cash, tr, cp, years)
        plc.append({"draw": k, "final_wealth_gbp": m["final_wealth_gbp"], "ann_return": m["ann_return"], "sharpe": m["sharpe"], "max_drawdown": m["max_drawdown"]})
    P = pd.DataFrame(plc)
    P.to_csv(out / "7_random_top3_placebo.csv", index=False)

    # data quality / coverage
    cov = pd.DataFrame({"first_return": ret.apply(lambda s: s.first_valid_index()), "sessions": ret.notna().sum()})
    cov["ticker"] = ident.loc[cov.index, "ticker"]
    cov["currency"] = ident.loc[cov.index, "currency"]
    cov.to_csv(out / "8_universe_coverage.csv")
    fx = gbpusd.loc[ret.index[0]:]
    json.dump({"static_selection": sel, "gbpusd_first": [str(fx.index[0].date()), float(fx.iloc[0])], "gbpusd_last": [str(fx.index[-1].date()), float(fx.iloc[-1])],
               "ranked_assets_at_start": {R: len(ranker.table(ret.index.get_loc(start), R)) for R in REGIMES},
               "regime_sessions_in_eval": regs.value_counts().to_dict(), "placebo_summary": P.describe().to_dict()}, open(out / "9_notes.json", "w"), indent=2, default=str)
    print(out)
    return out


if __name__ == "__main__":
    main()
