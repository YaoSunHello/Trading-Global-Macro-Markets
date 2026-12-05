"""Consolidated regime research report: how every available in-scope exposure performed in each of the five regimes.

    .venv-monthly/bin/python -m research.market_regime.regime_research_report      (needs PyMuPDF, run from the repo root with PYTHONPATH=src:.)

Universe: etfs.yaml (51 collected, primary funds) and segments.yaml only. Statistics come from the sealed market-regime run via
regime_research_data.py (read-only). The detector, labels and scoring are not touched. Output goes to a new timestamped folder
under research/market_regime/regime_research_report/ (PDF, charts, CSV tables).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import matplotlib                                                       # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                         # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize         # noqa: E402

from research.market_regime import regime_forward_study as fs            # noqa: E402
from research.market_regime import regime_research_data as rd            # noqa: E402
from research_reporting import COLORS, SERIES, benchmark_cmap, chart_style, register_fonts   # noqa: E402
from research_reporting.pdf import A4Report                              # noqa: E402

REGIMES, RL, CL = rd.REGIMES, rd.REGIME_LABEL, rd.CLASS_LABEL
CLASS_ORDER = ["equity", "equity_sector", "equity_factor", "government_bond", "corporate_credit", "inflation_linked"]
CLASS_COLOR = dict(zip(CLASS_ORDER, SERIES))
REG_COLOR = {"GOLDILOCKS": SERIES[2], "OVERHEATING": SERIES[1], "STAGFLATION": SERIES[3], "EARLY_RECESSION": SERIES[0], "LATE_RECESSION": SERIES[4]}
DEFINITION = {"GOLDILOCKS": "strong growth, low inflation", "OVERHEATING": "strong growth, high inflation",
              "STAGFLATION": "weak growth, high inflation", "EARLY_RECESSION": "weak growth that is still deteriorating, low inflation",
              "LATE_RECESSION": "weak growth that has started to improve, low inflation"}
MECHANISM = {
    "GOLDILOCKS": "Growth-sensitive US equities (consumer discretionary, technology, industrials, financials, materials) led, and Treasuries, REITs and utilities lagged. That fits strong earnings growth with contained inflation: risk assets benefit, while safe or rate-sensitive assets have no flight to safety and little reason for yields to fall.",
    "OVERHEATING": "Profitable, higher-quality and dividend-paying equities, banks and technology led, and bonds earned close to nothing, consistent with rising inflation pressure keeping yields up. Energy lagged even though inflation was high, so in this sample inflation did not by itself translate into gains for commodity-linked equities.",
    "STAGFLATION": "Treasuries, inflation-linked bonds and REITs gained while materials, industrials, small caps, value and Japan fell most. That fits weak growth dominating the picture: cyclical and value exposures suffer, and bonds benefit from a flight to safety even with high inflation. Emerging-market dollar bonds lost in the same episodes.",
    "EARLY_RECESSION": "Equities earned high returns after the label while Treasuries, TIPS and REITs earned the least. That fits a market that has already sold off by the time the detector flags weakness and then rebounds, helped by expected policy easing. It also reflects the labels being built partly from equity prices.",
    "LATE_RECESSION": "Rate-sensitive assets (REITs, Treasuries, inflation-linked bonds) and technology led, while defensive equities, value, Europe, emerging markets and some short euro government bonds lagged. That fits yields falling as growth bottoms. Episodes are short (median 14 sessions), so this is the least reliable regime, and annualising a few hundred sessions magnifies the figures.",
}
LABEL_SIZE = 9
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


# ----------------------------------------------------------------------------------------------------------------- charts
def fig_size(height_mm, width_mm=160):
    return (width_mm / 25.4, height_mm / 25.4)


def text_color(cmap, norm, value):
    r, g, b, _ = cmap(norm(value))
    return COLORS["ink"] if (0.299 * r + 0.587 * g + 0.114 * b) > 0.45 else "white"


def heatmap(df, *, fmt, cmap, vmin, vmax, height_mm, title, subtitle, row_labels=None, font=9, aspect="auto", colorbar=False):
    fig, ax = plt.subplots(figsize=fig_size(height_mm), facecolor=COLORS["white"])
    data = df.to_numpy(float)
    norm = Normalize(vmin, vmax)
    ax.imshow(np.ma.masked_invalid(data), cmap=cmap, norm=norm, aspect=aspect)
    ax.set_xticks(range(df.shape[1]), [RL.get(c, c) for c in df.columns], fontsize=font)
    ax.set_yticks(range(df.shape[0]), row_labels or list(df.index), fontsize=font)
    ax.xaxis.tick_top()
    ax.tick_params(length=0, colors=COLORS["ink"])
    for i in range(df.shape[0]):
        for j in range(df.shape[1]):
            v = data[i, j]
            if np.isnan(v):
                ax.text(j, i, "n/a", ha="center", va="center", fontsize=font - 1, color=COLORS["slate"])
            else:
                ax.text(j, i, fmt(v), ha="center", va="center", fontsize=font, color=text_color(cmap, norm, v))
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(np.arange(-.5, df.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-.5, df.shape[0], 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.5)
    ax.tick_params(which="minor", length=0)
    if title:
        fig.text(0.01, 0.965, title, ha="left", va="top", fontsize=10.5, fontweight="semibold", color=COLORS["ink"])
        fig.text(0.01, 0.87, subtitle, ha="left", va="top", fontsize=7.5, color=COLORS["slate"])
    fig.subplots_adjust(left=.30, right=.99, top=(.70 if title else .94) if df.shape[0] < 12 else .955, bottom=.02)
    return fig


def ramp(low=COLORS["sky-wash"], high=SERIES[0]):
    return LinearSegmentedColormap.from_list("ramp", [low, high])


def pct(v, d=1):
    return f"{v * 100:+.{d}f}%"


def pctu(v, d=1):
    return f"{v * 100:.{d}f}%"


def class_pivot(cls, col, overlay="all"):
    x = cls[(cls["overlay"] == overlay) & cls["regime"].isin(REGIMES)].pivot(index="asset_class", columns="regime", values=col)
    return x.reindex(index=[c for c in CLASS_ORDER if c in x.index], columns=REGIMES)


def seg_pivot(seg, col, order, overlay="all"):
    x = seg[(seg["overlay"] == overlay) & seg["regime"].isin(REGIMES)].pivot(index="segment_id", columns="regime", values=col)
    return x.reindex(index=order, columns=REGIMES)


def scatter_fig(seg, rank_tables):
    fig, axes = plt.subplots(2, 3, figsize=fig_size(150), facecolor=COLORS["white"])
    axes = axes.ravel()
    for ax, r in zip(axes, REGIMES):
        x = seg[(seg["regime"] == r) & (seg["overlay"] == "all")]
        for c in CLASS_ORDER:
            y = x[x["asset_class"] == c]
            ax.scatter(y["vol"] * 100, y["ann_excess"] * 100, s=16, color=CLASS_COLOR[c], alpha=.95, linewidths=0)
        top = rank_tables[r]
        for t in list(top.head(3).itertuples()) + list(top.tail(2).itertuples()):
            ax.annotate(t.ticker, (t.vol * 100, t.ann_excess * 100), fontsize=6.5, color=COLORS["ink"], xytext=(2, 2), textcoords="offset points")
        ax.axhline(0, color=COLORS["linen"], linewidth=.8)
        ax.set_title(RL[r], fontsize=9, fontweight="semibold", color=COLORS["ink"], loc="left")
        ax.tick_params(labelsize=7, colors=COLORS["slate"], length=0)
        ax.grid(axis="y", color=COLORS["linen"], linewidth=.5)
        for s in ax.spines.values():
            s.set_visible(False)
    ax = axes[5]
    ax.axis("off")
    for k, c in enumerate(CLASS_ORDER):
        ax.scatter([], [], s=16, color=CLASS_COLOR[c], label=CL[c])
    ax.legend(loc="upper left", fontsize=7.5, frameon=False, labelcolor=COLORS["ink"])
    fig.text(0.01, 0.005, "Horizontal axis: annualised volatility, %. Vertical axis: annualised excess return over cash, %.", fontsize=7, color=COLORS["slate"])
    fig.subplots_adjust(left=.07, right=.99, top=.93, bottom=.08, hspace=.32, wspace=.25)
    return fig


def corr_fig(ce, reg):
    cmap = benchmark_cmap()
    fig, axes = plt.subplots(2, 3, figsize=fig_size(150), facecolor=COLORS["white"])
    axes = axes.ravel()
    names = [c for c in CLASS_ORDER if c in ce.columns]
    short = {"equity": "Equity", "equity_sector": "Sector", "equity_factor": "Factor", "government_bond": "Gov bond", "corporate_credit": "Credit", "inflation_linked": "Infl-link"}
    for ax, r in zip(axes, REGIMES + ["ALL"]):
        d = ce[names] if r == "ALL" else ce.loc[reg == r, names]
        m = d.corr().to_numpy()
        ax.imshow(m, cmap=cmap, vmin=-1, vmax=1)
        ax.set_xticks(range(len(names)), [short[n] for n in names], fontsize=6, rotation=45, ha="right")
        ax.set_yticks(range(len(names)), [short[n] for n in names], fontsize=6)
        for i in range(len(names)):
            for j in range(len(names)):
                ax.text(j, i, f"{m[i, j]:.2f}", ha="center", va="center", fontsize=5.8, color=text_color(cmap, Normalize(-1, 1), m[i, j]))
        ax.set_title(("All regimes" if r == "ALL" else RL[r]), fontsize=9, fontweight="semibold", color=COLORS["ink"], loc="left")
        ax.tick_params(length=0, colors=COLORS["ink"])
        for s in ax.spines.values():
            s.set_visible(False)
    fig.subplots_adjust(left=.08, right=.99, top=.93, bottom=.14, hspace=.45, wspace=.35)
    return fig


def cum_fig(ce, reg):
    fig, axes = plt.subplots(2, 3, figsize=fig_size(150), facecolor=COLORS["white"])
    axes = axes.ravel()
    run = (reg != reg.shift()).cumsum()
    for ax, r in zip(axes, REGIMES):
        eps = [ce.loc[run[run == k].index] for k in run[reg == r].unique()]
        length = max(int(np.median([len(e) for e in eps])), 10)
        used = [e for e in eps if len(e) >= length]               # fixed composition: only episodes at least as long as the median
        for c in [c for c in CLASS_ORDER if c in ce.columns]:
            paths = np.array([(1 + e[c].iloc[:length].fillna(0)).cumprod().to_numpy() - 1 for e in used])
            ax.plot(np.arange(1, length + 1), paths.mean(axis=0) * 100, color=CLASS_COLOR[c], linewidth=1.6)
        ax.axhline(0, color=COLORS["linen"], linewidth=.8)
        ax.set_title(f"{RL[r]}: {len(used)} of {len(eps)} episodes", fontsize=8, fontweight="semibold", color=COLORS["ink"], loc="left")
        ax.tick_params(labelsize=7, colors=COLORS["slate"], length=0)
        ax.grid(axis="y", color=COLORS["linen"], linewidth=.5)
        for sp in ax.spines.values():
            sp.set_visible(False)
    ax = axes[5]
    ax.axis("off")
    for c in CLASS_ORDER:
        ax.plot([], [], color=CLASS_COLOR[c], linewidth=2, label=CL[c])
    ax.legend(loc="upper left", fontsize=7.5, frameon=False, labelcolor=COLORS["ink"])
    fig.text(0.01, 0.005, "Average cumulative excess return over cash, %, by session since the regime began. Episodes at least as long as the median episode.", fontsize=7, color=COLORS["slate"])
    fig.subplots_adjust(left=.07, right=.99, top=.92, bottom=.08, hspace=.35, wspace=.25)
    return fig


def timeline_fig(lab):
    fig, ax = plt.subplots(figsize=fig_size(34), facecolor=COLORS["white"])
    v = lab[lab["regime"].isin(REGIMES)]
    run = (v["regime"] != v["regime"].shift()).cumsum()
    for _, g in v.groupby(run):
        ax.axvspan(g.index[0], g.index[-1] + pd.Timedelta(days=1), color=REG_COLOR[g["regime"].iat[0]], alpha=.9, linewidth=0)
    ax.set_yticks([])
    ax.tick_params(labelsize=7.5, colors=COLORS["slate"], length=0)
    ax.set_xlim(v.index[0], v.index[-1])
    for s in ax.spines.values():
        s.set_visible(False)
    for k, r in enumerate(REGIMES):
        ax.bar([0], [0], color=REG_COLOR[r], label=RL[r])
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=5, fontsize=7.5, frameon=False, labelcolor=COLORS["ink"])
    fig.subplots_adjust(left=.02, right=.99, top=.95, bottom=.45)
    return fig


# ----------------------------------------------------------------------------------------------------------------- layout
class Doc:
    LIMIT = 252

    def __init__(self, fonts, *, source, as_of, title):
        self.r = A4Report(fonts, source=source, as_of=as_of, title=title)
        self.label = ""
        self.title = ""
        self.prefix = ""
        self.y = 0

    def page(self, label, title, subtitle="", cover=False):
        label = self.prefix + label
        self.label, self.title = label, title
        self.y = self.r.page(label, title, subtitle, cover=cover)
        return self.y

    def cont(self):
        self.y = self.r.page(self.label, self.title.split("\n")[0] + " (cont.)")
        return self.y

    def need(self, h):
        if self.y + h > self.LIMIT:
            self.cont()

    def para(self, text, *, size=10, width=128, color="ink", gap=2.5, role="body"):
        lines = self.r.wrap(text, width, size=size, role=role)
        step = size * 1.55 / self.r.unit
        for line in lines:
            self.need(step)
            self.r.text(25, self.y, line, size=size, color=color, role=role)
            self.y += step
        self.y += gap

    def bullet(self, text, *, size=10, width=124):
        lines = self.r.wrap(text, width, size=size)
        step = size * 1.55 / self.r.unit
        for i, line in enumerate(lines):
            self.need(step)
            if i == 0:
                self.r.text(25, self.y, "•", size=size)
            self.r.text(30, self.y, line, size=size)
            self.y += step
        self.y += 1.2

    def heading(self, text):
        self.need(16)
        self.y = self.r.heading(self.y, text) + 1

    def brief(self, text):
        h = 12 + len(self.r.wrap(text, 120)) * 10.5 * 1.6 / self.r.unit
        self.need(h + 8)
        self.y = self.r.brief(self.y, text)

    def chart(self, fig, height):
        self.need(height + 3)
        self.y = self.r.chart(self.y, fig, height=height) + 4
        plt.close(fig)

    def note(self, text):
        self.para(text, size=8.5, width=160, color="slate", gap=3)

    def table(self, header, rows, *, widths, aligns, size=8.5, row=5.4, bold_first=False):
        """header: list of str; rows: list of list of str; widths in mm (sum <= 160); aligns: 'l' or 'r'."""
        xs, x = [], 25
        for w in widths:
            xs.append(x)
            x += w
        def head():
            for k, (h, x0, w, a) in enumerate(zip(header, xs, widths, aligns)):
                if a == "l" and k and aligns[k - 1] == "r":
                    x0 += 3
                self.r.text(x0 + (w if a == "r" else 0), self.y, h.upper(), role="label", size=7.5, tracking=.6, align="right" if a == "r" else "left")
            self.r.line(self.y + 4.6, color="ink")
            self.y += 6.8
        self.need(row * 3 + 8)
        head()
        for cells in rows:
            if self.y + row > self.LIMIT:
                self.cont()
                head()
            for k, (c, x0, w, a) in enumerate(zip(cells, xs, widths, aligns)):
                c = str(c)
                if a == "l" and k and aligns[k - 1] == "r":
                    x0 += 3
                if a == "r":
                    self.r.number(x0 + w, self.y, c, size=size)
                else:
                    self.r.text(x0, self.y, c, size=size)
            self.r.line(self.y + row - .9)
            self.y += row
        self.y += 3


def short(s, n):
    return s if len(s) <= n else s[: n - 1] + "…"


# ----------------------------------------------------------------------------------------------------------------- build
def build(out, hooks=None, pdf_name="regime_research_report.pdf"):
    hooks = hooks or {}      # optional extension points used by regime_consolidated_report.py; defaults keep this report unchanged
    out.mkdir(parents=True, exist_ok=False)
    (out / "charts").mkdir()
    (out / "tables").mkdir()
    iv = fs.load_intervals()
    uni = rd.universe()
    seg_raw = rd.segment_stats(iv, uni)
    seg = rd.mask_thin(seg_raw)
    thin_segments = sorted(seg_raw.loc[seg_raw["thin"].fillna(False).astype(bool), "segment_id"].unique())
    cls = rd.class_stats(seg)
    common_start, late = rd.common_period(seg_raw)
    end = iv["end_date"].max()
    uni_c = uni.copy()
    uni_c.loc[uni_c["segment_id"].isin(late), "available"] = False
    seg_c = rd.mask_thin(rd.segment_stats(iv, uni_c, window=(common_start, end)))
    cls_c = rd.class_stats(seg_c)
    uni_nt = uni.copy()
    uni_nt.loc[uni_nt["segment_id"].isin(thin_segments), "available"] = False
    ce, cr, reg, stress, exc_wide = rd.class_daily(iv, uni_nt)
    common_idx = ce.dropna(how='all').index.intersection(reg.index)
    ce, cr, reg, stress, exc_wide = ce.loc[common_idx], cr.loc[common_idx], reg.loc[common_idx], stress.loc[common_idx], exc_wide.reindex(common_idx)
    lab, episodes, regime_summary, changes = fs.classifications()
    fwd_all = rd.forward_by_segment(iv, uni)
    fwd = fwd_all[~fwd_all["segment_id"].isin(thin_segments)].copy()
    ranks = {r: rd.rank_regime(seg, r) for r in REGIMES}
    metrics = pd.read_csv(rd.RUN / "metrics.csv")
    metrics = metrics[(metrics["variant"] == "base") & (metrics["sample"] == "own_life") & (metrics["overlay"] == "all")]
    sig = metrics.assign(sig=((metrics["sharpe_ci_low"] > 0) | (metrics["sharpe_ci_high"] < 0))).set_index(["instrument_id", "regime"])["sig"]
    for r in REGIMES:
        ranks[r]["sig"] = [bool(sig.get((i, r), False)) for i in ranks[r]["instrument_id"]]
    brief = json.loads(fs.BRIEF.read_text())["summary"]
    # tables saved
    seg_raw.to_csv(out / "tables/segment_by_regime_longest.csv", index=False)
    seg_c.to_csv(out / "tables/segment_by_regime_common_period.csv", index=False)
    cls.to_csv(out / "tables/asset_class_by_regime_longest.csv", index=False)
    cls_c.to_csv(out / "tables/asset_class_by_regime_common_period.csv", index=False)
    fwd_all.to_csv(out / "tables/forward_by_segment.csv", index=False)
    uni.to_csv(out / "tables/universe_and_availability.csv", index=False)
    pd.concat([r.assign(ranked_regime=k) for k, r in ranks.items()]).to_csv(out / "tables/composite_rankings.csv", index=False)

    order = (uni[uni["available"]].assign(o=lambda d: d["asset_class"].map({c: i for i, c in enumerate(CLASS_ORDER)})).sort_values(["o", "segment_id"]))["segment_id"].tolist()
    tick = uni.set_index("segment_id")["ticker"]
    fonts = ROOT / "assets/fonts"
    register_fonts(fonts)
    source = "Sealed market-regime run, MacroDB/Yahoo adjusted prices, FRED/ECB; ETF universe from etfs.yaml"
    as_of = "regime data to 25 Nov 2026; dated assessment 1 Dec 2026"
    n_av, n_tot = int(uni["available"].sum()), len(uni)
    with chart_style(require_fonts=True):
        D = Doc(fonts, source=source, as_of=as_of, title=hooks.get("title", "Asset class performance across market regimes | Yao's Secret"))
        diverge = benchmark_cmap()
        figs = {}
        ctx = dict(out=out, lab=lab, regime_summary=regime_summary, episodes=episodes, changes=changes, cls=cls, cls_c=cls_c, seg=seg, ranks=ranks, ce=ce, cr=cr, reg=reg,
                   stress=stress, brief=brief, n_av=n_av, n_tot=n_tot, uni=uni, order=order, tick=tick, fwd=fwd, source=source, as_of=as_of)

        # cover and summary ---------------------------------------------------------------------------------------------
        top = {r: ranks[r].head(3) for r in REGIMES}
        bot = {r: ranks[r].tail(3) for r in REGIMES}
        cur = ranks["EARLY_RECESSION"]
        ca = cls[(cls["overlay"] == "all") & cls["regime"].isin(REGIMES) & (cls["segments"] >= 3)]           # classes with at least 3 exposures
        exc = ca.pivot(index="asset_class", columns="regime", values="ann_excess")
        eq_rows = ["equity", "equity_sector", "equity_factor"]
        def eqrange(r):
            v = exc.loc[eq_rows, r]
            return f"{v.min() * 100:+.0f}% to {v.max() * 100:+.0f}%"
        gov = exc.loc["government_bond"]
        def gov_phrase():
            up = [f"{RL[r]} ({gov[r] * 100:+.1f}%)" for r in REGIMES if gov[r] > .01]
            flat = [RL[r] for r in REGIMES if abs(gov[r]) <= .01]
            down = [f"{RL[r]} ({gov[r] * 100:+.1f}%)" for r in REGIMES if gov[r] < -.01]
            join = lambda xs: ", ".join(xs[:-1]) + (" and " if len(xs) > 1 else "") + xs[-1]
            parts = []
            if up: parts.append("earned a clear excess return only in " + join(up))
            if flat: parts.append("were roughly flat in " + join(flat))
            if down: parts.append("lost in " + join(down))
            return "; ".join(parts)
        late_best = exc["LATE_RECESSION"].idxmax()
        if "cover" in hooks:
            hooks["cover"](D, ctx)
        else:
            D.page("Research report", "Asset classes across\nmarket regimes", f"How {n_av} investable exposures performed in each of five regimes, 2011 to 2026. Personal views, not investment advice.", cover=True)
            D.brief(f"Equity classes earned the most in Goldilocks ({eqrange('GOLDILOCKS')} a year of excess return over cash), Overheating ({eqrange('OVERHEATING')}) and Early recession ({eqrange('EARLY_RECESSION')}), "
                    f"and lost in Stagflation ({eqrange('STAGFLATION')}). "
                    f"Government bonds {gov_phrase()}. "
                    f"Late recession paid little to the large classes: the best, {CL[late_best].lower()}, earned {exc.loc[late_best, 'LATE_RECESSION'] * 100:+.1f}% and {CL[exc['LATE_RECESSION'].idxmin()].lower()} lost {exc['LATE_RECESSION'].min() * 100:+.1f}%. "
                    f"The current assessment is Early recession with stress, where history favours {', '.join(top['EARLY_RECESSION']['ticker'])} and disfavours {', '.join(bot['EARLY_RECESSION']['ticker'])}. "
                    f"Each regime has only 19 to 23 episodes, so read this as description of 2011 to 2026, not a forecast.")
            D.heading("How to read this report")
            for t in ["Five regimes from the existing detector, unchanged: Goldilocks (strong growth, low inflation), Overheating (strong growth, high inflation), Stagflation (weak growth, high inflation), Early recession (weak growth still deteriorating, low inflation) and Late recession (weak growth that has started to improve). Stress is a secondary flag.",
                      f"{n_av} of {n_tot} exposures in the ETF universe had usable history; {n_tot - n_av} are marked unavailable. Each exposure is represented by its primary ETF and segment ID.",
                      "Sections: universe and coverage, regime history, cross-regime matrices, one section per regime, forward returns, the current regime, a one-page summary, limitations and a segment-level appendix.",
                      "Uncertainty is shown, not hidden: episode counts, whether a Sharpe ratio is statistically different from zero (marked *), and how consistent each result is across episodes."]:
                D.bullet(t, size=9.5, width=150)
        if "part1" in hooks:
            hooks["part1"](D, ctx)
            D.prefix = hooks.get("part2_prefix", "")
        D.page(hooks.get("exec_label", "Executive summary"), hooks.get("exec_title", "The historical playbook"), "Composite rank in each regime: the average of the ranks on excess return over cash, Sharpe ratio and uplift against the exposure's own all-regime average.")
        rows = []
        for r in REGIMES:
            rows.append([RL[r], "Favourable", "   ".join(f"{t.ticker}" for t in top[r].itertuples())])
            rows.append(["", "Unfavourable", "   ".join(f"{t.ticker}" for t in bot[r].itertuples())])
        D.table(["Regime", "", "Representative ETFs (best or worst first)"], rows, widths=[34, 26, 100], aligns=["l", "l", "l"], row=5.6)
        D.heading("By asset class")
        cl_best = {}
        for r in REGIMES:
            c = cls[(cls["regime"] == r) & (cls["overlay"] == "all")].sort_values("sharpe", ascending=False)
            cl_best[r] = c
            c3 = ca[ca["regime"] == r].sort_values("ann_excess", ascending=False)
            D.bullet(f"{RL[r]}: strongest class {CL[c3['asset_class'].iat[0]].lower()} ({c3['ann_excess'].iat[0] * 100:+.1f}% excess a year, Sharpe {c3['sharpe'].iat[0]:.2f}); weakest {CL[c3['asset_class'].iat[-1]].lower()} ({c3['ann_excess'].iat[-1] * 100:+.1f}%, Sharpe {c3['sharpe'].iat[-1]:.2f}).", size=9.5, width=150)
        D.note("Classes with fewer than three exposures (inflation-linked bonds is a single fund) are left out of these statements. Ranking uses exposures with at least 8 episodes in the regime; the semiconductor fund SEMI starts in January 2024 and is shown only in the appendix. Uncertainty qualifies every number here: each regime has 19 to 23 episodes, few Sharpe ratios are distinguishable from zero, and the limitations section explains why.")

        # universe ------------------------------------------------------------------------------------------------------
        D.page("Research universe and data coverage", "What is in the study")
        D.para(f"The universe is the 51 collected ETFs in etfs.yaml. Each segment in segments.yaml with a collected primary fund is one economic exposure: {n_tot} segments. Comparison funds on the same exposure (XDWD, MXWO, VWRP, VUSA, SPXS) are not counted as separate exposures, and nothing was added to the universe. Returns are total returns in USD from adjusted trading-line prices; funds listed in GBP or EUR use own-currency excess over the local cash rate, a documented approximation of a hedged return. Cash is the local risk-free rate.")
        cov = uni.groupby("class_label").agg(segments=("segment_id", "size"), available=("available", "sum")).reindex([CL[c] for c in CLASS_ORDER + ["money_market"]])
        D.table(["Asset class (segments.yaml)", "Segments", "With data"], [[i, int(r.segments), int(r.available)] for i, r in cov.iterrows()] + [["Total", n_tot, n_av]], widths=[90, 35, 35], aligns=["l", "r", "r"])
        D.para(f"{n_av} of {n_tot} exposures have return history; {n_tot - n_av} are unavailable and are excluded from every figure and ranking:", size=10)
        un = uni[~uni["available"]]
        D.table(["Segment", "ETF", "Reason"], [[r.segment_id, r.ticker, short(r.reason if r.reason else "", 62)] for r in un.itertuples()], widths=[42, 18, 100], aligns=["l", "l", "l"], size=8)
        D.para("Money market has no available exposure; it is represented by cash, the benchmark for every excess return.", size=9, color="slate")
        D.heading("Coverage by exposure")
        first = seg[seg["regime"] == "ALL"].set_index("segment_id")
        rows = [[s, tick[s], first.loc[s, "first_date"].strftime("%Y-%m-%d"), int(first.loc[s, "sessions"]), CL[first.loc[s, "asset_class"]]] for s in order]
        D.table(["Segment", "ETF", "First session", "Sessions", "Asset class"], rows, widths=[44, 18, 30, 24, 44], aligns=["l", "l", "l", "r", "l"], size=8, row=5)
        D.note(f"Sessions are classified trading days. Longest available series: each fund from its own start. Common period: {common_start.date()} to {end.date()}, which {len(order) - len(late)} exposures cover; {', '.join(late)} start later and are left out of the common-period figures.")

        # regime overview -----------------------------------------------------------------------------------------------
        rs = regime_summary.copy()
        if not hooks.get("skip_overview"):
            D.page("Historical regime overview", "Five regimes, 2011 to 2026", "Daily classifications from the existing detector (v1.2), unchanged. Stress is a secondary flag.")
            D.chart(timeline_fig(lab), 34)
            D.para("The detector classifies each session from market-implied growth, inflation and stress. Regimes are short: the median episode lasts 14 to 44 sessions. The classified history runs from 7 April 2011 to 24 November 2026, 3,912 sessions in 107 episodes.", size=10)
            rs = regime_summary.copy()
            D.table(["Regime", "Definition", "Episodes", "Sessions", "Share", "Median len", "Stressed"],
                    [[RL[r], short(DEFINITION[r], 34), int(rs.loc[r, "episodes"]), int(rs.loc[r, "sessions"]), f"{rs.loc[r, 'share_pct']:.0f}%", f"{rs.loc[r, 'median_len']:.0f}", f"{rs.loc[r, 'stressed_share_pct']:.0f}%"] for r in REGIMES],
                    widths=[26, 60, 16, 16, 12, 16, 14], aligns=["l", "l", "r", "r", "r", "r", "r"], size=8)
            D.para("Transitions are orderly: Early recession usually moves to Late recession (16 of 20 changes), Late recession to Goldilocks (13 of 19), Overheating to Stagflation (19 of 23). Goldilocks leads to Overheating or Early recession in equal measure.", size=10)
            D.para(f"Current state (assessment of 1 December 2026): Early recession with stress active. Growth score G = {brief['G']:.2f}, inflation I = {brief['I']:.2f}, stress S = {brief['S']:.2f}; the state has persisted since 19 November. It is market-implied, not an official recession or inflation statement.", size=10)

        # cross-regime matrices -----------------------------------------------------------------------------------------
        cm = [("ann_return", "Annualised total return by regime", "Annualised return, %, equal-weight average of segments in each class. Longest available history.", lambda v: f"{v * 100:+.1f}", diverge, -.35, .35),
              ("sharpe", "Sharpe ratio by regime", "Annualised Sharpe ratio of excess return over cash.", lambda v: f"{v:+.2f}", diverge, -1.5, 1.5),
              ("vol", "Volatility by regime", "Annualised volatility of total return, %.", lambda v: f"{v * 100:.1f}", ramp(), 0, .3),
              ("worst_episode_dd", "Worst drawdown within an episode", "Average across segments of the deepest peak-to-trough fall inside any single episode, %.", lambda v: f"{v * 100:.1f}", ramp(COLORS["white"], SERIES[3]).reversed(), -.40, 0),
              ("uplift_excess", "Uplift against each exposure's own average", "Annualised excess return in the regime minus the exposure's all-regime annualised excess return, percentage points.", lambda v: f"{v * 100:+.1f}", diverge, -.20, .20)]
        D.page("Cross-regime performance matrices", "How each asset class behaved", "Equal-weight averages of the available segments in each class; segment detail follows in the appendix. Money market is unavailable.")
        rows_lbl = [f"{CL[c]} ({int(cls[(cls['asset_class'] == c) & (cls['overlay'] == 'all') & (cls['regime'] == 'ALL')]['segments'].iat[0])})" for c in CLASS_ORDER]
        for k, (col, title, sub, fmt, cmap, lo, hi) in enumerate(cm):
            pv = class_pivot(cls, col)
            f = heatmap(pv, fmt=fmt, cmap=cmap, vmin=lo, vmax=hi, height_mm=58, title=title, subtitle=sub, row_labels=rows_lbl[: len(pv)], font=8.5)
            D.chart(f, 58)
            f.savefig(out / f"charts/class_{col}.png", dpi=150, facecolor="white")
        pv_ret = class_pivot(cls, "ann_excess")
        D.para("Number in brackets: segments averaged. Absolute return, excess return, Sharpe and uplift answer different questions: return shows what was earned, Sharpe what was earned per unit of risk, and uplift how far a regime moved an exposure from its own average.", size=9, color="slate", width=150)
        D.page("Cross-regime performance matrices", "Excess return, downside and frequency")
        for col, title, sub, fmt, cmap, lo, hi in [("ann_excess", "Annualised excess return over cash", "Percent a year, longest available history.", lambda v: f"{v * 100:+.1f}", diverge, -.25, .25)]:
            D.chart(heatmap(class_pivot(cls, col), fmt=fmt, cmap=cmap, vmin=lo, vmax=hi, height_mm=58, title=title, subtitle=sub, row_labels=rows_lbl, font=8.5), 58)
        cc = class_pivot(cls_c, "sharpe")
        D.chart(heatmap(cc.reindex(index=class_pivot(cls, "sharpe").index), fmt=lambda v: f"{v:+.2f}", cmap=diverge, vmin=-1.5, vmax=1.5, height_mm=58, title="Sharpe ratio, common period", subtitle=f"Same measure over {common_start.date()} to {end.date()} for the {len(order) - len(late)} exposures with history throughout.", row_labels=rows_lbl, font=8.5), 58)
        D.chart(heatmap(class_pivot(cls_c, "ann_excess").reindex(index=class_pivot(cls, "sharpe").index), fmt=lambda v: f"{v * 100:+.1f}", cmap=diverge, vmin=-.25, vmax=.25, height_mm=58, title="Excess return, common period", subtitle="Percent a year.", row_labels=rows_lbl, font=8.5), 58)
        D.page("Cross-regime performance matrices", "Downside, frequency and episode returns")
        ct = cls[(cls["overlay"] == "all") & cls["regime"].isin(REGIMES)]
        for col, title, fmt in (("downside_dev", "Downside deviation, % a year", lambda v: f"{v * 100:.1f}"), ("pos_day_freq", "Share of days with a positive return, %", lambda v: f"{v * 100:.0f}"),
                                ("pos_episode_share", "Share of episodes with a positive return, %", lambda v: f"{v * 100:.0f}"), ("median_episode_return", "Median episode return, %", lambda v: f"{v * 100:+.1f}")):
            D.chart(heatmap(class_pivot(cls, col), fmt=fmt, cmap=ramp() if col != "median_episode_return" else diverge, vmin=(0 if col != "median_episode_return" else -.08), vmax=({"downside_dev": .2, "pos_day_freq": .65, "pos_episode_share": 1.0}.get(col, .08)), height_mm=50, title=title, subtitle="Equal-weight average across segments in the class.", row_labels=rows_lbl, font=8), 50)
        sc = scatter_fig(seg, ranks)
        D.page("Cross-regime performance matrices", "Risk and return, regime by regime", "Each dot is an investable exposure (segment).")
        D.chart(sc, 150)
        D.para("Equities sit at the top and right in Early recession and Overheating; government bonds cluster near zero excess return with lower risk, and drift lowest in Goldilocks and Late recession.", size=9.5, width=150)
        D.page("Cross-regime performance matrices", "Correlation and episode paths")
        D.chart(corr_fig(ce, reg), 150)
        D.note("Daily excess returns of equal-weight asset-class series, sessions in each regime. Equity-like classes move together in every regime; government bonds are close to uncorrelated or negatively correlated with equities in the stressed regimes. The sixth panel is all regimes.")
        D.page("Cross-regime performance matrices", "Performance during historical episodes")
        D.chart(cum_fig(ce, reg), 150)

        # five regime sections ----------------------------------------------------------------------------------------
        eq = ce["equity"]
        seg_ret = exc_wide
        for r in REGIMES:
            x = ranks[r]
            cx = ca[ca["regime"] == r].sort_values("sharpe", ascending=False)
            same = (reg == r)
            sub = seg_ret.loc[same]
            corr_eq = {}
            for s in order:
                ins = uni.set_index("segment_id").loc[s, "instrument_id"]
                if ins in sub.columns and uni.set_index("segment_id").loc[s, "asset_class"] != "equity":
                    corr_eq[s] = sub[ins].corr(ce.loc[same, "equity"])
            corr_eq = pd.Series(corr_eq).dropna().sort_values()
            D.page(f"Regime {REGIMES.index(r) + 1} of 5", RL[r], f"{DEFINITION[r].capitalize()}. {int(rs.loc[r, 'episodes'])} episodes, {int(rs.loc[r, 'sessions'])} sessions ({rs.loc[r, 'share_pct']:.0f}% of the period); stress was flagged in {rs.loc[r, 'stressed_share_pct']:.0f}% of them.")
            best, worst = x.head(1).iloc[0], x.tail(1).iloc[0]
            top_sh = x.sort_values("sharpe", ascending=False).head(3)
            sig_n = int(x["sig"].sum())
            cl_ret = cls[(cls["regime"] == r) & (cls["overlay"] == "all")].set_index("asset_class")
            D.brief(f"{CL[cx['asset_class'].iat[0]]} had the best risk-adjusted record (Sharpe {cx['sharpe'].iat[0]:.2f}) and {CL[cx['asset_class'].iat[-1]].lower()} the weakest ({cx['sharpe'].iat[-1]:.2f}). "
                    f"At exposure level {best['ticker']} ({best['segment_id']}) ranked first and {worst['ticker']} ({worst['segment_id']}) last. "
                    f"Only {sig_n} of {len(x)} exposures have a Sharpe ratio statistically different from zero, so rankings are descriptive.")
            D.heading("Evidence")
            D.bullet(f"Best performers (annualised excess return over cash): " + ", ".join(f"{t.ticker} {pct(t.ann_excess)}" for t in x.sort_values("ann_excess", ascending=False).head(4).itertuples()) + ".", size=9.5)
            D.bullet(f"Worst performers: " + ", ".join(f"{t.ticker} {pct(t.ann_excess)}" for t in x.sort_values("ann_excess").head(4).itertuples()) + ".", size=9.5)
            D.bullet(f"Strongest risk-adjusted returns: " + ", ".join(f"{t.ticker} (Sharpe {t.sharpe:.2f})" for t in top_sh.itertuples()) + ".", size=9.5)
            prot = x[(x["ann_excess"] > 0)].sort_values("median_episode_dd", ascending=False).head(3)
            D.bullet("Downside protection with positive excess return: " + (", ".join(f"{t.ticker} (median episode drawdown {pctu(t.median_episode_dd)})" for t in prot.itertuples()) if len(prot) else "no exposure combined positive excess return with shallow drawdowns") + ".", size=9.5)
            D.bullet("Diversification from equities in this regime (lowest correlation of daily excess returns with the equity class): " + ", ".join(f"{tick[s]} ({v:+.2f})" for s, v in corr_eq.head(3).items()) + ".", size=9.5)
            up = x.sort_values("uplift_excess", ascending=False)
            D.bullet("More attractive than their own average: " + ", ".join(f"{t.ticker} ({t.uplift_excess * 100:+.1f} pp)" for t in up.head(3).itertuples()) + ". Less attractive: " + ", ".join(f"{t.ticker} ({t.uplift_excess * 100:+.1f} pp)" for t in up.tail(3).itertuples()) + ".", size=9.5)
            cons = x.head(5)
            D.bullet("Consistency across episodes (share of episodes with positive excess return) for the five best-ranked: " + ", ".join(f"{t.ticker} {t.pos_excess_episode_share * 100:.0f}%" for t in cons.itertuples()) + f" of about {int(x['episodes'].median())} episodes; for the five worst: " + ", ".join(f"{t.ticker} {t.pos_excess_episode_share * 100:.0f}%" for t in x.tail(5).itertuples()) + ".", size=9.5)
            st = seg[(seg["regime"] == r) & (seg["overlay"].isin(["stressed", "calm"]))].groupby(["overlay", "asset_class"])["ann_excess"].mean().unstack(0)
            D.bullet("Stressed against calm sessions in this regime (excess return a year): " + "; ".join(f"{CL[c].lower()} {st.loc[c, 'stressed'] * 100:+.0f}% stressed against {st.loc[c, 'calm'] * 100:+.0f}% calm" for c in ["equity", "government_bond", "corporate_credit"] if c in st.index and not st.loc[c].isna().any()) + ".", size=9.5)
            D.heading("Interpretation")
            D.para("Economic interpretation, not tested: " + MECHANISM[r], size=9.5, color="slate", width=150)
            D.heading("Conclusion")
            fav, unf = x.head(8), x.tail(8).iloc[::-1]
            D.para(f"Historically favourable: {', '.join(fav['ticker'].head(5))}. Historically unfavourable: {', '.join(unf['ticker'].head(5))}. The ordering is a statement about 2011 to 2026 and about {int(x['episodes'].median())} episodes, not a forecast.", size=10, width=150)
            hdr = ["#", "Segment", "ETF", "Excess", "Sharpe", "Uplift", "Epis +", "Ep"]
            def rows_of(df, start):
                return [[int(t.rank) if start else int(t.rank), t.segment_id, t.ticker + ("*" if t.sig else ""), pct(t.ann_excess), f"{t.sharpe:+.2f}", f"{t.uplift_excess * 100:+.1f}", f"{t.pos_excess_episode_share * 100:.0f}%", int(t.episodes)] for t in df.itertuples()]
            D.para("Favourable exposures (rank 1 is best of " + str(len(x)) + "; * Sharpe ratio distinguishable from zero):", size=9, width=150)
            D.table(hdr, rows_of(fav, True), widths=[10, 44, 20, 22, 18, 18, 16, 12], aligns=["r", "l", "l", "r", "r", "r", "r", "r"], size=8.5, row=5.2)
            D.para("Unfavourable exposures:", size=9, width=150)
            D.table(hdr, rows_of(unf, False), widths=[10, 44, 20, 22, 18, 18, 16, 12], aligns=["r", "l", "l", "r", "r", "r", "r", "r"], size=8.5, row=5.2)
            D.note("Excess: annualised return over cash, %. Uplift: percentage points against the exposure's all-regime excess return. Epis +: share of episodes with a positive excess return. Ep: number of episodes.")

        # forward -------------------------------------------------------------------------------------------------------
        D.page("Forward performance", "What followed each regime", "Secondary analysis. Windows start the session after a regime label is observed.")
        D.para("This section is different from the five regime sections. Those measure returns earned during a regime, once it is in force. This section measures returns over the next 1, 3, 6 and 12 months from the first session of an identified regime, so it answers what an investor who observed the regime that day would have experienced next. Windows overlap heavily, which is why the number of regime episodes, not windows, limits what can be concluded.", size=10)
        fc = fwd.groupby(["seg_class", "regime", "horizon"])[["mean_excess", "uplift_excess", "hit_rate_excess"]].mean().reset_index().rename(columns={"seg_class": "asset_class"})
        fc.to_csv(out / "tables/forward_by_asset_class.csv", index=False)
        H = ["1m", "3m", "6m", "12m"]
        fig, axes = plt.subplots(2, 2, figsize=fig_size(140), facecolor=COLORS["white"])
        for ax, h in zip(axes.ravel(), H):
            p = fc[(fc["horizon"] == h) & fc["regime"].isin(REGIMES)].pivot(index="asset_class", columns="regime", values="uplift_excess").reindex(index=CLASS_ORDER, columns=REGIMES) * 100
            m = p.to_numpy(float)
            ax.imshow(np.ma.masked_invalid(m), cmap=diverge, vmin=-12 if h == "12m" else -6, vmax=12 if h == "12m" else 6)
            ax.set_xticks(range(5), ["Gold", "Over", "Stag", "Early", "Late"], fontsize=7)
            ax.set_yticks(range(len(CLASS_ORDER)), ["Equity", "Sector", "Factor", "Gov bond", "Credit", "Infl-link"], fontsize=7)
            for i in range(m.shape[0]):
                for j in range(m.shape[1]):
                    if not np.isnan(m[i, j]):
                        ax.text(j, i, f"{m[i, j]:+.1f}", ha="center", va="center", fontsize=7, color=text_color(diverge, Normalize(-12 if h == "12m" else -6, 12 if h == "12m" else 6), m[i, j]))
            ax.set_title(f"Next {h[:-1]} month{'s' if h != '1m' else ''}", fontsize=9, fontweight="semibold", color=COLORS["ink"], loc="left")
            ax.tick_params(length=0)
            for s in ax.spines.values():
                s.set_visible(False)
        fig.text(0.01, 0.012, "Forward excess return over cash after the regime label minus the same measure over all sessions,\npercentage points, equal-weight classes.", fontsize=7, color=COLORS["slate"], va="bottom")
        fig.subplots_adjust(left=.14, right=.99, top=.93, bottom=.11, hspace=.35, wspace=.3)
        D.chart(fig, 140)
        D.para("Reading the chart: a positive number means the exposure did better than its own average over the following window when that regime had just been identified. Uplift is relative, so an exposure can have a positive uplift and still lose money.", size=9, color="slate", width=150)
        for r in REGIMES:
            D.cont() if False else None
        D.page("Forward performance", "Forward rankings by regime")
        fr = fwd[fwd["horizon"].isin(["3m", "12m"]) & fwd["regime"].isin(REGIMES)]
        for r in REGIMES:
            D.heading(RL[r])
            for h in ("3m", "12m"):
                z = fr[(fr["regime"] == r) & (fr["horizon"] == h)].sort_values("mean_excess", ascending=False)
                D.para(f"Next {h[:-1]} months, mean excess return over cash (uplift against all sessions in pp; episodes): best " + ", ".join(f"{t.ticker} {t.mean_excess * 100:+.1f}% ({t.uplift_excess * 100:+.1f}; {int(t.episodes)} ep)" for t in z.head(3).itertuples()) + "; worst " + ", ".join(f"{t.ticker} {t.mean_excess * 100:+.1f}% ({t.uplift_excess * 100:+.1f}; {int(t.episodes)} ep)" for t in z.tail(3).itertuples()) + ".", size=9, width=150, gap=1.5)
        D.note("Segment-level forward statistics for every horizon, regime and exposure are in tables/forward_by_segment.csv.")

        # current ---------------------------------------------------------------------------------------------------------
        D.page("Current regime assessment", "Early recession, with stress", f"Assessment dated 1 December 2026 (regime data to 24 November); state persisted since {brief['persisted_state_start']}.")
        eqf = fc[(fc["asset_class"].isin(["equity"])) & (fc["regime"] == "EARLY_RECESSION")].set_index("horizon")
        eqa = fc[(fc["asset_class"].isin(["equity"])) & (fc["regime"] == "ALL")].set_index("horizon")
        gvf = fc[(fc["asset_class"] == "government_bond") & (fc["regime"] == "EARLY_RECESSION")].set_index("horizon")
        D.brief(f"The detector reads weak growth (G = {brief['G']:.2f}), low market-implied inflation (I = {brief['I']:.2f}) and elevated stress (S = {brief['S']:.2f}). "
                f"In this regime history ranks {', '.join(cur.head(3)['ticker'])} first and {', '.join(cur.tail(3)['ticker'])} last. "
                f"After an Early-recession label, broad equity earned {eqf.loc['3m', 'mean_excess'] * 100:+.1f}% over the next 3 months against {eqa.loc['3m', 'mean_excess'] * 100:+.1f}% in all sessions, "
                f"but {eqf.loc['12m', 'mean_excess'] * 100:+.1f}% over 12 months against {eqa.loc['12m', 'mean_excess'] * 100:+.1f}%; government bonds earned {gvf.loc['12m', 'mean_excess'] * 100:+.1f}% over 12 months.")
        fe = fwd[(fwd["regime"] == "EARLY_RECESSION") & fwd["horizon"].isin(["3m", "12m"])]
        cmp_rows = []
        for t in cur.itertuples():
            a3 = fe[(fe["segment_id"] == t.segment_id) & (fe["horizon"] == "3m")]
            a12 = fe[(fe["segment_id"] == t.segment_id) & (fe["horizon"] == "12m")]
            cmp_rows.append([int(t.rank), t.segment_id, t.ticker + ("*" if t.sig else ""), pct(t.ann_excess), f"{t.sharpe:+.2f}", pct(a3["mean_excess"].iat[0], 1) if len(a3) else "n/a", pct(a12["mean_excess"].iat[0], 1) if len(a12) else "n/a"])
        D.heading("All available exposures, ranked")
        D.table(["#", "Segment", "ETF", "In-regime excess", "Sharpe", "Next 3m", "Next 12m"], cmp_rows, widths=[10, 50, 20, 28, 18, 17, 17], aligns=["r", "l", "l", "r", "r", "r", "r"], size=8, row=5)
        D.note("In-regime excess: annualised return over cash during Early recession sessions. Next 3m and 12m: mean excess return over the following 63 and 252 sessions from Early-recession starts. * Sharpe distinguishable from zero. The stressed subset ranks similarly: see tables/segment_by_regime_longest.csv (overlay = stressed).")
        D.para("What this means: in this sample, equity exposures (global value, emerging markets, US large cap, Japan, quality) did best during Early-recession sessions, while short-dated Treasuries, inflation-linked bonds, REITs and US financials did worst. The label is only days old, so no outcome has yet been realised, and the ordering rests on about 21 episodes.", size=10)
        if "part1" in hooks:
            D.note("Historical ordering only, not a recommendation or a forecast: see Parts 3 and 4.")

        # summary map -------------------------------------------------------------------------------------------------------
        D.page("Summary", "Favourable and unfavourable exposures", "F: top quartile of the composite rank in that regime. U: bottom quartile.")
        rows = []
        for s in order:
            cells = [s, tick[s]]
            for r in REGIMES:
                x = ranks[r].set_index("segment_id")
                if s not in x.index:
                    cells.append("")
                    continue
                q = x.loc[s, "rank"] / len(x)
                cells.append("F" if q <= .25 else "U" if q > .75 else "·")
            rows.append(cells)
        D.table(["Segment", "ETF"] + ["Gold", "Over", "Stag", "Early", "Late"], rows, widths=[48, 20, 18, 18, 18, 18, 18], aligns=["l", "l", "r", "r", "r", "r", "r"], size=8, row=5)
        D.note("Gold = Goldilocks, Over = Overheating, Stag = Stagflation, Early/Late = Early/Late recession. A dot is the middle half. Ranks are not forecasts.")

        if "parts345" in hooks:
            hooks["parts345"](D, ctx)
            D.prefix = ""

        # limitations ---------------------------------------------------------------------------------------------------------
        D.page("Research limitations", "What the evidence does not establish")
        for t in [
            f"Short regimes, few episodes: each regime has 19 to 23 episodes, median length 14 to 44 sessions. Only a handful of Sharpe ratios are distinguishable from zero, and a permutation test of the regime labels found no class-by-regime premium significant at 5%. Treat orderings as description, not proof that regimes cause the differences.",
            "One sample, one market: 15.6 years, 2011 to 2026, dominated by a long US bull market; no 2008 crisis (the first valid label is 7 April 2011), no earlier inflation regime. Equity outperformance in most regimes reflects that sample.",
            "Partly circular regime labels: growth and stress are estimated from the S&P 500, Nasdaq, VIX and credit spreads, so equity returns in each regime are in part built from the same prices. The 'rebound' after an Early-recession label is most likely this effect.",
            f"Coverage: {n_av} of {n_tot} exposures. {n_tot - n_av} are unavailable (no price history or unverified identity); money market and inflation-linked bonds are thin (one inflation-linked exposure), so those class rows are close to a single fund.",
            "Return basis: Yahoo adjusted prices are restated and not point-in-time; GBP and EUR lines use own-currency excess return rather than USD returns with hedging; bond-fund distribution adjustments are unverified for some funds (IEMB, IGLO). Commodities, gold and currencies are outside the funded universe.",
            "Averages hide dispersion: class numbers are equal-weight averages of segments with different histories. Segment results are in the appendix and CSV tables.",
            "Forward windows overlap, so effective sample size is the number of regime episodes; forward figures are historical averages, not forecasts. The current regime has no realised outcome yet.",
            "Statistical qualification used throughout: stationary-bootstrap Sharpe intervals from the sealed run (marked *), episode counts, and the share of episodes with positive excess return. Nothing in this report is investment advice or approval of a fund.",
        ]:
            D.bullet(t, size=9.5, width=150)

        # appendix: segment heatmaps -------------------------------------------------------------------------------------------
        order_lbl = [f"{s}  {tick[s]}" for s in order]
        for col, title, sub, fmt, cmap, lo, hi in [
            ("ann_return", "Annualised total return", "Percent a year, longest available history, by segment.", lambda v: f"{v * 100:+.0f}", diverge, -.35, .35),
            ("ann_excess", "Annualised excess return over cash", "Percent a year by segment.", lambda v: f"{v * 100:+.0f}", diverge, -.35, .35),
            ("sharpe", "Sharpe ratio", "Annualised, by segment.", lambda v: f"{v:+.1f}", diverge, -1.5, 1.5),
            ("vol", "Volatility", "Annualised, percent, by segment.", lambda v: f"{v * 100:.0f}", ramp(), 0, .35),
            ("worst_episode_dd", "Worst drawdown within an episode", "Percent, by segment.", lambda v: f"{v * 100:.0f}", ramp(COLORS["white"], SERIES[3]).reversed(), -.5, 0),
            ("uplift_excess", "Uplift against own all-regime average", "Percentage points of annualised excess return, by segment.", lambda v: f"{v * 100:+.0f}", diverge, -.25, .25),
        ] + ([("pos_day_freq", "Share of days with a positive return", "Percent of sessions in the regime, by segment.", lambda v: f"{v * 100:.0f}", diverge, .40, .60),
              ("median_episode_return", "Median episode total return", "Percent over a whole regime episode, by segment.", lambda v: f"{v * 100:+.0f}", diverge, -.10, .10),
              ("episodes", "Number of regime episodes", "Episodes of the regime in each exposure's own history, by segment. Cells under 8 are blanked in every other table.", lambda v: f"{v:.0f}", ramp(), 0, 25)] if hooks else []):
            D.page("Appendix: segment level", title, sub)
            f = heatmap(seg_pivot(seg, col, order), fmt=fmt, cmap=cmap, vmin=lo, vmax=hi, height_mm=178, title="", subtitle="", row_labels=order_lbl, font=7.5)
            f.savefig(out / f"charts/segment_{col}.png", dpi=150, facecolor="white")
            D.chart(f, 178)
        D.page("Appendix: segment level", "Common period against longest history", f"Sharpe ratio in each regime, common period {common_start.date()} to {end.date()}.")
        cs = seg_pivot(seg_c, "sharpe", [s for s in order if s not in late])
        D.chart(heatmap(cs, fmt=lambda v: f"{v:+.1f}", cmap=diverge, vmin=-1.5, vmax=1.5, height_mm=170, title="", subtitle="", row_labels=[f"{s}  {tick[s]}" for s in cs.index], font=7.5), 170)
        out_pdf = out / pdf_name
        D.r.save(out_pdf)
    (out / "manifest.json").write_text(json.dumps({"built_at": STAMP, "sealed_run": "20261125T231059Z-6fbd7372", "segments_total": n_tot, "segments_available": n_av,
                                                  "unavailable": un["segment_id"].tolist(), "common_period": [str(common_start.date()), str(end.date())], "late_starters": late,
                                                  "pages": D.r.pages}, indent=2))
    return out_pdf


if __name__ == "__main__":
    path = build(ROOT / "research/market_regime/regime_research_report" / STAMP)
    print(path)
