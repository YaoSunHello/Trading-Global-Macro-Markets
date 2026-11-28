"""Strategist-style regime brief: today's call, Willer and Saunders' rules, our point-in-time test.

Presentation only. Reads the sealed 25/11/2026 evidence archive (labels, saved
as-of assessment and its live input rows); collects no data, refits nothing and
leaves detector thresholds untouched. Reuses yao_a4_report@1.0.0, the shared
palette/chart style and the existing regime timeline.
"""
import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
import math
from pathlib import Path
import shutil
import subprocess

import pandas as pd

from research_reporting import COLORS, SERIES, chart_style, register_fonts, style_identity
from research_reporting.pdf import A4Report
from .performance_report import accepted_window
from .run import ROOT, sha256, verify_run
from .themed_report import DEFAULT_SOURCE, timeline

AUTHOR = "Yao Sun"
AUTHORS = "Willer and Saunders"
FOOTER = ("This report is for research purposes only and is not investment advice; "
          "any accompanying video is for entertainment purposes only.")
SOURCE_LABEL = "MacroDB (Yahoo, FRED) point-in-time inputs"
# The authored narrative was reviewed against this exact sealed evidence.
SOURCE_MANIFEST = "0770a792b44ef146772c5ef3228e4ef0fddb87c568015a5177aeb8028006180d"
SEMIBOLD = ROOT / "assets/fonts/inter/Inter-SemiBold.ttf"
AXIS_DATES = "%b-%y"   # chart axes, e.g. Jun-25; exact dates in text use dd/mm/yyyy
BOTTOM = 252           # last usable y (mm); page number sits at 258
REGIME_NAMES = {"GOLDILOCKS": "Goldilocks", "OVERHEATING": "Overheating", "STAGFLATION": "Stagflation",
                "EARLY_RECESSION": "Early recession", "LATE_RECESSION": "Late recession",
                "UNDEFINED": "Undefined"}

# Willer and Saunders' empirical Sharpe ratios by regime, monthly since the early 1970s,
# read off their chart (about +/-0.1); see docs/WILLER_RULE_CATALOG.md section D2.
# Columns: Goldilocks, Overheating, Stagflation, Early recession, Late recession.
EMPIRICAL_SHARPE = (
    ("US equities (S&P 500)", (1.0, .3, -.1, 0., 1.45)),
    ("US Treasuries", (.33, -.1, .23, 1.9, .32)),
    ("Credit (excess return)", (.7, -.05, -.18, -.5, 1.7)),
    ("Commodities", (.37, .9, -.2, -.9, .87)),
    ("US dollar (DXY)", (-.28, .22, .33, -.28, -.15)),
)

# One-sentence index of every rule referenced in the brief (IDs follow docs/WILLER_RULE_CATALOG.md).
RULE_INDEX = (
    ("P1", "Growth and inflation are the two forces that define four regimes."),
    ("P2", "Recession splits into early and late phases; risky assets do worst early and best late."),
    ("P3", "Readings near trend misclassify regimes, so a buffer zone is needed around zero."),
    ("P4", "Market prices lead economic releases; jobs data lag and should not date regimes."),
    ("P5", "Measure trend as distance from the 200-day average, not year-on-year change."),
    ("G1", "The S&P 500's distance from its 200-day average tracks the ISM manufacturing survey."),
    ("G3", "Early recession: growth below its 3-month average; late recession: above it."),
    ("G10", "Consumer discretionary relative to staples, against its 55-day average, gauges growth."),
    ("G11", "The copper/gold ratio confirms turns in the growth cycle."),
    ("E2", "Equities below their 200-day average is the simplest risk-off signal."),
    ("I1", "Oil leads producer and consumer prices, so inflation gauges should include oil."),
    ("I3", "Inflation breakevens fall into recessions and rebound before recoveries."),
    ("S1", "Stress gauge: the highest one-year z-score of volatility and spreads; above 2, cut risk."),
)


def ddmmyyyy(value):
    return pd.Timestamp(value).strftime("%d/%m/%Y")


def load(source):
    verify_run(source)
    if sha256(source / "manifest.json") != SOURCE_MANIFEST:
        raise ValueError("Narrative targets the reviewed 25/11/2026 archive; review newer evidence separately")
    current = json.loads((source / "live_snapshot/summary.json").read_text())
    if current["status"] != "ASOF_ASSESSMENT":
        raise ValueError("Needs a saved valid as-of assessment")
    labels = pd.read_parquet(source / "inputs/historical_labels.parquet")
    assessment = pd.read_parquet(source / "live_snapshot/assessment.parquet")
    scores = pd.concat([labels, assessment]).sort_index()
    if scores.index.has_duplicates:
        raise ValueError("Assessment session duplicates a historical label")
    live = pd.read_csv(source / "live_snapshot/freshness.csv").set_index("feature")
    files = ("manifest.json", "live_snapshot/summary.json", "inputs/historical_labels.parquet",
             "live_snapshot/assessment.parquet", "live_snapshot/freshness.csv")
    return current, labels, scores, live, {name: sha256(source / name) for name in files}


def _spread(values, gap):
    """Nudge direct end labels apart so they never overlap."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    placed = list(values)
    for a, b in zip(order, order[1:]):
        if placed[b] - placed[a] < gap:
            placed[b] = placed[a] + gap
    return placed


def panel(axis, frame, series, title, *, months, threshold=None, band=None):
    """Theme panel: white, Linen y-grid only, direct end labels, no legend, takeaway title."""
    import matplotlib.dates as mdates
    from matplotlib.font_manager import FontProperties

    if band:
        axis.axhspan(-band, band, color=COLORS["linen"], alpha=.7, lw=0, zorder=0)
    if threshold is not None:
        axis.axhline(threshold, color=COLORS["slate"], lw=.7, ls=(0, (3, 2)), zorder=1)
    axis.axhline(0, color=COLORS["slate"], lw=.4, zorder=1)
    ends = []
    for column, label, color, width in series:
        data = frame[column].dropna()
        axis.plot(data.index, data.values, color=color, lw=width, zorder=3)
        ends.append((float(data.iloc[-1]), label, color))
    low, high = axis.get_ylim()
    for (value, label, color), y in zip(ends, _spread([v for v, _, _ in ends], (high - low) * .09)):
        axis.annotate(f"{label} {value:+.2f}", (frame.index[-1], y), xytext=(4, 0),
                      textcoords="offset points", va="center", fontsize=6.5,
                      color=COLORS["ink"] if color in (SERIES[1], SERIES[3], SERIES[5]) else color)
    axis.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=1, interval=months))
    axis.xaxis.set_major_formatter(mdates.DateFormatter(AXIS_DATES))
    axis.tick_params(labelsize=7, length=0)
    axis.set_xlim(frame.index[0], frame.index[-1])
    axis.set_title(title, loc="left", pad=6)
    axis.title.set_fontproperties(FontProperties(fname=SEMIBOLD, size=8.5))


def chart_row(left, right, *, height):
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(160 / 25.4, height / 25.4))
    for axis, (frame, series, title, options) in zip(axes, (left, right)):
        panel(axis, frame, series, title, **options)
    fig.subplots_adjust(left=.05, right=.88, top=.86, bottom=.14, wspace=.42)
    return fig


def history_chart(labels):
    """Reuse the reviewed timeline; only the date axis and takeaway title change."""
    import matplotlib.dates as mdates
    from matplotlib.font_manager import FontProperties

    figure = timeline(labels)
    figure.set_size_inches(160 / 25.4, 40 / 25.4)
    figure.subplots_adjust(left=.15, right=.99, top=.84, bottom=.27, hspace=.3)
    for ax in figure.axes:
        ax.tick_params(labelsize=7)
    figure.axes[-1].tick_params(axis="x", rotation=0)
    axis = figure.axes[-1]
    axis.xaxis.set_major_locator(mdates.YearLocator(2, month=1, day=1))
    axis.xaxis.set_major_formatter(mdates.DateFormatter(AXIS_DATES))
    for loc in ("left", "center", "right"):
        figure.axes[0].set_title("", loc=loc)
    figure.text(.02, .95, "Regimes rotate often; no state lasts long", va="top",
                fontproperties=FontProperties(fname=SEMIBOLD, size=10.5), color=COLORS["ink"])
    return figure


def table(report, y, columns, rows, *, size=9, gap=2):
    """Borderless table: Antic header, Ink rule under it, Linen hairlines between rows.

    A left-aligned cell may be (main, sub): the sub line is set in Slate below the main text.
    """
    step = size * .45
    for x, label, align, _ in columns:
        report.text(x, y, label.upper(), role="label", size=8.5, tracking=.6, align=align)
    report.line(y + 4.6, color="ink")
    y += 7
    for row in rows:
        height = 1
        for (x, _, align, width), cell in zip(columns, row):
            if align == "right":
                report.number(x, y, cell, size=size)
                continue
            main, sub = cell if isinstance(cell, tuple) else (cell, "")
            lines = [(line, "ink") for line in report.wrap(main, width, size=size)]
            lines += [(line, "slate") for line in (report.wrap(sub, width, size=size - .5) if sub else [])]
            for i, (line, color) in enumerate(lines):
                report.text(x, y + i * step, line, size=size if color == "ink" else size - .5, color=color)
            height = max(height, len(lines))
        y += height * step + gap
        report.line(y - 1.3)
        y += 1.3
    return y + 1.5


def caption(report, y, text):
    return report.paragraph(25, y + 1, text, size=8, color="slate", leading=1.3) + 4


def heading(report, y, text, lead=None):
    """Section heading, optionally followed by a one-line punchy takeaway."""
    y = report.heading(y, text)
    if lead:
        y = report.paragraph(25, y, lead, size=9.5, role="strong", width=160, leading=1.4) + 1
    return y


def grid(report, y, cells, *, width=76, size=8.5):
    """Two-column grid of (title, body, refs) cells, read left to right."""
    step = size * .48
    for row in range(0, len(cells), 2):
        bottom = y
        for col, (title, body, refs) in enumerate(cells[row:row + 2]):
            x = 25 + col * (width + 8)
            report.text(x, y, title, size=9.5, role="strong")
            lines = report.wrap(f"{body} [{refs}]", width, size=size)
            for i, line in enumerate(lines):
                report.text(x, y + 5 + i * step, line, size=size)
            bottom = max(bottom, y + 5 + len(lines) * step)
        y = bottom + 4
    return y


def section_page(report, header, title):
    """Continuation page: author/date label, then an H2 heading instead of a full title."""
    report.page(header, "")
    return report.heading(32, title)


def fits(y, page):
    if y > BOTTOM:
        raise ValueError(f"Page {page} overflows the content area ({y:.1f} mm > {BOTTOM} mm)")


def generate(source, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    source, output = Path(source).resolve(), Path(output).resolve()
    current, labels, scores, live, source_hashes = load(source)
    fonts = ROOT / "assets/fonts"
    register_fonts(fonts)
    identity = style_identity(ROOT / "yao-secret-theme.md")
    output.mkdir(parents=True, exist_ok=False)

    day = pd.Timestamp(current["assessment_session"])
    session = ddmmyyyy(day)
    started = ddmmyyyy(current["persisted_state_start"])
    rendered = datetime.now(timezone.utc)
    header = f"{AUTHOR}  |  {rendered.strftime('%d/%m/%Y')}"
    regime = REGIME_NAMES[current["regime"]]
    G, Gm, I, S = (current[k] for k in ("G", "G_mean63", "I", "S"))
    z, raw = live["value"], live["raw"]
    pct = lambda name: f"{100 * (math.exp(raw[name]) - 1):+.1f}%"  # noqa: E731
    seen = lambda name: ddmmyyyy(live.loc[name, "observation_date"])  # noqa: E731
    stress_names = {"s_vix": "VIX", "s_rates": "10-year yield volatility",
                    "s_oil": "Brent volatility", "s_credit": "credit spread"}
    driver = max(stress_names, key=lambda k: z[k])

    raw_regime = labels.regime_raw
    run_start = raw_regime.index[raw_regime.ne(raw_regime.shift())][-1]
    if raw_regime.iloc[-1] != current["regime"]:
        raise ValueError("Narrative assumes the raw and persisted regimes agree at the cutoff")
    first_raw = ddmmyyyy(run_start)

    history = accepted_window(labels)
    year = history.loc[f"{day.year}-01-01":]
    switches = int(year.regime.ne(year.regime.shift()).iloc[1:].sum())
    share = history.regime.value_counts(normalize=True)
    stressed_share = float(history.stressed.astype(float).mean())

    ledger = {"assessment_session": session, "G": G, "G_mean63": Gm, "I": I, "S": S,
              "regime": current["regime"], "stressed": current["stressed"], "raw_signal_first": first_raw,
              "confirmed": started, "features": {k: {"z": float(z[k]), "raw": float(raw[k]),
                                                     "observation_date": live.loc[k, "observation_date"]}
                                                 for k in live.index}}
    report = A4Report(fonts, source=SOURCE_LABEL, as_of=session, footer=FOOTER,
                      title="Market regime brief | Yao's Secret")
    report.canvas.setAuthor(AUTHOR)
    recent = scores.loc[day - pd.DateOffset(years=2):]
    last_year = scores.loc[day - pd.DateOffset(years=1):]

    with chart_style(require_fonts=True):
        # Page 1: the judgement and why ---------------------------------------------------
        y = report.page(header, f"{regime}, under stress")
        y = report.brief(y, (
            f"On {session} the US market regime reads {regime.lower()} with the stress flag on: growth is "
            f"weak and below its three-month trend, inflation pricing is falling and volatility is high. "
            f"Confirmed on {started}, the call is young."))
        y = heading(report, y, "Observed macro factors")
        y = table(report, y, [(25, "Factor", "left", 44), (72, "Empirical rule", "left", 46),
                              (138, "Current value", "right", 0), (143, "Next shift if", "left", 42)], [
            (("Growth score G", "Equities, cyclicals, copper/gold vs trend"),
             "Weak below −0.25, strong above +0.25 [P1, P3]", f"{G:+.2f}",
             "G above +0.25: Goldilocks"),
            (("Growth momentum", "G's own 63-day average"),
             "G below its average = early, above = late recession [G3]", f"{Gm:+.2f}",
             f"G above {Gm:+.2f}: late recession"),
            (("Inflation score I", "Breakevens and oil vs trend"),
             "Low below −0.25, high above +0.25 [P1, P3]", f"{I:+.2f}",
             "I above +0.25: stagflation"),
            (("Stress score S", "Highest of four stress gauges"),
             "Flag on above 2, off after 5 sessions below 2 [S1]", f"{S:+.2f}",
             "S below 2 for 5 sessions: flag off"),
        ])
        y = caption(report, y, (
            "G, I and S drive the call; they are not regimes. G and I set one of five regimes, S adds a "
            "stress flag; all are z-scores. A new regime needs 5 consecutive sessions: the early recession "
            f"reading first appeared on {first_raw} and was confirmed on {started}. Next data to watch: "
            f"the daily closes after {session}."))
        y = heading(report, y + 2, f"According to {AUTHORS}")
        y = caption(report, y - 1, (
            "Method: every month since the early 1970s is sorted by growth and inflation versus average, "
            "and each asset's Sharpe ratio is measured inside each regime."))
        y = grid(report, y + 1, [
            ("Two forces, four regimes",
             "Growth and inflation, each high or low, give Goldilocks, overheating, stagflation and recession.",
             "P1"),
            ("Early and late recession differ",
             "Early recession is the worst scenario for risky assets; late recession, once growth turns up, "
             "the best.", "P2, G3"),
            ("Use market data, not fundamentals",
             "Prices lead economic releases: equities turn about two months before the ISM survey. "
             "Measure trend against the 200-day average.", "P4, P5"),
            ("Stress is an extra judgement",
             "The highest one-year z-score of volatility and spreads; above 2, cut risk, whatever the regime.",
             "S1"),
        ])
        fits(y, 1)

        # Page 2: our inputs and the time series ------------------------------------------
        y = section_page(report, header, f"Inspired by {AUTHORS}")
        y = table(report, y, [(25, "Ref", "left", 12), (40, "Input", "left", 68),
                              (130, "Data as of", "right", 0), (160, "Level", "right", 0),
                              (185, "z", "right", 0)], [
            ("G1, E2", "S&P 500 vs 200-day average", seen("g_spx"), pct("g_spx"), f"{z['g_spx']:+.2f}"),
            ("G1, E2", "Nasdaq vs 200-day average", seen("g_ixic"), pct("g_ixic"), f"{z['g_ixic']:+.2f}"),
            ("G10", "Discretionary/staples (XLY/XLP) vs 55-day", seen("g_cycdef"), pct("g_cycdef"),
             f"{z['g_cycdef']:+.2f}"),
            ("G11", "Copper/gold vs 55-day average", seen("g_cugold"), pct("g_cugold"), f"{z['g_cugold']:+.2f}"),
            ("I3", "5-year breakeven vs 200-day average", seen("i_breakeven"), f"{raw['i_breakeven']:+.2f}pp",
             f"{z['i_breakeven']:+.2f}"),
            ("I1", "Brent oil vs 200-day average", seen("i_oil"), pct("i_oil"), f"{z['i_oil']:+.2f}"),
            ("S1", "VIX level", seen("s_vix"), f"{raw['s_vix']:.1f}", f"{z['s_vix']:+.2f}"),
            ("S1", "10-year yield, 21-day volatility", seen("s_rates"), f"{raw['s_rates']:.1f}bp",
             f"{z['s_rates']:+.2f}"),
            ("S1", "Brent, 21-day volatility", seen("s_oil"), f"{100 * raw['s_oil']:.1f}%", f"{z['s_oil']:+.2f}"),
            ("S1", "BAA minus 10-year Treasury spread", seen("s_credit"), f"{raw['s_credit']:.2f}pp",
             f"{z['s_credit']:+.2f}"),
        ], size=8.5, gap=.8)
        y = caption(report, y, (
            f"We rebuild the market measures {AUTHORS} cite to form today's judgement. z = (level − average) ÷ standard deviation, over five years (one for stress), capped at ±4. "
            "G averages equities, XLY/XLP and copper/gold; I averages breakeven and Brent; S is the highest "
            f"stress z. Point-in-time: only data published before the {session} cutoff is used (Brent arrives "
            f"seven days late); a replay reproduces the call exactly; thresholds are {AUTHORS}', not fitted."))
        y = heading(report, y + 1, "Growth",
                    "Growth reads weak: below zero, below its own trend, every input below trend.")
        fig_g = chart_row(
            (recent, [("G", "G", SERIES[0], 1.3), ("G_mean63", "63d avg", SERIES[1], 1.0)],
             "G broke below zero and trend", {"months": 6, "band": .25}),
            (last_year, [("g_spx_clipped", "S&P", SERIES[0], .9), ("g_ixic_clipped", "Nasdaq", SERIES[4], .9),
                         ("g_cycdef_clipped", "XLY/XLP", SERIES[2], .9),
                         ("g_cugold_clipped", "Cu/Au", SERIES[1], .9)],
             "All inputs below trend", {"months": 3}), height=36)
        y = report.chart(y, fig_g, height=36)
        y = heading(report, y + 3, "Inflation and stress",
                    f"Inflation is fading and stress is on: the VIX, not credit, tripped the gauge.")
        fig_i = chart_row(
            (recent, [("I", "I", SERIES[0], 1.3), ("i_breakeven_clipped", "Breakeven", SERIES[2], .9),
                      ("i_oil_clipped", "Brent", SERIES[1], .9)],
             "Inflation pricing rolled over", {"months": 6, "band": .25}),
            (last_year, [("S", "S", SERIES[3], 1.3), ("s_vix", "VIX", SERIES[0], .8),
                         ("s_rates", "10y vol", SERIES[4], .8), ("s_credit", "Credit", SERIES[2], .8)],
             "VIX above 2; credit calm", {"months": 3, "threshold": 2}), height=36)
        y = report.chart(y, fig_i, height=36)
        y = caption(report, y, (
            "Left panels: last 24 months; right panels: last 12 months; z units. Shaded band ±0.25 = no "
            f"change of reading; dashed line = stress threshold 2. Source: {SOURCE_LABEL}, to {session}."))
        fits(y, 2)

        # Page 3: looking back, limits and rule index -------------------------------------
        y = section_page(report, header, "Regime shifts looking back")
        fig_h = history_chart(labels)
        y = report.chart(y, fig_h, height=40)
        y = caption(report, y, (
            f"Confirmed regime, {ddmmyyyy(history.index[0])} to {ddmmyyyy(history.index[-1])}; rose strip = "
            f"stressed. Since then: overheating {share.get('OVERHEATING', 0):.0%} of days, Goldilocks "
            f"{share.get('GOLDILOCKS', 0):.0%}, stagflation {share.get('STAGFLATION', 0):.0%}, early recession "
            f"{share.get('EARLY_RECESSION', 0):.0%}, late recession {share.get('LATE_RECESSION', 0):.0%}; "
            f"stressed {stressed_share:.0%}. {switches} regime changes so far in {day.year}."))
        y = table(report, y + 1, [(25, "Sharpe ratio by regime", "left", 60)] + [
            (x, h, "right", 0) for x, h in ((104, "Goldil."), (125, "Overh."), (145, "Stagf."),
                                            (165, "Early r."), (185, "Late r."))],
            [(name, *(f"{v:+.2f}" for v in values)) for name, values in EMPIRICAL_SHARPE], size=8.5, gap=.8)
        y = caption(report, y, (
            f"Based on {AUTHORS}' empirical analysis, monthly since the early 1970s (about ±0.1). Early/late "
            "split matters: Treasuries lead early, equities and credit late. Under stress, they expect "
            "equities, bonds and credit to fall together."))
        y = heading(report, y + 1, "Model limitations")
        y = report.paragraph(25, y, (
            f"The regime flips often near zero, so a young call carries little weight. Market prices replace "
            f"the survey data {AUTHORS} use; \"recession\" is a market state, not an official one. History "
            f"is rebuilt from stored data, so only the {session} call is strictly point-in-time. Their samples "
            "are small and lean on 2008, 2020 and 2022."), size=9, width=160, leading=1.4) + 4
        half = (len(RULE_INDEX) + 1) // 2
        pairs = [(*RULE_INDEX[i], *(RULE_INDEX[i + half] if i + half < len(RULE_INDEX) else ("", "")))
                 for i in range(half)]
        y = table(report, y, [(25, "Ref", "left", 10), (36, "Rule index", "left", 64),
                              (104, "Ref", "left", 10), (115, "Empirical rule", "left", 70)],
                  pairs, size=8, gap=.6)
        fits(y, 3)
    report.save(output / "regime-brief.pdf")
    for fig in (fig_g, fig_i, fig_h):
        plt.close(fig)

    snapshot = [Path(__file__).resolve(), ROOT / "src/research_reporting/pdf.py",
                ROOT / "src/research_reporting/__init__.py", ROOT / "yao-secret-theme.md"]
    for p in snapshot:
        dest = output / "code_snapshot" / p.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dest)
    (output / "displayed-evidence.json").write_text(json.dumps(ledger, indent=2, default=str) + "\n")
    verify_run(source)
    manifest = {
        "schema_version": 1, "study_id": "market_regime", "report": "regime_brief", "version": output.name,
        "status": "candidate_presentation_not_approved_research", "live_trading_approved": False,
        "generated_at": rendered.isoformat(), "data_as_of": current["as_of_utc"],
        "new_data_collection": False, "methodology_changed": False,
        "source_archive": str(source.relative_to(ROOT)), "source_artifacts": source_hashes,
        "display_conventions": {"dates": "dd/mm/yyyy in text; Mon-YY on chart axes",
                                "header": "author and render date only", "footer": FOOTER},
        "reuse": {"reused": ["yao_a4_report@1.0.0 (optional footer argument added, default unchanged)",
                             "themed_report.timeline", "performance_report.accepted_window", "run.verify_run",
                             "sealed labels/assessment/freshness of the 25/11/2026 archive"],
                  "added": ["research/market_regime/regime_brief.py (narrative, tables, panel charts)"],
                  "rationale": "Existing themed report is pinned to an ETF-focused narrative and footer; the "
                               "brief needs a different story order without touching that release."},
        "reporting": {**identity, "pages": report.pages},
        "code": {"git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                 "dirty_source_snapshot": {str(p.relative_to(ROOT)): sha256(p) for p in snapshot}},
        "dependencies": {n: metadata.version(n) for n in ("matplotlib", "reportlab", "PyMuPDF", "pandas")},
        "reproduction_command": "PYTHONPATH=src:. python -m research.market_regime.regime_brief --out <new dir>",
        "review": {"status": "pending_human_research_review"},
    }
    manifest["artifacts"] = {str(p.relative_to(output)): sha256(p) for p in sorted(output.rglob("*")) if p.is_file()}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps({"pages": generate(args.source, args.out)["reporting"]["pages"]}))
