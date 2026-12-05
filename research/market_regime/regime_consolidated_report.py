"""Consolidated investment research report: market regimes and asset-class behaviour (Parts 1 to 5).

    .venv-monthly/bin/python -m research.market_regime.regime_consolidated_report     (repo root, PYTHONPATH=src:.)

Re-uses, unchanged: the sealed regime run and detector (read-only), regime_forward_study / regime_research_data (statistics), the asset-class pages of
regime_research_report.py (Part 2, reached through its extension hooks), and the saved results of the quarterly Top-3 backtest that ran through
src/signal_backtest (Part 4, read-only). New here: the narrative, the detector documentation (Part 1), and a few figures drawn from saved data.
Nothing is re-optimised or re-run. Output: research/market_regime/consolidated_report/<stamp>/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from research.market_regime import regime_forward_study as fs  # noqa: E402
from research.market_regime import regime_research_report as rrr  # noqa: E402
from research_reporting import COLORS, SERIES  # noqa: E402

REGIMES, RL, CL = rrr.REGIMES, rrr.RL, rrr.CL
REG_COLOR = rrr.REG_COLOR
ENGINE = ROOT / "research/market_regime/regime_top3_engine_runs/20261202T152731Z"
FWD = ROOT / "research/market_regime/regime_forward_study/20261202T105832Z"
LABELS = fs.RUN / "inputs/historical_labels.parquet"
PRIOR_RUN = "research/market_regime/regime_top3_backtest/20261202T145605Z"


def pc(v, d=1):
    return f"{v * 100:+.{d}f}%"


def gbp(v):
    return f"£{v:,.0f}"


# ------------------------------------------------------------------------------------------------------------------ helpers
def tagged(D, tag, text):
    """A paragraph that starts with its evidence status, so observation, interpretation and untested claims never blur."""
    D.para(f"{tag}. {text}", size=9.5, width=140)


def card(D, title, rows):
    """One indicator: six labelled lines."""
    lines = {k: D.r.wrap(v, 118, size=8.6) for k, v in rows}
    height = 7 + sum(len(v) for v in lines.values()) * 8.6 * 1.45 / D.r.unit + len(rows) * 1.2
    D.need(height + 2)
    D.r.text(25, D.y, title, size=10.5, role="strong")
    D.y += 6.5
    step = 8.6 * 1.45 / D.r.unit
    for k, _ in rows:
        D.r.text(25, D.y, k.upper(), role="label", size=7, tracking=.5, color="slate")
        for ln in lines[k]:
            D.r.text(55, D.y, ln, size=8.6)
            D.y += step
        D.y += 1.2
    D.r.line(D.y - .4)
    D.y += 3.5


def fig_mm(h, w=160):
    return rrr.fig_size(h, w)


def wtable(D, header, rows, widths, aligns=None, size=8, gap=1.8):
    """Table whose cells wrap inside their column (D.table cannot wrap). Left aligned text unless aligns says 'r'."""
    aligns = aligns or ["l"] * len(header)
    xs, x = [], 25
    for w in widths:
        xs.append(x)
        x += w
    step = size * 1.38 / D.r.unit

    def head():
        for h, x0, w, a in zip(header, xs, widths, aligns):
            D.r.text(x0 + (w - 2 if a == "r" else 0), D.y, h.upper(), role="label", size=7.2, tracking=.5, align="right" if a == "r" else "left")
        D.r.line(D.y + 4.4, color="ink")
        D.y += 6.6

    D.need(30)
    head()
    for cells in rows:
        wrapped = [D.r.wrap(str(c), w - 3, size=size) for c, w in zip(cells, widths)]
        h = max(len(w) for w in wrapped) * step + gap
        if D.y + h > D.LIMIT:
            D.cont()
            head()
        for w, x0, wd, a in zip(wrapped, xs, widths, aligns):
            for i, ln in enumerate(w):
                if a == "r":
                    D.r.number(x0 + wd - 2, D.y + i * step, ln, size=size)
                else:
                    D.r.text(x0, D.y + i * step, ln, size=size)
        D.r.line(D.y + h - .9)
        D.y += h
    D.y += 3


# ------------------------------------------------------------------------------------------------------------------ figures
def architecture_fig():
    fig = plt.figure(figsize=fig_mm(74), facecolor=COLORS["white"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 160)
    ax.set_ylim(0, 74)
    ax.axis("off")
    cols = [("11 market inputs", ["S&P 500", "Nasdaq Composite", "XLY, XLP sector ETFs", "Copper, gold futures", "5-year breakeven", "Brent oil", "VIX, 10-year yield", "Baa credit spread"], COLORS["sky-wash"]),
            ("10 features", ["ln(price / moving", "average) for growth", "and inflation;", "volatility and levels", "for stress; each", "z-scored, clipped", "at ±4"], COLORS["sky-wash"]),
            ("3 axis scores", ["G growth: mean of", "3 blocks", "I inflation: mean of", "2 blocks", "S stress: maximum", "of 4 members"], COLORS["sky-mist"]),
            ("State rules", ["±0.25 dead band", "keeps prior state", "5-session dwell", "before a change", "Stress ON: S > 2", "OFF after 5 days"], COLORS["sky-mist"]),
            ("Output", ["Goldilocks", "Overheating", "Stagflation", "Early recession", "Late recession", "+ stress flag"], COLORS["linen"])]
    w, gap = 29, 3.75
    for k, (head, lines, col) in enumerate(cols):
        x = k * (w + gap)
        ax.add_patch(FancyBboxPatch((x, 9), w, 62, boxstyle="round,pad=0,rounding_size=2", fc=col, ec="none"))
        ax.text(x + w / 2, 65, head, ha="center", va="center", fontsize=7.6, fontweight="semibold", color=COLORS["ink"])
        for j, ln in enumerate(lines):
            ax.text(x + 2, 56 - j * 6.0, ln, ha="left", va="center", fontsize=6.3, color=COLORS["ink"])
        if k < len(cols) - 1:
            ax.annotate("", xy=(x + w + gap - .3, 40), xytext=(x + w + .3, 40), arrowprops=dict(arrowstyle="-|>", color=COLORS["slate"], lw=1))
    ax.text(0, 3.5, "Source: research/market_regime/spec.py and marketregime.py (detector v1.2, semantics 1.2-S1).", fontsize=6, color=COLORS["slate"])
    return fig


def quadrant_fig(lab):
    v = lab[lab["regime"].isin(REGIMES)]
    fig, ax = plt.subplots(figsize=fig_mm(78), facecolor=COLORS["white"])
    for r in REGIMES:
        x = v[v["regime"] == r]
        ax.scatter(x["G"], x["I"], s=5, color=REG_COLOR[r], alpha=.55, linewidths=0, label=RL[r])
    ax.axvspan(-.25, .25, color=COLORS["linen"], alpha=.6, lw=0)
    ax.axhspan(-.25, .25, color=COLORS["linen"], alpha=.6, lw=0)
    ax.axhline(0, color=COLORS["slate"], lw=.5)
    ax.axvline(0, color=COLORS["slate"], lw=.5)
    ax.set_xlim(-3.2, 2.4)
    ax.set_ylim(-3.2, 2.4)
    ax.set_xlabel("Growth score G (higher = stronger market-implied growth)", fontsize=7.5, color=COLORS["slate"])
    ax.set_ylabel("Inflation score I", fontsize=7.5, color=COLORS["slate"])
    ax.tick_params(labelsize=7, colors=COLORS["slate"], length=0)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.text(1.0, 1.9, "Overheating", fontsize=8, color=COLORS["ink"], fontweight="semibold")
    ax.text(1.0, -3.0, "Goldilocks", fontsize=8, color=COLORS["ink"], fontweight="semibold")
    ax.text(-3.1, 1.9, "Stagflation", fontsize=8, color=COLORS["ink"], fontweight="semibold")
    ax.text(-3.1, -3.0, "Early / Late recession", fontsize=8, color=COLORS["ink"], fontweight="semibold")
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.2), ncol=5, fontsize=7, frameon=False, markerscale=2)
    fig.subplots_adjust(left=.09, right=.99, top=.97, bottom=.24)
    return fig


def axes_example_fig(lab, start="2019-06-01", end="2023-03-31"):
    v = lab.loc[start:end]
    fig, axs = plt.subplots(3, 1, figsize=fig_mm(92), facecolor=COLORS["white"], sharex=True)
    run = (v["regime"] != v["regime"].shift()).cumsum()
    for ax, (col, name) in zip(axs, (("G", "Growth G"), ("I", "Inflation I"), ("S", "Stress S"))):
        for _, g in v.groupby(run):
            if g["regime"].iat[0] in REG_COLOR:
                ax.axvspan(g.index[0], g.index[-1] + pd.Timedelta(days=1), color=REG_COLOR[g["regime"].iat[0]], alpha=.22, lw=0)
        ax.plot(v.index, v[col], color=COLORS["ink"], lw=.9)
        ax.axhline(0, color=COLORS["slate"], lw=.4)
        if col == "S":
            ax.axhline(2, color=COLORS["loss"], lw=.7, ls="--")
        else:
            ax.axhline(.25, color=COLORS["slate"], lw=.4, ls=":")
            ax.axhline(-.25, color=COLORS["slate"], lw=.4, ls=":")
        ax.set_title(name, fontsize=8, loc="left", color=COLORS["ink"], fontweight="semibold", pad=2)
        ax.tick_params(labelsize=7, colors=COLORS["slate"], length=0)
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
    for r in REGIMES:
        axs[2].bar([v.index[0]], [0], color=REG_COLOR[r], alpha=.5, label=RL[r])
    axs[2].legend(loc="upper center", bbox_to_anchor=(.5, -.18), ncol=5, fontsize=6.8, frameon=False)
    fig.subplots_adjust(left=.06, right=.99, top=.95, bottom=.15, hspace=.35)
    return fig


def wealth_fig(nav):
    fig, ax = plt.subplots(figsize=fig_mm(72), facecolor=COLORS["white"])
    colors = {"A": COLORS["ink"], "B": SERIES[0], "C": SERIES[1], "D": SERIES[2]}
    names = {"A": "A  S&P 500 buy and hold", "B": "B  Regime Top 3 (return)", "C": "C  Regime Top 3 (Sharpe)", "D": "D  Static Top 3 (Sharpe)"}
    for k in "ABCD":
        ax.plot(nav.index, nav[k] / 1e3, color=colors[k], lw=1.6 if k == "A" else 1.1, label=names[k])
    ax.set_ylabel("£ thousand", fontsize=7.5, color=COLORS["slate"])
    ax.tick_params(labelsize=7, colors=COLORS["slate"], length=0)
    ax.grid(axis="y", color=COLORS["linen"], lw=.5)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(loc="upper left", fontsize=7, frameon=False)
    fig.subplots_adjust(left=.08, right=.99, top=.97, bottom=.09)
    return fig


def drawdown_fig(nav):
    fig, axs = plt.subplots(1, 2, figsize=fig_mm(62), facecolor=COLORS["white"])
    colors = {"A": COLORS["ink"], "B": SERIES[0], "C": SERIES[1], "D": SERIES[2]}
    for k in "BCD":
        axs[0].plot(nav.index, (nav[k] - nav["A"]) / 1e3, color=colors[k], lw=1.1, label=k)
    axs[0].axhline(0, color=COLORS["slate"], lw=.5)
    axs[0].set_title("Net wealth minus S&P 500 portfolio, £ thousand", fontsize=7.8, loc="left", color=COLORS["ink"], fontweight="semibold")
    for k in "ABCD":
        axs[1].plot(nav.index, (nav[k] / nav[k].cummax() - 1) * 100, color=colors[k], lw=1.1, label=k)
    axs[1].set_title("Drawdown from previous peak, %", fontsize=7.8, loc="left", color=COLORS["ink"], fontweight="semibold")
    for ax in axs:
        ax.tick_params(labelsize=7, colors=COLORS["slate"], length=0)
        ax.grid(axis="y", color=COLORS["linen"], lw=.5)
        for s in ax.spines.values():
            s.set_visible(False)
    axs[1].legend(fontsize=7, frameon=False, loc="lower left", ncol=4)
    fig.subplots_adjust(left=.06, right=.99, top=.9, bottom=.1, wspace=.15)
    return fig


def regime_bars_fig(R):
    names = {"A": "S&P 500", "B": "Top 3 return", "C": "Top 3 Sharpe", "D": "Static Top 3"}
    cols = {"A": COLORS["ink"], "B": SERIES[0], "C": SERIES[1], "D": SERIES[2]}
    fig, ax = plt.subplots(figsize=fig_mm(58), facecolor=COLORS["white"])
    x = np.arange(len(REGIMES))
    for i, k in enumerate("ABCD"):
        pr = [n for n in R.portfolio.unique() if n.startswith(k + " ")][0]
        v = [R[(R.portfolio == pr) & (R.regime == r)]["ann_return"].iat[0] * 100 for r in REGIMES]
        ax.bar(x + (i - 1.5) * .2, v, .2, color=cols[k], label=names[k])
    ax.set_xticks(x)
    ax.set_xticklabels([RL[r] for r in REGIMES], fontsize=7.5)
    ax.axhline(0, color=COLORS["slate"], lw=.5)
    ax.set_title("Annualised net return by the regime in force, %", fontsize=8, loc="left", color=COLORS["ink"], fontweight="semibold")
    ax.tick_params(labelsize=7, colors=COLORS["slate"], length=0)
    ax.grid(axis="y", color=COLORS["linen"], lw=.5)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(fontsize=7, frameon=False, ncol=4, loc="upper left")
    fig.subplots_adjust(left=.07, right=.99, top=.88, bottom=.1)
    return fig


# ------------------------------------------------------------------------------------------------------------------ Part 1
def contribution_stats():
    v = pd.read_parquet(LABELS)
    v = v[v["valid"].astype(bool)]
    out = {}
    for k, (c, axis) in {"g_spx": ("g_spx_clipped", "G"), "g_ixic": ("g_ixic_clipped", "G"), "g_cycdef": ("g_cycdef_clipped", "G"), "g_cugold": ("g_cugold_clipped", "G"),
                         "i_breakeven": ("i_breakeven_clipped", "I"), "i_oil": ("i_oil_clipped", "I")}.items():
        out[k] = {"corr": float(v[c].corr(v[axis]))}
    sm = v[["s_vix", "s_rates", "s_oil", "s_credit"]]
    top = sm.idxmax(axis=1)
    st = v["S"] > 2
    for c in sm:
        out[c] = {"corr": float(sm[c].corr(v["S"])), "above2": float((sm[c] > 2).mean()), "max_all": float((top == c).mean()), "max_stress": float((top[st] == c).mean())}
    out["n"] = len(v)
    out["stress_share"] = float(st.mean())
    return out


def part1(D, ctx):
    lab, rs = ctx["lab"], ctx["regime_summary"]
    cs = contribution_stats()
    D.prefix = "Part 1 · "
    # 1.1 economic intuition ---------------------------------------------------------------------------------------------------
    D.page("Economic intuition", "Why five regimes", "Growth and inflation set the macro backdrop; whether growth is still falling or already recovering changes what markets reward.")
    D.para("Markets price two macroeconomic variables above all: how fast the economy is growing and how fast prices are rising. Crossing a strong or weak growth state with a high or low inflation state gives four quadrants. The fifth state comes from splitting weak-growth, low-inflation conditions in two: recession while growth is still deteriorating (early) and recession once growth has begun to recover (late).", size=10)
    rows = [["Goldilocks", "Strong growth, low inflation", "Earnings grow without a policy squeeze. Risk assets are rewarded; bonds have little reason to rally."],
            ["Overheating", "Strong growth, high inflation", "Demand outpaces supply. Pricing power and commodities help; rising yields pressure long bonds."],
            ["Stagflation", "Weak growth, high inflation", "Policy is trapped between growth and prices. Equities and bonds can fall together."],
            ["Early recession", "Weak growth, still deteriorating, low inflation", "Earnings expectations are cut and risk premia rise. Safe government bonds are the usual refuge."],
            ["Late recession", "Weak growth, now improving, low inflation", "The worst is priced; easing policy and falling yields start to lift risk assets from low levels."]]
    wtable(D, ["Regime", "Growth and inflation", "Economic story (our interpretation)"], rows, [26, 50, 84], size=8)
    D.note("The economic story column is interpretation, not a result of this study. The measured behaviour of each exposure in each regime is in Part 2.")
    D.heading("What comes from the book, and what is ours")
    D.para("Willer and Saunders, Trading Global Macro Markets (2026), is the source of the framework. The statements below about the book are taken from our extraction in docs/WILLER_RULE_CATALOG.md (chapters 1 to 6 and 8 to 16 read in full, chapter 7 only in part, 3 of about 318 figures viewed); neither that catalogue nor this report independently verified every quotation or figure.", size=9.5, width=140)
    rows = [["Growth by inflation quadrants, with recession split early / late", "Core framework: risky assets are worst early in recession and best late (P1, P2, chapters 3.1, 15.1)", "Adopted: five states, early / late split by growth against its own recent mean"],
            ["Markets lead the data", "Equities lead ISM by about two months; build from prices, not labour data (P4)", "Adopted: all detector inputs are market prices or market-implied rates"],
            ["Growth gauge", "ISM / PMI and Citi data indices", "Adapted: not available; replaced by equity trend, cyclicals against defensives, copper against gold"],
            ["Trend filters", "200-day moving average for the long trend, 55-day for ratios (section B)", "Adopted: 200 days for prices and breakevens, 55 days for the two ratios"],
            ["Inflation gauge", "Oil leads inflation; breakevens signal the cycle; core CPI above 2.5% (I1, I3, I5)", "Adapted: oil and 5-year breakeven only; CPI is context, not a label input"],
            ["Stress and financial conditions", "Own axis; ten-cluster k-means on seven variables preferred over quadrants (P3)", "Adapted: stress is an overlay flag from four z-scores; no clustering. Rule-based first, clustering left as a later option"],
            ["Stagflation split by Fed hiking", "Gold and TIPS fail only when the Fed is hiking (I7)", "Not implemented: Fed hiking is computed as context but does not change a label"],
            ["Signal timing and windows", "Lag signals one to two days; one-year z for stress, five-year for macro; 2 sigma extremes", "Adopted: data usable before the US open; 252- and 1,260-day z windows; stress threshold 2.0"]]
    wtable(D, ["Concept", "Book finding (as catalogued)", "Our implementation"], rows, [36, 60, 64], size=7.8)
    # book vs ours -----------------------------------------------------------------------------------------------------------------
    D.heading("Where our measured pattern agrees with the book")
    cls = ctx["cls"]
    mine = {k: cls[(cls["asset_class"] == k) & (cls["overlay"] == "all") & cls["regime"].isin(REGIMES)].set_index("regime")["sharpe"] for k in ("equity", "government_bond", "corporate_credit")}
    book = {"S&P 500": [1.0, .3, -.1, .0, 1.45], "US bonds": [.33, -.1, .23, 1.9, .32], "Credit (excess)": [.7, -.05, -.18, -.5, 1.7]}
    pairs = [("equity", "S&P 500", "Regional equity ETFs"), ("government_bond", "US bonds", "Government bond ETFs"), ("corporate_credit", "Credit (excess)", "Corporate credit ETFs")]
    rows = []
    for key, bk, ours in pairs:
        rows.append([bk + " (book)"] + [f"{x:+.2f}" for x in book[bk]])
        rows.append([ours + " (ours)"] + [f"{mine[key][r]:+.2f}" for r in REGIMES])
    D.table(["Sharpe by regime", "Goldi", "Over", "Stag", "Early", "Late"], rows, widths=[58, 20, 20, 20, 20, 20], aligns=["l", "r", "r", "r", "r", "r"], size=8, row=5.4)
    D.note("Book numbers: monthly data since the early 1970s, read off Figure 3.1 / 15.2 with about ±0.1 error (WILLER_RULE_CATALOG section D2). Ours: April 2011 to November 2026, daily, equal-weight class averages (tables/asset_class_by_regime_longest.csv). The two are not the same sample, universe or return definition.")
    tagged(D, "Observed", f"Stagflation is the worst regime for equities and credit in both (equities {mine['equity']['STAGFLATION']:+.2f} here), and Goldilocks is good for equities. The recession columns disagree: the book finds equities flat in early recession and strongest in late recession (Sharpe 1.45), and Treasuries strongest early (1.9); we find equities at {mine['equity']['EARLY_RECESSION']:+.2f} in early recession and {mine['equity']['LATE_RECESSION']:+.2f} in late recession, and bonds modest in both.")
    tagged(D, "Interpretation (untested)", "Our recession labels are built from market prices, so they switch on after equities have already fallen; the days that follow are then a rebound, which flatters early recession and leaves little for late recession. The 2011 to 2026 sample also holds few genuine recessions. We did not test either explanation, and we did not tune the detector to match the book.")
    # 1.2 architecture ------------------------------------------------------------------------------------------------------------------
    D.page("Regime identification", "How the detector works", "Eleven market inputs become three scores; simple state rules turn the scores into one of five regimes and a stress flag.")
    D.chart(architecture_fig(), 66)
    D.para("The detector is rule-based, frozen (version 1.2, semantics 1.2-S1) and was never fitted to ETF returns. It uses only market prices and rates; the labour market, official inflation and the yield curve level are deliberately excluded from labels. Each trading day's label uses data that was usable before the US market open, and performance is paired only with the next close-to-close return.", size=10)
    D.heading("Where it lives")
    for t in ["research/market_regime/spec.py: the eleven detector inputs (INPUTS), the ten features (FEATURES) and every parameter (DetectorSpec: windows 200, 55, 1,260, 252 and 21; dead band 0.25; clip 4; dwell 5; stress threshold 2).",
              "research/market_regime/marketregime.py: feature_values (transformations), detect (axis scores) and classify (state machine). data.py aligns each observation to the time it was actually usable.",
              "research/market_regime/specifications/1.2-S1/spec.json and research_semantics.json: the frozen specification; docs/MARKET_REGIME.md (scope, status), docs/LABEL_REVIEW.md (researcher review, verdict accepted with limitations) and docs/WILLER_RULE_CATALOG.md (source rules).",
              "Sealed run research/market_regime/actual_runs/20261125T231059Z-6fbd7372: inputs/historical_labels.parquet holds every daily label, G, I, S and the ten feature scores used in this report."]:
        D.bullet(t, size=9, width=150)
    # 1.3 indicator cards ----------------------------------------------------------------------------------------------------------
    D.page("Detector indicators", "Growth: four blocks", "The growth score G is the average of three blocks: equity trend (S&P 500 and Nasdaq), cyclicals against defensives, copper against gold.")
    c = cs
    card(D, "1  S&P 500 trend (g_spx)", [
        ("Source", "SPX.close, S&P 500 index, Yahoo ^GSPC (config/catalog.yaml); rule yahoo_midnight."),
        ("Meaning", "The equity market's running verdict on growth. The book finds equities lead ISM by about two months (catalog G1, P4)."),
        ("Transformation", "x = ln(price / 200-day mean). z-score over the last 1,260 valid observations (at least 504), clipped at ±4."),
        ("Signal", "No threshold of its own. Feeds the equity block g_equity = mean(g_spx, g_ixic)."),
        ("Contribution", f"Weight 1/6 of G. Correlation with G across {c['n']:,} labelled sessions: {c['g_spx']['corr']:.2f}."),
        ("Limits", "Restated Yahoo history, availability reconstructed (not point-in-time). Equity prices are both a label input and an asset being studied, so equity returns inside a regime are partly circular.")])
    card(D, "2  Nasdaq Composite trend (g_ixic)", [
        ("Source", "IXIC.close, Nasdaq Composite, Yahoo ^IXIC."),
        ("Meaning", "Growth-sensitive, technology-heavy equity trend; adds a second equity reading."),
        ("Transformation", "Same as the S&P 500: ln(price / 200-day mean), z-score 1,260 days, clip ±4."),
        ("Signal", "Averaged with the S&P 500 into g_equity."),
        ("Contribution", f"Weight 1/6 of G; correlation with G {c['g_ixic']['corr']:.2f}."),
        ("Limits", "Highly correlated with the S&P 500, so the equity block counts essentially one source of information twice. Reconstructed availability.")])
    card(D, "3  Cyclicals against defensives (g_cycdef)", [
        ("Source", "XLY.close and XLP.close, Consumer Discretionary and Consumer Staples Select Sector SPDR ETFs, Yahoo."),
        ("Meaning", "Cyclical sectors outperform defensive ones when growth expectations rise (catalog G10, book 55-day rule)."),
        ("Transformation", "ratio = XLY / XLP; x = ln(ratio / 55-day mean of ratio); z-score 1,260 days; clip ±4."),
        ("Signal", "Own block of G, no separate threshold."),
        ("Contribution", f"Weight 1/3 of G; correlation with G {c['g_cycdef']['corr']:.2f}."),
        ("Limits", "Two sector funds stand in for the book's cyclical / defensive index, which we could not identify; adjusted prices are restated.")])
    card(D, "4  Copper against gold (g_cugold)", [
        ("Source", "HG.close and GC.close, Yahoo continuous front futures HG=F (copper) and GC=F (gold)."),
        ("Meaning", "Copper is industrial demand; gold is a safe haven. A rising ratio is read as growth strengthening (catalog G11)."),
        ("Transformation", "ratio = HG / GC; x = ln(ratio / 55-day mean of ratio); z-score 1,260 days; clip ±4. Fixed unit scaling cancels in the trend distance."),
        ("Signal", "Own block of G, no separate threshold."),
        ("Contribution", f"Weight 1/3 of G; correlation with G {c['g_cugold']['corr']:.2f}, the lowest of the growth blocks."),
        ("Limits", "Unadjusted continuous futures with roll gaps; reconstructed availability; not tradable as an ETF.")])
    D.page("Detector indicators", "Inflation and stress", "Inflation I averages two market-implied blocks. Stress S is the largest of four one-year z-scores.")
    card(D, "5  Five-year breakeven inflation (i_breakeven)", [
        ("Source", "US.BREAKEVEN.5Y, FRED T5YIE: nominal 5-year Treasury yield minus 5-year TIPS yield; rule fred_next_session_18."),
        ("Meaning", "The bond market's inflation expectation. In the book breakevens fall into recessions and rebound before recoveries (catalog I3)."),
        ("Transformation", "x = breakeven minus its 200-day mean (percentage points); z-score 1,260 days; clip ±4."),
        ("Signal", "Own block of I, no separate threshold."),
        ("Contribution", f"Weight 1/2 of I; correlation with I {c['i_breakeven']['corr']:.2f}."),
        ("Limits", "Contains liquidity and inflation-risk premia; it is a market-implied expectation, not measured CPI.")])
    card(D, "6  Brent crude oil trend (i_oil)", [
        ("Source", "OIL.BRENT.SPOT, FRED DCOILBRENTEU (EIA spot, dollars per barrel); availability reconstructed with a seven-calendar-day rule."),
        ("Meaning", "Oil leads producer and consumer prices and is part of most inflation spikes (catalog I1)."),
        ("Transformation", "x = ln(Brent / 200-day mean); z-score 1,260 days; clip ±4."),
        ("Signal", "Own block of I; I = mean of the two blocks, both required."),
        ("Contribution", f"Weight 1/2 of I; correlation with I {c['i_oil']['corr']:.2f}."),
        ("Limits", "The Brent archive begins 7 April 2011, which sets the start of every label. Spot price, not a total-return asset. Agreement of the I state with CPI above 2.5% (core) or 3% (headline) is 48% and 54%, close to chance: I is an oil and breakeven impulse, not an inflation level.")])
    zs = lambda k: f"S is the maximum of four z-scores; correlation with S {c[k]['corr']:.2f}; z above 2 on {c[k]['above2'] * 100:.1f}% of sessions; the largest member on {c[k]['max_all'] * 100:.0f}% of all sessions and {c[k]['max_stress'] * 100:.0f}% of stressed ones."
    card(D, "7  VIX level (s_vix)", [
        ("Source", "VIX.close, Cboe Volatility Index, Yahoo ^VIX."),
        ("Meaning", "Option-implied equity volatility, the market's fear gauge."),
        ("Transformation", "z-score of the VIX level over the last 252 observations; not clipped."),
        ("Signal", "Stress ON when S > 2.0; OFF after 5 consecutive sessions at or below 2.0."),
        ("Contribution", zs("s_vix")),
        ("Limits", "Equity-centric, so stress and equity returns are linked by construction.")])
    card(D, "8  Ten-year yield volatility (s_rates)", [
        ("Source", "US.TREASURY.CMT.10Y, FRED DGS10."),
        ("Meaning", "Rates uncertainty, standing in for the MOVE index the book uses (not in MacroDB, catalog section E)."),
        ("Transformation", "Standard deviation of daily yield changes in basis points over 21 sessions; z-score over 252."),
        ("Signal", "As above. Only volatility enters; the yield level is excluded from labels."),
        ("Contribution", zs("s_rates")),
        ("Limits", "Realised, not implied, volatility; lags a sudden repricing.")])
    card(D, "9  Brent volatility (s_oil)", [
        ("Source", "OIL.BRENT.SPOT, FRED DCOILBRENTEU."),
        ("Meaning", "Commodity shock risk, standing in for the OVX index (not available)."),
        ("Transformation", "Standard deviation of daily log price changes over 21 sessions; z-score over 252."),
        ("Signal", "As above."),
        ("Contribution", zs("s_oil")),
        ("Limits", "The most frequent trigger of the stress flag, so stress partly reflects oil shocks, not only financial conditions.")])
    card(D, "10  Baa credit spread (s_credit)", [
        ("Source", "US.CREDIT.BAA10Y.SPREAD, FRED BAA10Y: Moody's Baa yield minus the 10-year Treasury yield."),
        ("Meaning", "Compensation for credit risk; widens when financial conditions tighten."),
        ("Transformation", "z-score of the spread level over 252 observations."),
        ("Signal", "As above."),
        ("Contribution", zs("s_credit")),
        ("Limits", "Investment-grade, not high-yield; a current-only fallback is not point-in-time. High-yield OAS is carried as context only.")])
    # 1.4 combination -------------------------------------------------------------------------------------------------------------------
    D.page("Regime identification", "From scores to a regime", "Three scores, one dead band, one comparison, one persistence rule.")
    D.chart(quadrant_fig(lab), 78)
    D.note("Each dot is one labelled session, 7 April 2011 to 24 November 2026. The grey bands are the ±0.25 dead band, inside which the previous growth or inflation state is kept.")
    for t in ["Growth state is strong when G rises above +0.25 and weak when it falls below -0.25; between the two it keeps its previous value. The inflation state works the same way on I.",
              "Strong growth gives Overheating (high inflation) or Goldilocks (low). Weak growth with high inflation is Stagflation. Weak growth with low inflation is a recession; it is Early if G is below its mean over the last 63 native observations (still falling) and Late if above (recovering).",
              "A new regime replaces the old one only after five consecutive sessions in agreement (the dwell rule). About a third of raw changes are suppressed this way.",
              "Stress is switched on when S exceeds 2.0 and off after five consecutive sessions at or below 2.0. It is reported beside the regime: 25% of labelled sessions are flagged, 45% of Stagflation and Early-recession sessions.",
              "Any day with too few live inputs is UNDEFINED and resets the state machine; 20 sessions after the start are undefined (mainly the sessions after holidays when several FRED series are missing)."]:
        D.bullet(t, size=9.2, width=150)
    D.need(110)
    D.heading("Worked example: 2019 to early 2023")
    D.chart(axes_example_fig(lab), 92)
    D.note("Dotted lines: ±0.25 dead band. Dashed: stress threshold 2.0. Shading shows the regime in force. In 2020 stress switched on on 25 February, a week before the label moved to Early recession on 2 March (the dwell rule); in 2022 the label was Stagflation from January to July, then growth stayed weak while the inflation impulse faded (docs/LABEL_REVIEW.md section 6.2).")
    # 1.5 timeline -----------------------------------------------------------------------------------------------------------------------
    D.page("Historical timeline", "Five regimes, 2011 to 2026", "Daily classifications from the detector, unchanged. The first valid label is 7 April 2011.")
    D.chart(rrr.timeline_fig(lab), 34)
    D.para("Classified history runs from 7 April 2011 to 24 November 2026: 3,912 sessions in 107 episodes. Regimes are short: the median episode lasts 14 to 44 sessions.", size=10)
    rows = [[RL[r], rrr.DEFINITION[r].capitalize(), int(rs.loc[r, "episodes"]), int(rs.loc[r, "sessions"]), f"{rs.loc[r, 'share_pct']:.0f}%", f"{rs.loc[r, 'median_len']:.0f}", f"{rs.loc[r, 'stressed_share_pct']:.0f}%"] for r in REGIMES]
    wtable(D, ["Regime", "Definition", "Episodes", "Sessions", "Share", "Median len", "Stressed"], rows, [26, 54, 17, 17, 13, 17, 16], ["l", "l", "r", "r", "r", "r", "r"], size=8)
    D.para("Transitions are orderly: Early recession usually moves to Late recession (16 of 20 changes), Late recession to Goldilocks (13 of 19), Overheating to Stagflation (19 of 23). There is no direct move from Overheating to a recession state.", size=10)
    D.heading("What the timeline does and does not show")
    tagged(D, "Observed", "The sequence in 2020 is ordered and plausible (Overheating, brief Stagflation and Goldilocks, stress on 25 February, Early recession 2 March to 23 April, Late recession to 13 May, then Goldilocks and Overheating). In 2022 the label is Stagflation from January to July, then Late and Early recession as the inflation impulse fades. Source: docs/LABEL_REVIEW.md section 6.2, checked there against the stored scores.")
    tagged(D, "Interpretation", "Regime names describe direction relative to each series' own history. The second half of 2020 is labelled Overheating because oil and breakevens rebounded from lows, while headline CPI was about 1.4%; mid-2022 is labelled as fading inflation while CPI was about 8.5%. The labels are market-implied impulses, not official recession or inflation statements.")
    tagged(D, "Limitation", "No label exists before 7 April 2011, so the 2008 crisis is not measured. Every label rests on reconstructed, not point-in-time, input availability. Moving the dead band by ±0.1 changes the class of roughly one session in ten; the early / late split flips on small moves around the 63-session mean. Findings describe this period only.")


# ------------------------------------------------------------------------------------------------------------------ Parts 3 to 5
def corr_table(ctx):
    ce, reg = ctx["ce"], ctx["reg"]
    rows = []
    for r in REGIMES + ["ALL"]:
        d = ce if r == "ALL" else ce.loc[reg == r]
        rows.append([("All regimes" if r == "ALL" else RL[r]), f"{d['equity'].corr(d['government_bond']):+.2f}", f"{d['equity'].corr(d['corporate_credit']):+.2f}", f"{d['government_bond'].corr(d['corporate_credit']):+.2f}", len(d)])
    return rows


def part3(D, ctx):
    cls = ctx["cls"]
    ca = cls[(cls["overlay"] == "all") & cls["regime"].isin(REGIMES)]
    ex = ca.pivot(index="asset_class", columns="regime", values="ann_excess")
    sh = ca.pivot(index="asset_class", columns="regime", values="sharpe")
    D.prefix = "Part 3 · "
    D.page("Practical relevance", "Why regime behaviour matters", "Understanding how asset classes behaved under different macro conditions is a way to see risk, not a list of winners.")
    D.brief("Knowing how exposures behaved in each regime helps investors and allocators see what macro risks a portfolio carries, where its diversification may fail, and which questions are worth testing. It does not say which exposure to hold next: the historical ordering is too uncertain to act on by itself (Part 4).")
    D.heading("Seven uses")
    D.para(f"1. Developing investment intuition. The same exposure behaves very differently depending on the macro story. Regional equity ETFs earned {pc(ex.loc['equity', 'EARLY_RECESSION'])} excess over cash a year in Early recession and {pc(ex.loc['equity', 'STAGFLATION'])} in Stagflation; government bonds earned {pc(ex.loc['government_bond', 'GOLDILOCKS'])} in Goldilocks and {pc(ex.loc['government_bond', 'EARLY_RECESSION'])} in Early recession (tables/asset_class_by_regime_longest.csv). Seeing the whole matrix builds the habit of asking which regime an asset needs.", size=9.5, width=140)
    D.para("2. Understanding macroeconomic risk exposures. Each class is a bundle of growth, inflation and stress sensitivities. Equities and credit carry growth and stress risk; long government bonds carry inflation and rate risk. Reading the matrix by row shows which regime is the exposure's weak spot.", size=9.5, width=140)
    D.para(f"3. Assessing portfolio vulnerabilities. A portfolio built from equities and corporate credit had no refuge in Stagflation in this sample: equities {pc(ex.loc['equity', 'STAGFLATION'])} and corporate credit {pc(ex.loc['corporate_credit', 'STAGFLATION'])} excess a year, against {pc(ex.loc['government_bond', 'STAGFLATION'])} for government bonds. The book calls stagflation the blind spot of a classic stock and bond mix (catalog P10); our numbers are consistent with that, on a small sample.", size=9.5, width=140)
    D.para("4. Understanding changing diversification. Correlation between classes is not constant. Daily correlations of equal-weight class excess returns, by the regime in force:", size=9.5, width=140)
    D.table(["Regime", "Equity / gov bond", "Equity / credit", "Gov bond / credit", "Sessions"], corr_table(ctx), widths=[40, 32, 32, 32, 24], aligns=["l", "r", "r", "r", "r"], size=8.2, row=5.4)
    D.note("Observed, from the same daily series as the correlation chart in Part 2. Governing-regime sessions only; classes are equal-weight averages of the exposures with enough history.")
    D.para("5. Contextualising asset performance. A return should be read against what the exposure normally earns. The uplift tables compare each exposure's excess return in a regime with its own all-regime average, so a strong equity year in Goldilocks is not mistaken for something exceptional if equities always earn well there.", size=9.5, width=140)
    D.para("6. Forming investment research hypotheses. The patterns suggest questions, for example: do government bonds diversify equities in Stagflation better than credit does; does the early-recession rebound reflect the circular label construction; do sector tilts help only when the regime is persistent. These are hypotheses. None has been tested here.", size=9.5, width=140)
    D.para("7. Informing strategic asset allocation discussions. The book argues strategic allocation should be regime-agnostic (catalog P10). The regime matrix is useful for stress-testing a strategic allocation against each macro scenario and for choosing what to monitor, not for timing it.", size=9.5, width=140)
    D.heading("Historical winners are not recommendations")
    tagged(D, "Observed", "A circular-shift permutation test of the regime labels (2,000 shifts, preserving persistence) found 0 of 40 class-by-regime premiums significant at 5% (about 2 expected by chance). In Early recession only 3 of 35 funds have a Sharpe interval that excludes zero. The fund ranking is stable to a one-day lag (rank correlation 0.96) but not to the sample window (0.71, top-five overlap 1 of 5). Source: regime_forward_study/20261202T105832Z/RESULTS.md section 6 and 6_rank_stability.json.")
    tagged(D, "Limitation", "Each regime has 19 to 23 episodes, one long US bull market dominates the sample, and equity returns inside a regime are partly built from the same prices that define the regime. Tables of favourable and unfavourable exposures are therefore descriptions of 2011 to 2026.")


def part4(D, ctx):
    D.prefix = "Part 4 · "
    T = pd.read_csv(ENGINE / "1_comparison.csv")
    nav = pd.read_csv(ENGINE / "2_nav_net.csv", index_col=0, parse_dates=True)
    R = pd.read_csv(ENGINE / "5_by_regime.csv")
    boot = pd.read_csv(ENGINE / "6_bootstrap_excess_vs_sp500.csv")
    skill = pd.read_csv(ENGINE / "8_selection_skill_summary.csv", index_col=0)["value"]
    notes = json.loads((ENGINE / "9_notes.json").read_text()) if (ENGINE / "9_notes.json").exists() else {}
    plc = pd.read_csv(ENGINE / "7_random_top3_placebo.csv") if (ENGINE / "7_random_top3_placebo.csv").exists() else None
    cfg = json.loads((ENGINE / "config.json").read_text())
    a, b, c, d = (T.iloc[i] for i in range(4))
    D.page("From intuition to implementation", "Five different problems", "A regime label, a table of past returns, a forecast, a portfolio and a trading rule are separate steps.")
    rows = [["Regime diagnosis", "What state are markets in now?", "Done: detector v1.2, frozen. Describes, with limits, the market-implied backdrop.", "Does not say what comes next."],
            ["Conditional historical performance", "How did each exposure behave in each regime?", "Done: Part 2, 35 exposures, five regimes.", "Description of one 15-year sample; few episodes; labels partly circular."],
            ["Forward-looking signal", "Which exposure will do better from here?", "Not built. Forward windows after each label were summarised, not validated as forecasts.", "No evidence yet that the historical ordering predicts."],
            ["Portfolio construction", "How much of what, given risk, correlation and constraints?", "Not built. Only equal-weight Top 3 was used.", "No risk budget, no view on diversification, no sizing."],
            ["Trading strategy", "When and how to trade, at what cost?", "One rule tested: quarterly, next-open fills, 20 bp a side.", "A single convention; no other frequency tested."]]
    wtable(D, ["Problem", "Question", "Status in our research", "What is missing"], rows, [30, 36, 52, 42], size=7.8)
    D.heading("The test: regime Top 3 against the S&P 500")
    D.para(f"To see how far descriptive research carries into a decision, we ran the most direct translation. On the 15th of March, June, September and December (the last London session on or before the 15th) we took the regime then in force, ranked each ETF by its own past return or Sharpe ratio in that regime using only data available at that date, and held the top three with equal weights until the next quarter. Orders were market orders filled at the next session open, with 10 bp commission and 10 bp slippage a side. It ran through the repository's src/signal_backtest engine on {cfg['n_decisions']} decisions from {cfg['first_decision']} to {cfg['last_decision']}, valued to {cfg['end_of_data']}, in GBP total return, from £100,000.", size=9.8, width=140)
    D.chart(wealth_fig(nav), 72)
    rows = []
    names = ["A  S&P 500 buy and hold", "B  Regime Top 3, return", "C  Regime Top 3, Sharpe", "D  Static Top 3, Sharpe"]
    for n, r in zip(names, (a, b, c, d)):
        rows.append([n, gbp(r.net_final_wealth_gbp), gbp(r.gross_final_wealth_gbp), f"{r.net_ann_return * 100:.1f}%", f"{r.net_ann_vol * 100:.1f}%", f"{r.net_sharpe_vs_sonia:.2f}", f"{r.net_max_drawdown * 100:.1f}%"])
    D.table(["Portfolio", "Final net", "Final gross", "Ret / yr", "Vol", "Sharpe", "Max DD"], rows, widths=[46, 22, 24, 18, 14, 16, 18], aligns=["l", "r", "r", "r", "r", "r", "r"], size=8, row=5.6)
    D.note(f"Net of costs. Sharpe against GBP SONIA. D holds the three ETFs ranked best on Sharpe before the start (low-volatility developed equities, US dividend growth, US large cap), equal weight, reset each quarter. Source: regime_top3_engine_runs/20261202T152731Z/1_comparison.csv; one-way turnover a year {b.net_turnover_one_way_per_year:.1f} (B) and {c.net_turnover_one_way_per_year:.1f} (C); costs paid {gbp(b.total_cost_gbp)} and {gbp(c.total_cost_gbp)}.")
    D.page("From intuition to implementation", "What the test showed", "A negative result, kept as it is.")
    D.brief(f"Neither regime strategy beat the S&P 500. £100,000 grew to {gbp(a.net_final_wealth_gbp)} in the S&P 500 portfolio, {gbp(b.net_final_wealth_gbp)} for Top 3 by return and {gbp(c.net_final_wealth_gbp)} for Top 3 by Sharpe, net of costs. The shortfall is large against sampling noise, and is present before costs.")
    D.chart(drawdown_fig(nav), 62)
    rows = [[n, pc(r.ann_excess_vs_sp500), f"{pc(r.ci95_low)} to {pc(r.ci95_high)}", f"{r.share_draws_positive * 100:.1f}%"] for n, r in zip(["B Top 3, return", "C Top 3, Sharpe", "D Static Top 3"], boot.itertuples())]
    wtable(D, ["Portfolio", "Excess a year", "95% interval", "Draws > 0"], rows, [44, 36, 50, 30], ["l", "r", "r", "r"], size=8.2)
    D.note("Stationary block bootstrap, 21-day blocks, 2,000 draws, on daily net return differences (6_bootstrap_excess_vs_sp500.csv).")
    D.heading("Findings")
    tagged(D, "Observed", f"Absolute return: B {b.net_ann_return * 100:.1f}% and C {c.net_ann_return * 100:.1f}% a year against {a.net_ann_return * 100:.1f}% for the S&P 500. Risk-adjusted: Sharpe {b.net_sharpe_vs_sonia:.2f} and {c.net_sharpe_vs_sonia:.2f} against {a.net_sharpe_vs_sonia:.2f}. Downside: maximum drawdown {b.net_max_drawdown * 100:.1f}% and {c.net_max_drawdown * 100:.1f}% against {a.net_max_drawdown * 100:.1f}%, so no protection (chart above). The static portfolio D, with no regime timing, lowered volatility ({d.net_ann_vol * 100:.1f}% against {a.net_ann_vol * 100:.1f}%) and drawdown ({d.net_max_drawdown * 100:.1f}%) but still earned less ({d.net_ann_return * 100:.1f}%).")
    tagged(D, "Observed", f"Costs explain a small part: gross final wealth {gbp(b.gross_final_wealth_gbp)} (B) and {gbp(c.gross_final_wealth_gbp)} (C) is still far below {gbp(a.gross_final_wealth_gbp)}. By regime (chart below) the S&P 500 portfolio earned more in every regime except Late recession (162 sessions, a handful of episodes), where B and C earned more; the static portfolio D beat the S&P 500 portfolio only in Stagflation.")
    D.chart(regime_bars_fig(R), 58)
    sk = skill
    pr = ""
    if plc is not None and notes:
        pr = f" Replacing the ranking with three random eligible ETFs at each date (40 full engine runs) gave a median final wealth of {gbp(plc.final_wealth_gbp.median())}; B sits at the {notes['placebo_percentile_B'] * 100:.0f}th percentile and C at the {notes['placebo_percentile_C'] * 100:.0f}th, and no random draw reached the S&P 500 (best {gbp(plc.final_wealth_gbp.max())})."
    tagged(D, "Observed", f"Selection skill was not demonstrated. Across {int(sk['quarters'])} quarters the rank correlation between each ETF's past same-regime Sharpe and its next-quarter return averaged {sk['ic_sharpe_mean']:.2f} (t = {sk['ic_sharpe_tstat_vs_no_skill']:.1f}) and {sk['ic_ann_excess_mean']:.2f} for past excess return (t = {sk['ic_ann_excess_tstat_vs_no_skill']:.1f}). The selected ETFs sat at the {sk['B_selected_mean_pctile_mean']:.0f}th and {sk['C_selected_mean_pctile_mean']:.0f}th percentile of next-quarter returns where 50 is no skill, and beat the S&P 500 in only {sk['B_selected_beats_spx_share'] * 100:.0f}% and {sk['C_selected_beats_spx_share'] * 100:.0f}% of quarters.{pr} Sources: 8_selection_skill_summary.csv, 7_random_top3_placebo.csv.")
    D.page("From intuition to implementation", "Why it fell short, and what is untested", "Demonstrated causes are kept apart from hypotheses.")
    D.heading("Demonstrated")
    for t in ["The benchmark was unusually strong. In 78% of quarters the S&P 500 beat the median ETF in the universe (mean quarterly return 3.9% against 1.5%); the selected ETFs earned 2.4% (B) and 1.9% (C). Picking assets near the median of this universe could not match it (8_selection_skill_by_quarter.csv).",
              "Past regime ranking did not predict the next quarter: the average rank correlation is not distinguishable from zero and the selected ETFs sit near the middle of the cross-section, at the 55th and 53rd percentiles (above).",
              "The portfolios were not defensive: B and C held about 97% and 90% equity (61% and 41% in US sector ETFs), so the weak result is not a bond drag. B and C changed at least one holding in 83% and 86% of quarters.",
              "Costs reduced final wealth by about £18,000 each for B and C, roughly 7 to 8% of the net gap to the benchmark.",
              "The static portfolio D, which is three equity funds chosen once, beat both regime strategies. The regime timing added no value over holding the same kind of assets (D against B and C), in this sample."]:
        D.bullet(t, size=9.3, width=150)
    D.heading("Economic interpretation (not tested)")
    for t in ["Sector ETFs have the most extreme in-regime numbers because they are volatile; with only 19 to 23 episodes per regime, extremes are likely to be noise that does not repeat, so the ranking rewards luck.",
              "The labels are built from market prices, so what looked best in a regime partly reflects the rebound that follows a price-based label; a ranking of rebound winners is not a ranking of regime winners.",
              "A concentrated three-asset portfolio gives up diversification against a broad index in a decade when US large-cap equities did unusually well. We did not test concentration, sector leadership or the role of any single sector."]:
        D.bullet(t, size=9.3, width=150)
    D.heading("Methodological limitations")
    for t in ["One 10.5-year window dominated by a US-led bull market; no 2008. The result is for this sample, rule and universe only.",
              "One trading convention: quarterly on the 15th of Mar, Jun, Sep and Dec, whole units at the next open, 95% invested (a 98 to 99% target caused order rejections that left an ETF unfilled for a quarter), 20 bp a side, no tax, platform fee or FX spread, cash earning zero in the engine. No other frequency, holding period or cost level was tested, so nothing is concluded about them.",
              "Inputs: Yahoo adjusted prices (restated, not point-in-time) converted to GBP with ECB 14:15 CET reference rates; bad zero-volume bars removed; high and low widened to the open/close envelope; 33 London-listed ETFs tradable (SEMI and IS3B excluded for data length and calendar); sessions missing for any ETF removed for all.",
              "Regime labels have reconstructed availability; the walk-forward uses only past data, and a check confirmed selections do not change when later data is removed.",
              f"An earlier version of this test, rebalancing at each regime change with a custom simulator rather than the engine, reached the same direction (Top 3 by return {gbp(156065)}, by Sharpe {gbp(187195)}, S&P 500 {gbp(422829)} over a different window); it is kept unchanged in {PRIOR_RUN} and is superseded, not additional evidence."]:
        D.bullet(t, size=9.2, width=150)
    D.heading("Why more than regime knowledge is needed")
    D.para("To turn description into an investable strategy, a research programme would need inputs the regime model does not provide and methods this study did not use: forward-looking information (valuations, earnings revisions, positioning, policy expectations) rather than past in-regime returns alone; a long point-in-time sample covering more than one cycle, including crises; a way to separate regime effects from the market-wide trend; a risk-based construction that sizes positions and manages diversification rather than equal-weighting the top few; and realistic execution assumptions with taxes and costs. Whether any of these would produce a worthwhile strategy is unknown.", size=9.5, width=140)


def part5(D, ctx):
    D.prefix = "Part 5 · "
    cls = ctx["cls"]
    ca = cls[(cls["overlay"] == "all") & cls["regime"].isin(REGIMES)]
    sh = ca.pivot(index="asset_class", columns="regime", values="sharpe")
    ex = ca.pivot(index="asset_class", columns="regime", values="ann_excess")
    T = pd.read_csv(ENGINE / "1_comparison.csv")
    D.page("Final conclusions", "Six questions answered", "Each answer points to the result it rests on and says how far it can be trusted.")
    D.heading("1. What information does the regime model provide?")
    D.para("A daily, rules-based description of the market-implied macro backdrop: whether growth and inflation impulses are strong or weak, whether recession conditions are deepening or recovering, and whether market stress is elevated. It is a diagnosis of the present state relative to recent history, built from market prices and rates only (Part 1; spec.py, marketregime.py). It does not forecast, does not describe official data, and has no labels before April 2011.", size=9.6, width=140)
    D.heading("2. How do we identify regimes quantitatively?")
    D.para("Ten features from eleven market inputs are z-scored; growth G is the mean of three blocks, inflation I the mean of two, stress S the maximum of four. A ±0.25 dead band sets strong or weak growth and high or low inflation; recession is split into early or late by G against its 63-session mean; a five-session dwell prevents flicker; stress is on above 2.0 (Part 1, ten indicator cards and the worked example). Evidence for how well the labels track reality is limited: the inflation state agrees with CPI thresholds at about chance level, and a plausible chronology was checked for 2020 and 2022 only (docs/LABEL_REVIEW.md).", size=9.6, width=140)
    D.heading("3. How have the asset classes behaved?")
    D.para(f"Equities earned most in Goldilocks, Overheating and Early recession and lost in Stagflation (regional equity {pc(ex.loc['equity', 'STAGFLATION'])} excess a year). Government bonds earned most in Early recession ({pc(ex.loc['government_bond', 'EARLY_RECESSION'])}), a little in Stagflation ({pc(ex.loc['government_bond', 'STAGFLATION'])}), and lost in Goldilocks ({pc(ex.loc['government_bond', 'GOLDILOCKS'])}) and Late recession ({pc(ex.loc['government_bond', 'LATE_RECESSION'])}). The single inflation-linked bond fund earned most in Stagflation ({pc(ex.loc['inflation_linked', 'STAGFLATION'])}), but one fund is not a class. Corporate credit was weakest in Stagflation ({pc(ex.loc['corporate_credit', 'STAGFLATION'])}). Late recession paid little to the large classes. Full matrices, risk, drawdown, episode and correlation evidence are in Part 2 and the appendix; the pattern is consistent across lenses but few individual numbers are statistically distinguishable from zero.", size=9.6, width=140)
    D.heading("4. What economic intuition can we draw?")
    D.para("Equities and credit are claims on growth and are hurt when growth falls while inflation is high; government bonds paid off mainly when growth was falling with low inflation (Early recession) and not otherwise; diversification between equities and bonds varies by regime (Part 3 table). Where our recession results differ from the book, the likely reason is that price-based labels follow market moves (untested).", size=9.6, width=140)
    D.heading("5. Why is this useful to investors and allocators?")
    D.para("For understanding macro exposures, finding portfolio blind spots such as Stagflation, stress-testing a strategic allocation scenario by scenario, interpreting returns against what is normal for the regime, and generating hypotheses worth testing. It is a framework for questions, not a set of answers (Part 3).", size=9.6, width=140)
    D.heading("6. Why is regime identification alone not enough?")
    a, b, c = T.iloc[0], T.iloc[1], T.iloc[2]
    D.para(f"Because knowing the present regime and how assets behaved in past regimes does not tell us which asset will do best next. The direct test failed: Top 3 by regime history earned {b.net_ann_return * 100:.1f}% and {c.net_ann_return * 100:.1f}% a year against {a.net_ann_return * 100:.1f}% for the S&P 500, with no gain in risk-adjusted return or drawdown, and no demonstrated selection skill (Part 4; regime_top3_engine_runs/20261202T152731Z). An investable strategy needs forward-looking inputs, a longer point-in-time sample, portfolio construction and execution evidence that this research does not have. Other conventions (monthly or annual rebalancing, other holding periods, other construction rules) were not tested, so the question of whether any regime-based strategy could work remains open.", size=9.6, width=140)
    D.note("Evidence status: supported by results: answers 3 (as description) and 6 (for the tested rule). Economic interpretation: answer 4. Untested: answers about why labels differ from the book, concentration and benchmark effects. Limitations: Part 1 cards, Part 4 and the Research limitations page. Not investment advice.")


def build():
    stamp = rrr.STAMP
    out = ROOT / "research/market_regime/consolidated_report" / stamp
    hooks = {
        "title": "Understanding market regimes and asset class behaviour | Yao's Secret",
        "cover": cover, "part1": part1, "parts345": lambda D, ctx: (part3(D, ctx), part4(D, ctx), part5(D, ctx)),
        "skip_overview": True, "exec_label": "Historical ordering", "exec_title": "Which exposures led and lagged",
        "part2_prefix": "Part 2 · ", "pdf_name": "market_regimes_and_asset_class_behaviour.pdf",
    }
    return rrr.build(out, hooks=hooks, pdf_name="market_regimes_and_asset_class_behaviour.pdf")


def cover(D, ctx):
    D.page("Investment research report", "Understanding market\nregimes and asset\nclass behaviour", "What a market regime model tells us, how 35 exposures behaved in five regimes from 2011 to 2026, and why that is not yet a strategy. Personal views, not investment advice.", cover=True)
    T = pd.read_csv(ENGINE / "1_comparison.csv")
    a, b, c = T.iloc[0], T.iloc[1], T.iloc[2]
    D.brief(f"A rules-based detector separates five market regimes, and exposures behave very differently across them: equities lost in Stagflation and earned most when growth was strong or recession was early, while government bonds earned mainly in Early recession. But few of these patterns are statistically firm, and turning the history directly into a rule did not work: holding the regime's three historically best ETFs, rebalanced quarterly, turned £100,000 into {gbp(b.net_final_wealth_gbp)} or {gbp(c.net_final_wealth_gbp)} against {gbp(a.net_final_wealth_gbp)} for the S&P 500 over 10.5 years. Regime knowledge informs intuition and risk assessment; it is not a trading signal.")
    D.heading("How to read this report")
    for t in ["Part 1: the economic intuition, the book framework, every detector indicator and how they combine into a regime, with a timeline. Part 2: how each exposure in our existing universe behaved in each regime. Part 3: why that knowledge is useful. Part 4: the Top 3 backtest and what it teaches about implementation. Part 5: six conclusions.",
              "Every claim is labelled as Observed (a calculation we ran), Interpretation (an economic reading), Untested (a hypothesis) or Limitation. Numbers cite the table, code or run they come from.",
              "Scope: only the existing 35-exposure ETF universe, the unchanged detector and saved results. Nothing was optimised, re-ranked or re-run for this report."]:
        D.bullet(t, size=9.5, width=150)


if __name__ == "__main__":
    print(build())
