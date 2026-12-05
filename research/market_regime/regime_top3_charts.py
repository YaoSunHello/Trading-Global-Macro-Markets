"""Charts for the regime Top-3 vs S&P 500 backtest. Usage: PYTHONPATH=src:. python3 -m research.market_regime.regime_top3_charts <run folder>"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from research_reporting import COLORS, SERIES, chart_style, export_chart, register_fonts  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = "sealed regime run 20261125T231059Z-6fbd7372 (35 ETFs, adjusted-close total return in GBP); MacroDB ECB FX and SONIA"
REG_COLOR = {"GOLDILOCKS": SERIES[2], "OVERHEATING": SERIES[1], "STAGFLATION": SERIES[3], "EARLY_RECESSION": SERIES[0], "LATE_RECESSION": SERIES[4]}
SHORT = {"A": "A  S&P 500", "B": "B  Regime Top 3 (return)", "C": "C  Regime Top 3 (Sharpe)", "D": "D  Static Top 3 (Sharpe)"}


def name(c):
    return SHORT.get(c[0], c) if not c.startswith("D2") else "D2 Static (return)"


def main(folder):
    folder = Path(folder)
    register_fonts(ROOT / "assets/fonts")
    nav = pd.read_csv(folder / "2_nav_net.csv", index_col=0, parse_dates=True)
    nav = nav[[c for c in nav.columns if not c.startswith("D2")]]
    as_of = str(nav.index[-1].date())
    col = {c: s for c, s in zip(nav.columns, [COLORS["ink"], SERIES[0], SERIES[1], SERIES[2]])}
    with chart_style():
        f, ax = plt.subplots(figsize=(10, 5))
        for c in nav:
            ax.plot(nav.index, nav[c] / 1e3, color=col[c], lw=1.6 if c.startswith("A") else 1.2, label=name(c))
        ax.set_title("£100,000 invested: net wealth, GBP total return"); ax.set_ylabel("£ thousand"); ax.legend(loc="upper left")
        export_chart(f, folder / "chart1_wealth_net.png", source=SRC, as_of=as_of); plt.close(f)

        f, ax = plt.subplots(figsize=(10, 5))
        for c in nav.columns[1:]:
            ax.plot(nav.index, (nav[c] - nav.iloc[:, 0]) / 1e3, color=col[c], label=name(c))
        ax.axhline(0, color=COLORS["slate"], lw=.6)
        ax.set_title("Net wealth minus S&P 500 buy & hold"); ax.set_ylabel("£ thousand"); ax.legend(loc="upper left")
        export_chart(f, folder / "chart2_excess_wealth_vs_spx.png", source=SRC, as_of=as_of); plt.close(f)

        f, ax = plt.subplots(figsize=(10, 5))
        for c in nav:
            ax.plot(nav.index, (nav[c] / nav[c].cummax() - 1) * 100, color=col[c], label=name(c), lw=1.1)
        ax.set_title("Drawdown from previous peak (net)"); ax.set_ylabel("%"); ax.legend(loc="lower left")
        export_chart(f, folder / "chart3_drawdown.png", source=SRC, as_of=as_of); plt.close(f)

        W = pd.read_csv(folder / "4_weights_history.csv", parse_dates=["date"])
        lab = W.drop_duplicates("instrument_id").set_index("instrument_id")["ticker"].replace("", "Cash")
        for p, title, fn in (("B", "Portfolio B (return) target weights", "chart4_weights_B.png"), ("C", "Portfolio C (Sharpe) target weights", "chart5_weights_C.png"),
                             ("D", "Portfolio D (static, Sharpe) target weights", "chart6_weights_D.png")):
            w = W[W.portfolio == p].pivot_table(index="date", columns="instrument_id", values="weight", aggfunc="sum").fillna(0)
            w = w.reindex(nav.index.union(w.index)).ffill().loc[nav.index]
            order = w.sum().sort_values(ascending=False).index
            pal = list(SERIES) + ["#8E9AAF", "#C9A97A", "#B0525C", "#1F6FA8", "#7BC6B0", "#A8A0D8", "#E6C27A", "#5B6B7D", "#90D5FF", "#E38DA6"]
            f, ax = plt.subplots(figsize=(10, 5))
            ax.stackplot(w.index, [w[o] * 100 for o in order], labels=[lab[o] for o in order], colors=[pal[i % len(pal)] for i in range(len(order))], step="post")
            ax.set_ylim(0, 100); ax.set_ylabel("% of portfolio"); ax.set_title(title)
            ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(.5, -.08), fontsize=7)
            export_chart(f, folder / fn, source=SRC, as_of=as_of); plt.close(f)

        R = pd.read_csv(folder / "5_by_regime.csv")
        R = R[(R.regime != "ALL") & ~R.portfolio.str.startswith("D2")]
        regimes = list(REG_COLOR)
        f, axs = plt.subplots(1, 2, figsize=(11, 4.6))
        for ax, (m, t) in zip(axs, (("ann_return", "Annualised return in each regime (net)"), ("sharpe", "Sharpe in each regime (net, vs SONIA)"))):
            x = np.arange(len(regimes)); pl = list(R.portfolio.unique())
            for i, p in enumerate(pl):
                v = [R[(R.portfolio == p) & (R.regime == r)][m].iloc[0] * (100 if m == "ann_return" else 1) for r in regimes]
                ax.bar(x + (i - 1.5) * .2, v, .2, color=list(col.values())[i], label=name(p))
            ax.set_xticks(x); ax.set_xticklabels([r.replace("_", "\n").title() for r in regimes], fontsize=7.5); ax.set_title(t); ax.axhline(0, color=COLORS["slate"], lw=.6)
        axs[0].legend(fontsize=7)
        export_chart(f, folder / "chart7_by_regime.png", source=SRC, as_of=as_of); plt.close(f)


if __name__ == "__main__":
    main(sys.argv[1])
