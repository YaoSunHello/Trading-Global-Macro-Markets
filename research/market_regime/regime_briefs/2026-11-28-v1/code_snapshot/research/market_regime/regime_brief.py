"""Strategist-style regime brief: the book's conclusions, our point-in-time test, today's call.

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
FOOTER = ("This report is for research purposes only and is not investment advice; "
          "any accompanying video is for entertainment purposes only.")
SOURCE_LABEL = "MacroDB (Yahoo, FRED) point-in-time inputs, sealed archive"
# The authored narrative was reviewed against this exact sealed evidence.
SOURCE_MANIFEST = "0770a792b44ef146772c5ef3228e4ef0fddb87c568015a5177aeb8028006180d"
SEMIBOLD = ROOT / "assets/fonts/inter/Inter-SemiBold.ttf"
REGIME_NAMES = {"GOLDILOCKS": "Goldilocks", "OVERHEATING": "Overheating", "STAGFLATION": "Stagflation",
                "EARLY_RECESSION": "Early recession", "LATE_RECESSION": "Late recession",
                "UNDEFINED": "Undefined"}

# Book Fig 3.1 / 15.2, monthly since the early 1970s, read off the chart (about +/-0.1).
# Source: docs/WILLER_RULE_CATALOG.md section D2. Columns: G, O, S, ER, LR.
BOOK_SHARPE = (
    ("US equities (SPX)", (1.0, .3, -.1, 0., 1.45)),
    ("US Treasuries", (.33, -.1, .23, 1.9, .32)),
    ("Credit (excess)", (.7, -.05, -.18, -.5, 1.7)),
    ("Commodities", (.37, .9, -.2, -.9, .87)),
    ("US dollar (DXY)", (-.28, .22, .33, -.28, -.15)),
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


def _title(axis, text):
    from matplotlib.font_manager import FontProperties
    axis.set_title(text, loc="left", pad=8)
    axis.title.set_fontproperties(FontProperties(fname=SEMIBOLD, size=10.5))


def _spread(values, gap):
    """Nudge direct end labels apart so they never overlap."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    placed = list(values)
    for a, b in zip(order, order[1:]):
        if placed[b] - placed[a] < gap:
            placed[b] = placed[a] + gap
    return placed


def line_chart(frame, series, title, *, height, months, threshold=None, band=None):
    """Theme chart: white panel, Linen y-grid only, 2 px lines, direct labels, no legend."""
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    fig, axis = plt.subplots(figsize=(160 / 25.4, height / 25.4))
    if band:
        axis.axhspan(-band, band, color=COLORS["linen"], alpha=.6, lw=0, zorder=0)
    if threshold is not None:
        axis.axhline(threshold, color=COLORS["slate"], lw=.8, ls=(0, (3, 2)), zorder=1)
    axis.axhline(0, color=COLORS["slate"], lw=.5, zorder=1)
    ends = []
    for column, label, color, width in series:
        data = frame[column].dropna()
        axis.plot(data.index, data.values, color=color, lw=width, zorder=3)
        ends.append((float(data.iloc[-1]), label, color))
    low, high = axis.get_ylim()
    spots = _spread([v for v, _, _ in ends], (high - low) * .075)
    for (value, label, color), y in zip(ends, spots):
        axis.annotate(f"{label} {value:+.2f}", (frame.index[-1], y), xytext=(6, 0),
                      textcoords="offset points", va="center", fontsize=8, color=color
                      if color not in (SERIES[1], SERIES[3], SERIES[5]) else COLORS["ink"])
    axis.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=1, interval=months))
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m/%Y"))
    axis.tick_params(axis="x", labelsize=8, length=0)
    axis.tick_params(axis="y", labelsize=8, length=0)
    axis.set_xlim(frame.index[0], frame.index[-1])
    _title(axis, title)
    fig.subplots_adjust(left=.07, right=.76, top=.86, bottom=.14)
    return fig


def history_chart(labels):
    """Reuse the reviewed timeline; only the date axis is re-labelled dd/mm/yyyy."""
    import matplotlib.dates as mdates
    figure = timeline(labels)
    axis = figure.axes[-1]
    axis.xaxis.set_major_locator(mdates.YearLocator(2, month=1, day=1))
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m/%Y"))
    from matplotlib.font_manager import FontProperties
    for loc in ("left", "center", "right"):
        figure.axes[0].set_title("", loc=loc)
    figure.text(.02, .95, "Fifteen years of persisted states: regimes rotate, often quickly", va="top",
                fontproperties=FontProperties(fname=SEMIBOLD, size=10.5), color=COLORS["ink"])
    return figure


def table(report, y, columns, rows, *, size=9.5, gap=2.5):
    """Borderless table: Antic header, Ink rule under it, Linen hairlines between rows."""
    for x, label, align, _ in columns:
        report.text(x, y, label.upper(), role="label", size=9, tracking=.7, align=align)
    report.line(y + 5, color="ink")
    y += 8
    for row in rows:
        height = 1
        for (x, _, align, width), cell in zip(columns, row):
            if align == "right":
                report.number(x, y, cell, size=size)
            else:
                lines = report.wrap(cell, width, size=size)
                for i, line in enumerate(lines):
                    report.text(x, y + i * 4.1, line, size=size)
                height = max(height, len(lines))
        y += height * 4.1 + gap
        report.line(y - 1.5)
        y += 1.5
    return y + 2


def side(report, y, text):
    report.paragraph(151, y, text, width=34, size=8.5, color="slate", leading=1.4)


def caption(report, y, text):
    return report.paragraph(25, y + 1.5, text, size=8.5, color="slate", leading=1.3) + 6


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

    asof = pd.Timestamp(current["as_of_utc"])
    day = pd.Timestamp(current["assessment_session"])
    session = ddmmyyyy(current["assessment_session"])
    started = ddmmyyyy(current["persisted_state_start"])
    rendered = datetime.now(timezone.utc)
    header = f"{AUTHOR}  |  {rendered.strftime('%d/%m/%Y')}"
    regime = REGIME_NAMES[current["regime"]]
    G, Gm, I, S = (current[k] for k in ("G", "G_mean63", "I", "S"))
    z = live["value"]
    raw = live["raw"]
    pct = lambda name: f"{100 * (math.exp(raw[name]) - 1):+.1f}%"  # noqa: E731
    stress_members = {"s_vix": "VIX", "s_rates": "10-year yield volatility",
                      "s_oil": "Brent volatility", "s_credit": "BAA credit spread"}
    driver = max(stress_members, key=lambda k: z[k])
    oil_date = ddmmyyyy(live.loc["i_oil", "observation_date"])
    obs_last = ddmmyyyy(live.loc["g_spx", "observation_date"])

    history = accepted_window(labels)
    changes = history.regime.ne(history.regime.shift())
    year = history.loc[f"{asof.year}-01-01":]
    switches = int(year.regime.ne(year.regime.shift()).iloc[1:].sum())
    episodes = history.regime[changes].tail(4)
    path = " → ".join(f"{REGIME_NAMES[r]} ({ddmmyyyy(d)})" for d, r in episodes.items())
    share = history.regime.value_counts(normalize=True)
    stressed_share = float(history.stressed.astype(float).mean())

    ledger = {"assessment_session": session, "G": G, "G_mean63": Gm, "I": I, "S": S,
              "regime": current["regime"], "stressed": current["stressed"],
              "features": {k: {"z": float(z[k]), "raw": float(raw[k]),
                               "observation_date": live.loc[k, "observation_date"]} for k in live.index}}
    report = A4Report(fonts, source=SOURCE_LABEL, as_of=session, footer=FOOTER,
                      title="Market regime brief | Yao's Secret")
    report.canvas.setAuthor(AUTHOR)

    with chart_style(require_fonts=True):
        # 1. The call ------------------------------------------------------------------
        y = report.page(header, f"{regime},\nunder stress", cover=True)
        y = report.brief(y, (
            f"Our rule-based reading of US markets on {session} is {regime.lower()} with stress on. "
            f"Growth signals sit below zero and below their own three-month average, market-implied "
            f"inflation is falling, and volatility is high enough to trip the book's stress gauge. "
            f"The call is only {current['state_age_sessions']} sessions old, so it is a fragile "
            f"reading, not a settled cycle phase."))
        y = report.heading(y, "The judgement in numbers")
        y = table(report, y, [(25, "Axis", "left", 40), (66, "Rule (from the book)", "left", 80),
                              (185, "Today", "right", 0)], [
            ("Growth G", "Weak when G < −0.25 (strong > +0.25)", f"{G:+.2f}"),
            ("Growth trend", "Early if G is below its 63-day mean, late if above", f"{Gm:+.2f}"),
            ("Inflation I", "Low when I < −0.25 (high > +0.25)", f"{I:+.2f}"),
            ("Stress S", "On above 2; off after 5 days back below 2", f"{S:+.2f}"),
        ])
        y += 4
        y = report.heading(y, "Thesis, test and horizon")
        side(report, y, f"Data to {obs_last}\nAssessed {session}\nState since {started}")
        report.paragraph(25, y, (
            f"Thesis: the market is pricing the early phase of a growth scare, the phase the book finds "
            f"worst for equities and credit and best for Treasuries. It would be proved wrong if growth "
            f"climbs back above +0.25 or above its own average (late recession), or if stress falls "
            f"back below 2 for five days. Horizon: a description of {session}, revisited monthly; "
            f"it is not a return forecast."))

        # 2. The book ------------------------------------------------------------------
        y = report.page(header, "What the book concludes")
        y = report.paragraph(25, y, (
            "Willer and Saunders (Trading Global Macro Markets, 2026) start from one idea: the two "
            "things that move policymakers and markets are growth and inflation. Sorting every month "
            "since the early 1970s by whether growth and inflation were above or below their average "
            "gives four regimes, and each asset's Sharpe ratio (return over cash, no costs) can then "
            "be measured inside each regime. Trading rules are tested the same way, on daily data "
            "lagged by a day or two so they could actually have been traded.")) + 6
        for title, body, note in (
            ("Growth and inflation are the two axes",
             "Goldilocks, overheating, stagflation and recession. Each regime has its own winners; "
             "stagflation is the blind spot of a 60/40 portfolio.", "Rule P1"),
            ("Recession has two halves",
             "Early recession (growth weak and still falling below its three-month average) is the "
             "worst time for risky assets; late recession, once growth turns up, is the best.",
             "Rules P2, G3"),
            ("Markets lead the data",
             "Equities lead the ISM survey by about two months, bonds and credit earlier still; "
             "job data lag. Regimes should be read from prices, measured against the 200-day average.",
             "Rules P4, P5"),
            ("Stress is a separate switch",
             "Take the highest one-year z-score of volatility and credit spreads. Above 2, cut risk; "
             "this alone roughly doubles risk-adjusted returns on credit and FX carry.", "Rule S1"),
        ):
            report.text(25, y, title, size=10.5, role="strong")
            side(report, y, note)
            y = report.paragraph(25, y + 5.5, body) + 4
        y = report.page(header, "What each regime\nhas meant for assets")
        y = table(report, y, [(25, "Sharpe ratio", "left", 50)] + [
            (x, h, "right", 0) for x, h in ((104, "G"), (124, "O"), (144, "S"), (164, "ER"), (185, "LR"))],
            [(name, *(f"{v:+.2f}" for v in values)) for name, values in BOOK_SHARPE], gap=1.5)
        y = caption(report, y, "G Goldilocks, O overheating, S stagflation, ER early recession, LR late recession. "
                    "Book Fig. 3.1/15.2, monthly since the early 1970s, read off the chart (about ±0.1).") + 4
        y = report.heading(y, "Why the early/late split matters")
        side(report, y, "Book: early about\nzero for risk assets,\nlate the best")
        y = report.paragraph(25, y, (
            "Taken together, recession looks good for equities. Split in two, it is two opposite trades. "
            "In early recession Treasuries lead (Sharpe +1.90) while equities go nowhere and credit and "
            "commodities lose. Once growth turns up, late recession is the best regime for equities and "
            "credit. Telling the two apart is the most valuable thing the detector does.")) + 6
        y = report.heading(y, "What the book expects under stress")
        report.paragraph(25, y, (
            "The worst of the book's clusters is \"tightening financial conditions\": equities, bonds and "
            "credit all sell off together. Stress on top of early recession is therefore a reason for "
            "caution even in assets the regime normally favours."))

        # 3. Our test --------------------------------------------------------------------
        y = report.page(header, "How we put the book to work")
        y = report.paragraph(25, y, (
            "The book's ISM and Citi indices are not available to us, so each axis is rebuilt from "
            "market prices the book itself names. Every input is turned into a five-year z-score of its "
            "distance from trend (one-year for stress), clipped at ±4, and averaged within its axis.")) + 5
        y = table(report, y, [(25, "Book rule", "left", 30), (58, "Our input", "left", 66),
                              (160, "Today", "right", 0), (185, "z", "right", 0)], [
            ("G1, E2", "S&P 500 vs its 200-day average", pct("g_spx"), f"{z['g_spx']:+.2f}"),
            ("G1, E2", "Nasdaq vs its 200-day average", pct("g_ixic"), f"{z['g_ixic']:+.2f}"),
            ("G10", "Discretionary / staples (XLY/XLP) vs 55-day", pct("g_cycdef"), f"{z['g_cycdef']:+.2f}"),
            ("G11", "Copper / gold vs 55-day average", pct("g_cugold"), f"{z['g_cugold']:+.2f}"),
            ("I3", "5-year breakeven vs 200-day average", f"{raw['i_breakeven']:+.2f}pp",
             f"{z['i_breakeven']:+.2f}"),
            ("I1", f"Brent oil vs 200-day average (to {oil_date})", pct("i_oil"), f"{z['i_oil']:+.2f}"),
            ("S1", "VIX level", f"{raw['s_vix']:.1f}", f"{z['s_vix']:+.2f}"),
            ("S1", "10-year yield, 21-day volatility", f"{raw['s_rates']:.1f}bp", f"{z['s_rates']:+.2f}"),
            ("S1", "Brent, 21-day volatility", f"{100 * raw['s_oil']:.1f}%", f"{z['s_oil']:+.2f}"),
            ("S1", "BAA minus 10-year Treasury spread", f"{raw['s_credit']:.2f}pp", f"{z['s_credit']:+.2f}"),
        ], gap=1.2)
        y = caption(report, y, "Growth G = mean of equities (S&P/Nasdaq averaged), XLY/XLP and copper/gold. "
                "Inflation I = mean of breakeven and Brent. Stress S = the highest stress z-score, unclipped.")
        y = report.heading(y + 2, "Point-in-time, so no hindsight")
        side(report, y, "Replay: identical\n135 tests passed\nNo threshold tuned")
        report.paragraph(25, y, (
            "Each stored observation carries the time it could first have been known: Yahoo closes from "
            "the following midnight, FRED series from 18:00 on the next session, Brent seven days late. "
            f"The call uses only rows available before the {session} cutoff, and "
            "rolling windows count real observations, never filled-in days. Replaying the saved inputs "
            "reproduces the call exactly. Thresholds are the book's own and were never fitted to returns."))

        # 4. Growth -----------------------------------------------------------------------
        y = report.page(header, "Why growth reads weak")
        recent = scores.loc[day - pd.DateOffset(years=2):]
        fig_g = line_chart(recent, [("G", "G", SERIES[0], 1.6), ("G_mean63", "63-day mean", SERIES[1], 1.2)],
                           "Growth dropped through the dead-band and below its own trend", height=64, months=4,
                           band=.25)
        y = report.chart(y, fig_g, height=64)
        y = caption(report, y, f"Growth score G and its 63-day mean, z units; shaded band ±0.25 = no change of "
                    f"state. Source: {SOURCE_LABEL}, to {session}.")
        last_year = scores.loc[day - pd.DateOffset(years=1):]
        fig_c = line_chart(last_year, [
            ("g_spx_clipped", "S&P 500", SERIES[0], 1.2), ("g_ixic_clipped", "Nasdaq", SERIES[4], 1.2),
            ("g_cycdef_clipped", "XLY/XLP", SERIES[2], 1.2), ("g_cugold_clipped", "Copper/gold", SERIES[1], 1.2)],
            "Every growth input is now below trend, led by equities", height=64, months=2)
        y = report.chart(y, fig_c, height=64)
        y = caption(report, y, f"Growth inputs, five-year z-scores of distance from trend, last 12 months. "
                    f"Source: {SOURCE_LABEL}, to {session}.")
        report.paragraph(25, y, (
            f"All four growth signals agree. G of {G:+.2f} is well below the −0.25 line, and below its "
            f"63-day mean of {Gm:+.2f}, which is what makes this early rather than late recession in the "
            "book's terms."))

        # 5. Inflation and stress ---------------------------------------------------------
        y = report.page(header, "Inflation fading, stress on")
        fig_i = line_chart(recent, [("I", "I", SERIES[0], 1.6), ("i_breakeven_clipped", "Breakeven", SERIES[2], 1.1),
                                    ("i_oil_clipped", "Brent", SERIES[1], 1.1)],
                           "Market-implied inflation has rolled over", height=62, months=4, band=.25)
        y = report.chart(y, fig_i, height=62)
        y = caption(report, y, f"Inflation score I and its two inputs, z units; band ±0.25. Brent enters with a "
                    f"seven-day publication lag (latest {oil_date}). Source: {SOURCE_LABEL}, to {session}.")
        fig_s = line_chart(last_year, [("S", "S (max)", SERIES[3], 1.6), ("s_vix", "VIX", SERIES[0], 1.0),
                                       ("s_rates", "10y vol", SERIES[4], 1.0), ("s_credit", "Credit", SERIES[2], 1.0)],
                           "Volatility, not credit, switched the stress gauge on", height=62, months=2, threshold=2)
        y = report.chart(y, fig_s, height=62)
        y = caption(report, y, f"Stress z-scores (one-year), last 12 months; dashed line = threshold 2. Brent "
                    f"volatility is part of S but omitted here for legibility. Source: {SOURCE_LABEL}, to {session}.")
        report.paragraph(25, y, (
            f"Inflation of {I:+.2f} rules out stagflation. Stress of {S:+.2f} comes from the "
            f"{stress_members[driver]} (z {z[driver]:+.2f}), while the credit spread is calm (z "
            f"{z['s_credit']:+.2f}). Equity fear without credit strain is the softer kind of stress."))

        # 6. History and limits -----------------------------------------------------------
        y = report.page(header, "How the call has moved")
        fig_h = history_chart(labels)
        y = report.chart(y, fig_h, height=66)
        y = caption(report, y, f"Persisted regime from {ddmmyyyy(history.index[0])} to "
                    f"{ddmmyyyy(history.index[-1])}; rose strip = stressed. History before live monitoring "
                    f"is rebuilt from stored data. Source: {SOURCE_LABEL}.")
        y = report.paragraph(25, y, (
            f"Since {ddmmyyyy(history.index[0])} the detector spent {share.get('OVERHEATING', 0):.0%} of days in "
            f"overheating, {share.get('GOLDILOCKS', 0):.0%} in Goldilocks, {share.get('STAGFLATION', 0):.0%} in "
            f"stagflation, {share.get('EARLY_RECESSION', 0):.0%} in early and "
            f"{share.get('LATE_RECESSION', 0):.0%} in late recession, and was stressed on "
            f"{stressed_share:.0%} of days. It has switched {switches} times in {asof.year}; the latest moves: {path}."))
        y = report.heading(y + 6, "Where this judgement is weak")
        y = report.paragraph(25, y, (
            "The regime flips often near zero, so a five-day-old call carries little weight on its own. "
            "Market proxies stand in for the book's ISM and Citi data, and \"recession\" here is a market "
            "state, not an official recession. Most history was rebuilt after the fact, so only the "
            "current call is strictly point-in-time. The book's own samples are small and lean on "
            "2008, 2020 and 2022.")) + 6
        y = report.heading(y, "Next: asset classes")
        report.paragraph(25, y, "The next section will define the asset classes and test how each has "
                         "behaved in these regimes. It is left for a later edition.", color="slate")
    report.save(output / "regime-brief.pdf")
    for fig in (fig_g, fig_c, fig_i, fig_s, fig_h):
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
        "display_conventions": {"dates": "dd/mm/yyyy", "header": "author and render date only", "footer": FOOTER},
        "reuse": {"reused": ["yao_a4_report@1.0.0 (optional footer argument added, default unchanged)",
                             "themed_report.timeline", "performance_report.accepted_window", "run.verify_run",
                             "sealed labels/assessment/freshness of the 25/11/2026 archive"],
                  "added": ["research/market_regime/regime_brief.py (narrative + four theme line charts)"],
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
