"""Tables, charts and significance checks for a regime_top3_engine run folder.

    PYTHONPATH=src:. python3 -m research.market_regime.regime_top3_engine_report <run folder> [placebo_draws]

Reads the engine's own artifacts (equity_curve, fills, performance.json, positions) plus target_schedule.csv; adds the GBP SONIA excess
Sharpe, per-regime results, a block bootstrap and a random-pick placebo (each placebo draw is a full engine run, written to a temp folder).
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from research.market_regime import regime_top3_engine as eng  # noqa: E402
from research.market_regime import regime_top3_engine_data as ed  # noqa: E402
from research.market_regime import regime_top3_selection as sel  # noqa: E402
from research_reporting import COLORS, SERIES, chart_style, export_chart, register_fonts  # noqa: E402

ANN = 252
REGIMES = sel.REGIMES
MAIN = ["A", "B", "C", "D"]          # D2 selects the same three ETFs as D, so it is identical and not shown separately
NAMES = {"A": "A  S&P 500 buy & hold", "B": "B  Regime Top 3 (return)", "C": "C  Regime Top 3 (Sharpe)", "D": "D  Static Top 3 (Sharpe)"}
COL = {"A": COLORS["ink"], "B": SERIES[0], "C": SERIES[1], "D": SERIES[2]}
SRC = "src/signal_backtest engine runs (Backtrader, next-open fills); Yahoo OHLCV in MacroDB converted to GBP with ECB rates; sealed regime run 20261125T231059Z-6fbd7372"


def load_nav(folder, key, tag):
    e = pd.read_csv(folder / f"{key}_{tag}" / "equity_curve.csv", parse_dates=["timestamp"])
    e["date"] = e.timestamp.dt.tz_convert("Europe/London").dt.tz_localize(None).dt.normalize()
    return e.set_index("date").equity


def metrics(nav, cash, perf, years):
    r = nav.pct_change().dropna()
    ex = r - cash.reindex(r.index).fillna(0.0)
    dd = nav / nav.cummax() - 1
    return {"final_wealth_gbp": nav.iloc[-1], "ann_return": (nav.iloc[-1] / nav.iloc[0]) ** (1 / years) - 1, "ann_vol": r.std(ddof=1) * np.sqrt(ANN),
            "sharpe_vs_sonia": ex.mean() / ex.std(ddof=1) * np.sqrt(ANN), "max_drawdown": dd.min(),
            "turnover_one_way_per_year": perf["one_way_turnover"] / years, "commission_gbp": perf["commission_cost"],
            "slippage_gbp": perf["slippage_cost"], "fills": perf["fill_count"], "order_failures": perf["order_failures"]}


def stationary_boot(d, draws, block, rng):
    n, x = len(d), d.to_numpy()
    out = np.empty(draws)
    for k in range(draws):
        starts = rng.integers(0, n, n // block + 1)
        out[k] = np.concatenate([x[(s + np.arange(block)) % n] for s in starts])[:n].mean() * ANN
    return out


def main(folder, placebo_draws=40):
    folder = Path(folder)
    cfg = json.loads((folder / "config.json").read_text())
    data = ed.build()
    cal = data["calendar"]
    cash = data["cash"]
    cash.index = pd.to_datetime(cash.index)
    prior_reg = data["hist_regime"].shift(1).reindex(cal)
    navs = {(k, t): load_nav(folder, k, t) for k in eng.PORTFOLIOS for t in ("net", "gross")}
    first = navs[("A", "net")].index[0]
    years = (navs[("A", "net")].index[-1] - first).days / 365.25
    rows = []
    for k in MAIN:
        perf = json.loads((folder / f"{k}_net" / "performance.json").read_text())
        m = metrics(navs[(k, "net")], cash, perf, years)
        g = metrics(navs[(k, "gross")], cash, json.loads((folder / f"{k}_gross" / "performance.json").read_text()), years)
        rows.append({"portfolio": NAMES[k], **{f"net_{a}": b for a, b in m.items() if a not in ("commission_gbp", "slippage_gbp")},
                     "gross_final_wealth_gbp": g["final_wealth_gbp"], "gross_ann_return": g["ann_return"], "gross_sharpe": g["sharpe_vs_sonia"],
                     "gross_max_drawdown": g["max_drawdown"], "commission_gbp": m["commission_gbp"], "slippage_gbp": m["slippage_gbp"],
                     "total_cost_gbp": m["commission_gbp"] + m["slippage_gbp"]})
    T = pd.DataFrame(rows)
    T["net_final_vs_sp500_gbp"] = T.net_final_wealth_gbp - T.net_final_wealth_gbp.iloc[0]
    T["gross_final_vs_sp500_gbp"] = T.gross_final_wealth_gbp - T.gross_final_wealth_gbp.iloc[0]
    T.to_csv(folder / "1_comparison.csv", index=False)
    pd.DataFrame({k: navs[(k, "net")] for k in MAIN}).to_csv(folder / "2_nav_net.csv")
    pd.DataFrame({k: navs[(k, "gross")] for k in MAIN}).to_csv(folder / "2_nav_gross.csv")

    # per-regime, net daily returns, regime = prior-session label
    rets = pd.DataFrame({k: navs[(k, "net")].pct_change() for k in MAIN}).dropna()
    reg = prior_reg.reindex(rets.index)
    pr = []
    for k in MAIN:
        for R in REGIMES + ["ALL"]:
            m = (reg == R) if R != "ALL" else pd.Series(True, index=reg.index)
            x = rets.loc[m, k]
            e = x - cash.reindex(x.index).fillna(0.0)
            pr.append({"portfolio": NAMES[k], "regime": R, "sessions": len(x), "ann_return": (1 + x).prod() ** (ANN / len(x)) - 1, "ann_vol": x.std(ddof=1) * np.sqrt(ANN),
                       "sharpe_vs_sonia": e.mean() / e.std(ddof=1) * np.sqrt(ANN), "cumulative_return": (1 + x).prod() - 1,
                       "ann_excess_vs_sp500": (x - rets.loc[m, "A"]).mean() * ANN})
    pd.DataFrame(pr).to_csv(folder / "5_by_regime.csv", index=False)

    # bootstrap of annualised net excess return vs the S&P 500 portfolio
    rng = np.random.default_rng(20261202)
    bt = []
    for k in MAIN[1:]:
        d = rets[k] - rets["A"]
        b = stationary_boot(d, 2000, 21, rng)
        bt.append({"portfolio": NAMES[k], "ann_excess_vs_sp500": d.mean() * ANN, "ci95_low": np.quantile(b, .025), "ci95_high": np.quantile(b, .975), "share_draws_positive": (b > 0).mean()})
    pd.DataFrame(bt).to_csv(folder / "6_bootstrap_excess_vs_sp500.csv", index=False)

    # weights actually held (engine positions, at each close)
    wrows = []
    for k in MAIN:
        p = pd.read_csv(folder / f"{k}_net" / "positions.csv", parse_dates=["timestamp"])
        p["date"] = p.timestamp.dt.tz_convert("Europe/London").dt.tz_localize(None).dt.normalize()
        w = p.pivot(index="date", columns="asset_id", values="actual_weight")
        w = w.loc[:, (w.abs().sum() > 0)]
        w["CASH"] = 1 - w.sum(axis=1)
        w.to_csv(folder / f"4_weights_held_{k}.csv")
        wrows.append(w)

    # random-pick placebo through the same engine (net), same decision dates and regimes
    hr, hc, hg = data["hist_returns"], data["hist_cash"], data["hist_regime"]
    dates = [pd.Timestamp(d) for d in sorted(set(pd.read_csv(folder / "target_schedule.csv").decision))]
    prng = np.random.default_rng(20261203)
    plc = []
    tmp = Path(tempfile.mkdtemp())
    tables = {d: sel.stats_at(d, hr, hc, hg, hg.loc[d]) for d in dates}
    for n in range(placebo_draws):
        sched = [(d, hg.loc[d], {a: 1 / sel.K for a in prng.choice(tables[d].index.to_numpy(), sel.K, replace=False)}) for d in dates]
        res = eng.run_portfolio_engine(tmp / f"p{n}", "B", sched, data, eng.SPEC_NET, "net")
        nv = res["outputs"]["equity_curve"].set_index("timestamp").equity
        nv.index = nv.index.tz_convert("Europe/London").tz_localize(None).normalize()
        mm = metrics(nv, cash, res["performance"], years)
        plc.append({"draw": n, "final_wealth_gbp": mm["final_wealth_gbp"], "ann_return": mm["ann_return"], "sharpe_vs_sonia": mm["sharpe_vs_sonia"], "max_drawdown": mm["max_drawdown"]})
        shutil.rmtree(tmp / f"p{n}", ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)
    P = pd.DataFrame(plc)
    P.to_csv(folder / "7_random_top3_placebo.csv", index=False)

    # charts
    register_fonts(ROOT / "assets/fonts")
    nav = pd.DataFrame({k: navs[(k, "net")] for k in MAIN})
    asof = str(nav.index[-1].date())
    with chart_style():
        f, ax = plt.subplots(figsize=(10, 5))
        for k in MAIN:
            ax.plot(nav.index, nav[k] / 1e3, color=COL[k], lw=1.6 if k == "A" else 1.2, label=NAMES[k])
        ax.set_title("£100,000 invested: net wealth, GBP total return, quarterly rebalance"); ax.set_ylabel("£ thousand"); ax.legend(loc="upper left")
        export_chart(f, folder / "chart1_wealth_net.png", source=SRC, as_of=asof); plt.close(f)
        f, ax = plt.subplots(figsize=(10, 5))
        for k in MAIN[1:]:
            ax.plot(nav.index, (nav[k] - nav["A"]) / 1e3, color=COL[k], label=NAMES[k])
        ax.axhline(0, color=COLORS["slate"], lw=.6); ax.set_title("Net wealth minus S&P 500 buy & hold"); ax.set_ylabel("£ thousand"); ax.legend(loc="lower left")
        export_chart(f, folder / "chart2_excess_wealth_vs_sp500.png", source=SRC, as_of=asof); plt.close(f)
        f, ax = plt.subplots(figsize=(10, 5))
        for k in MAIN:
            ax.plot(nav.index, (nav[k] / nav[k].cummax() - 1) * 100, color=COL[k], label=NAMES[k], lw=1.1)
        ax.set_title("Drawdown from previous peak (net)"); ax.set_ylabel("%"); ax.legend(loc="lower left")
        export_chart(f, folder / "chart3_drawdown.png", source=SRC, as_of=asof); plt.close(f)
        tick = data["ident"].ticker
        pal = list(SERIES) + ["#8E9AAF", "#C9A97A", "#B0525C", "#1F6FA8", "#7BC6B0", "#A8A0D8", "#E6C27A", "#5B6B7D", "#90D5FF", "#E38DA6", "#2F4B7C", "#A05195", "#F95D6A", "#FF7C43", "#003F5C"]
        for k, w in zip(MAIN, wrows):
            if k == "A":
                continue
            order = w.sum().sort_values(ascending=False).index
            f, ax = plt.subplots(figsize=(10, 5))
            ax.stackplot(w.index, [w[o].clip(lower=0) * 100 for o in order], labels=[tick.get(o, "Cash") for o in order], colors=[pal[i % len(pal)] if o != "CASH" else COLORS["linen"] for i, o in enumerate(order)])
            ax.set_ylim(0, 100); ax.set_ylabel("% of portfolio"); ax.set_title(f"Portfolio {k}: weights actually held")
            ax.legend(ncol=6, loc="upper center", bbox_to_anchor=(.5, -.08), fontsize=6.5)
            export_chart(f, folder / f"chart4_weights_{k}.png", source=SRC, as_of=asof); plt.close(f)
        R = pd.read_csv(folder / "5_by_regime.csv"); R = R[R.regime != "ALL"]
        f, axs = plt.subplots(1, 2, figsize=(11, 4.6))
        for ax, (m, t) in zip(axs, (("ann_return", "Annualised return in each regime (net)"), ("sharpe_vs_sonia", "Sharpe in each regime (net, vs SONIA)"))):
            x = np.arange(len(REGIMES))
            for i, k in enumerate(MAIN):
                v = [R[(R.portfolio == NAMES[k]) & (R.regime == r)][m].iloc[0] * (100 if m == "ann_return" else 1) for r in REGIMES]
                ax.bar(x + (i - 1.5) * .2, v, .2, color=COL[k], label=NAMES[k])
            ax.set_xticks(x); ax.set_xticklabels([r.replace("_", "\n").title() for r in REGIMES], fontsize=7.5); ax.set_title(t); ax.axhline(0, color=COLORS["slate"], lw=.6)
        axs[0].legend(fontsize=7)
        export_chart(f, folder / "chart5_by_regime.png", source=SRC, as_of=asof); plt.close(f)
    notes = {"placebo": P.describe().round(4).to_dict(), "placebo_percentile_B": float((P.final_wealth_gbp < T.net_final_wealth_gbp.iloc[1]).mean()),
             "placebo_percentile_C": float((P.final_wealth_gbp < T.net_final_wealth_gbp.iloc[2]).mean()),
             "placebo_draws_above_sp500": int((P.final_wealth_gbp > T.net_final_wealth_gbp.iloc[0]).sum()), "years": years, "first_decision_close": str(first.date()), "last_bar": asof}
    (folder / "9_notes.json").write_text(json.dumps(notes, indent=2))
    print(T.round(4).T.to_string()); print(pd.DataFrame(bt).round(4).to_string()); print(notes)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40)
