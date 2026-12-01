"""ETF screening, research foundation section: what we collected and the rules we screen by.

Presentation only. Reads the saved factual table and the draft rule register; collects no data, scores
nothing and changes no rule. Reuses yao_a4_report@1.0.0 and the shared theme.

    PYTHONPATH=src:. .venv-monthly/bin/python -m research.etf_screening.foundation_report
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import pandas as pd
import yaml

from research.etf_screening.common import sha256
from research_reporting import register_fonts, style_identity
from research_reporting.pdf import A4Report

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data/etf_screening/processed"
RULES = ROOT / "config/etf_screening/rule_applicability.yaml"
PROFILE = ROOT / "config/etf_screening/research_universe_v1.yaml"
AUTHOR = "Yao Sun"
# Same wording as the market-regime brief (the theme asks for identical fine print every time).
FOOTER = ("This report is for research purposes only and is not investment advice; "
          "any accompanying video is for entertainment purposes only.")
SOURCE_LABEL = "Issuer files saved 01/12/2026"
BOTTOM = 252
ISSUER_ORDER = ("iShares", "State Street", "Vanguard", "Xtrackers", "Invesco")
MAIN_GAP = {
    "iShares": "Index basis unconfirmed (4)",
    "State Street": "No daily index",
    "Vanguard": "No daily index",
    "Xtrackers": "Index lags NAV by 10 days",
    "Invesco": "No daily NAV or index",
}
CLASS_NAMES = (("equity", "equity"), ("equity_sector", "sector"), ("equity_factor", "factor"),
               ("government_bond", "government bond"), ("inflation_linked", "inflation-linked"),
               ("corporate_credit", "credit"), ("money_market", "money market"))

# The selection process in the order we apply it, each step with its reason.
PROCESS = (
    ("Fit first",
     "Is it the right exposure? A cheap, liquid long-bond fund is no use if it really holds short corporate debt. "
     "We read the index rules and the holdings, because a fund's name is marketing."),
    ("Then efficiency",
     "How faithfully does it deliver that exposure? Tracking difference shows what the fund really costs against its "
     "index, and tracking error shows how steady that is. Fees are already inside the first, so they are never "
     "counted twice."),
    ("Then staying power and build",
     "Will the fund still exist, and how is it built? Small, young funds are the ones that close, and sampling "
     "carries risks that a fund's label hides."),
    ("Then tradability",
     "What does it cost to get in and out? We look at the spread, the price against the value of the holdings, and "
     "order size against daily trading, for the fund and for what it holds."),
    ("Compare like with like",
     "A fund is ranked only against funds with the same exposure. Hedged, factor-tilted, different-duration and "
     "different-credit funds are never mixed. With fewer than 10 comparable funds we use fixed yardsticks, because "
     "ranking three funds is false precision."),
    ("Fail, flag, score",
     "A fund fails if we cannot identify its index, replication or counterparties, if it is leveraged or inverse, "
     "if closure is announced, or if its issuer is unregulated. Risks such as unstable sampling or "
     "small size go to a person. The rest is scored: efficiency 35, tradability 25, structure 20, "
     "issuer 20."),
    ("Keep checking",
     "Tracking is re-run every quarter, and fee changes, new benchmarks or closure notices trigger a review. "
     "Nothing here is a recommendation."),
)

# (screen, what it means and why it matters, how we measure it)
SCREENS = (
    ("Right exposure",
     "The index behind a fund must give the exposure we want. Names are marketing; index rules and holdings are the "
     "investment. Two funds with the same name can hold very different things.",
     "Read the index universe, weighting and caps. Bonds: compare duration and credit. Equity: country, sector, size."),
    ("Concentration",
     "A fund of 500 shares can still rest on ten of them. We check whether a few holdings dominate.",
     "Top-10 weight, and effective holdings: 1 divided by the sum of squared weights."),
    ("Cost of ownership",
     "What the fund really takes from you each year. Fees are only part: trading costs, taxes and sampling add to "
     "it, and lending income reduces it.",
     "Annualised fund return minus annualised index return, as total returns, over 1, 3 and 5 years. The fee is "
     "shown beside it, never added again."),
    ("Steadiness",
     "Two funds can lag their index by the same amount, one steadily and one erratically. We want a fund that "
     "follows predictably.",
     "Standard deviation of monthly return gaps to the index, annualised, over 3 and 5 years. Daily is a check."),
    ("Build",
     "How the fund gets the index return: owning all the securities or holding a sample. Each carries different "
     "risks, so we judge the controls, not the label. Swap-based funds are out of scope for now.",
     "Record the method. Unstable sampling goes to a person. Review securities-lending counterparties and collateral."),
    ("Staying power and issuer",
     "Small, young funds are the ones that close, forcing a sale and a reinvestment. The issuer's regulation, "
     "experience and lending policy matter too.",
     "Fund assets (under £100m escalates; £100m to £500m gets a closure review) and age (under 3 years "
     "escalates). Issuer judged against written criteria."),
    ("Trading cost",
     "The gap between the buy and sell price is paid on every trade, and it widens in stress.",
     "Bid-ask gap divided by the mid-price: median over 30 and 90 days, and in stress periods."),
    ("Price against value",
     "An ETF can trade above or below the value of what it holds. Paying a premium is a loss.",
     "(Price minus NAV) divided by NAV: typical size and worst days, allowing for stale bond valuations."),
    ("Capacity",
     "A fund is only liquid for you if your order is small against its daily trading and its underlying holdings.",
     "Order value divided by average daily traded value, plus the liquidity of the holdings."),
    ("Data we can trust",
     "A missing or doubtful figure is shown as a gap, never guessed. A day when fund and index differ wildly is "
     "treated as an error.",
     "Unknown evidence widens the score range, and critical gaps block selection. A fund-index gap over 5% in a "
     "day is left out."),
)


def latest(pattern):
    runs = sorted(PROCESSED.glob(pattern))
    if not runs:
        raise FileNotFoundError(f"no {pattern} in {PROCESSED}")
    return runs[-1]


def load():
    folder = latest("factual_table_*")
    return folder, pd.read_csv(folder / "factual_table.csv")


def coverage(table):
    """Counts shown in the data table; every figure comes from the saved factual table."""
    rows = []
    for issuer in ISSUER_ORDER:
        part = table[table["issuer"] == issuer]
        rows.append({"issuer": issuer, "funds": len(part), "nav": int(part["nav_start"].notna().sum()),
                     "index": int((part["td_basis"] == "calculated").sum()),
                     "holdings": int((part["holding_lines"].fillna(0) > 0).sum()), "gap": MAIN_GAP[issuer]})
    if sum(row["funds"] for row in rows) != len(table):
        raise ValueError("Issuer rows do not cover every fund in the table")
    return rows


def table_block(report, y, columns, rows, *, size=9, gap=2):
    """Borderless table: Antic header, Ink rule under it, Linen hairlines between rows."""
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
            lines = report.wrap(cell, width, size=size)
            for i, line in enumerate(lines):
                report.text(x, y + i * step, line, size=size)
            height = max(height, len(lines))
        y += height * step + gap
        report.line(y - 1.3)
        y += 1.3
    return y + 1.5


def generate(output):
    folder, table = load()
    rows = coverage(table)
    fonts = ROOT / "assets/fonts"
    register_fonts(fonts)
    identity = style_identity(ROOT / "yao-secret-theme.md")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    rendered = datetime.now(timezone.utc)
    header = f"{AUTHOR}  |  {rendered.strftime('%d/%m/%Y')}"
    classes = table["asset_class"].value_counts()
    mix = ", ".join(f"{classes.get(key, 0)} {label}" for key, label in CLASS_NAMES)
    calculated = int((table["td_basis"] == "calculated").sum())

    report = A4Report(fonts, source=SOURCE_LABEL, as_of="30/11/2026", footer=FOOTER,
                      title="ETF screening: research foundation | Yao's Secret")
    report.canvas.setAuthor(AUTHOR)

    # Page 1: what we collected -------------------------------------------------------------
    y = report.page(header, "Research foundation",
                    "ETF vehicle screen: what we collected and the rules we screen by")
    y = report.brief(y, (
        "We screen ETFs on three dimensions: efficiency, tradability and fit. Performance only matters once an ETF "
        "delivers the exact exposure we intend, at a low cost and with strong liquidity. Manager skill, the market "
        "cycle and the way a fund replicates or samples its index all shape performance, so we treat it as a "
        "secondary consideration when screening and when defining the scope of investable ETFs."))
    y = report.heading(y, "What we collected")
    y = report.paragraph(25, y, (
        f"So far we have pulled {len(table)} ETFs from {len(rows)} issuers: {mix}."),
        size=9.5, role="strong", width=160, leading=1.4) + 1
    y = table_block(report, y, [(25, "Issuer", "left", 30), (60, "Funds", "right", 0), (82, "Daily NAV", "right", 0),
                                (106, "Daily index", "right", 0), (128, "Holdings", "right", 0),
                                (134, "Main gap", "left", 51)],
                    [(r["issuer"], r["funds"], r["nav"], r["index"], r["holdings"], r["gap"]) for r in rows]
                    + [("Total", len(table), sum(r["nav"] for r in rows), sum(r["index"] for r in rows),
                        sum(r["holdings"] for r in rows), "")])
    y = report.paragraph(25, y + 1, (
        "We are building a scorecard that shows how strong each ETF is as a favourable investment selection. At this "
        "stage we deliberately leave out ETNs, leveraged ETFs and synthetic ETFs to keep the research simple; they "
        "will be added later with further investment requirements. The three synthetic funds already collected "
        "are held aside and not scored."), size=9, width=160, leading=1.4) + 3
    y = report.paragraph(25, y, (
        "For each fund we saved the issuer's own files: daily NAV and index history where offered, holdings, fees, "
        "replication, benchmark, size and published returns. Where a daily index exists "
        f"({calculated} funds) we calculate tracking difference and tracking error and check them against "
        f"published returns. For the other {len(table) - calculated} funds we use reported figures, labelled lower "
        "confidence, with tracking error left blank."), size=9, width=160, leading=1.4) + 3
    y = report.paragraph(25, y, (
        "Data runs to 30/11/2026; returns end between 31/10/2026 and 26/11/2026. Securities lending, spreads and "
        "liquidity are not yet in."), size=8, color="slate", width=160, leading=1.3)
    if y > BOTTOM:
        raise ValueError(f"Page 1 overflows ({y:.1f} mm)")

    # Page 2: how we screen -----------------------------------------------------------------
    report.page(header, "")
    y = report.heading(32, "How we screen an ETF")
    y = report.paragraph(25, y, (
        "Our macro work decides which economic risk to own. The ETF screen only decides which fund holds that risk "
        "best, so past returns never enter it."), size=9.5, role="strong", width=160, leading=1.4) + 3
    for number, (title, body) in enumerate(PROCESS, 1):
        report.text(25, y - .4, str(number), size=17, role="heading", color="sand")
        report.text(33, y, title, size=9.5, role="strong")
        y = report.paragraph(33, y + 5, body, size=8.5, width=152, leading=1.4) + 2.4
    if y > BOTTOM:
        raise ValueError(f"Page 2 overflows ({y:.1f} mm)")

    # Page 3: what each screen means and how it is measured ------------------------------------
    report.page(header, "")
    y = report.heading(32, "What each screen means")
    y = table_block(report, y + 1, [(25, "Screen", "left", 28), (55, "What it means and why", "left", 78),
                                    (137, "How we measure it", "left", 48)], SCREENS, size=8, gap=1.2)
    if y > BOTTOM:
        raise ValueError(f"Page 3 overflows ({y:.1f} mm)")
    report.save(output / "research-foundation.pdf")

    snapshot = [Path(__file__).resolve(), ROOT / "src/research_reporting/pdf.py",
                ROOT / "src/research_reporting/__init__.py", ROOT / "yao-secret-theme.md", RULES, PROFILE]
    shown = {"coverage": rows, "asset_class_mix": {k: int(v) for k, v in classes.items()}, "funds": len(table),
             "calculated_tracking": calculated, "screens": [name for name, _, _ in SCREENS]}
    (output / "displayed-evidence.json").write_text(json.dumps(shown, indent=2) + "\n")
    manifest = {
        "schema_version": 1, "study_id": "etf_screening", "report": "research_foundation",
        "version": output.name, "status": "candidate_presentation_not_approved_research",
        "live_trading_approved": False, "generated_at": rendered.isoformat(), "data_as_of": "2026-11-30",
        "new_data_collection": False, "methodology_changed": False,
        "source": {"factual_table": str(folder.relative_to(ROOT)),
                   "factual_table_sha256": sha256(folder / "factual_table.csv")},
        "display_conventions": {"dates": "dd/mm/yyyy", "header": "author and render date only", "footer": FOOTER},
        "reuse": {"reused": ["yao_a4_report@1.0.0", "research_reporting.register_fonts and style_identity",
                             "saved factual table", "draft rule register"],
                  "added": ["research/etf_screening/foundation_report.py (narrative and tables)"]},
        "reporting": {**identity, "pages": report.pages},
        "code": {"git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                 "snapshot_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in snapshot}},
        "dependencies": {n: metadata.version(n) for n in ("reportlab", "PyMuPDF", "pandas")},
        "reproduction_command": "PYTHONPATH=src:. .venv-monthly/bin/python -m research.etf_screening.foundation_report",
        "review": {"status": "pending_human_research_review"},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    parser.add_argument("--out", type=Path, default=ROOT / "research/etf_screening/reports" / f"foundation-{stamp}-v1")
    args = parser.parse_args()
    manifest = generate(args.out)
    print(f"{manifest['reporting']['pages']} pages -> {args.out}")


if __name__ == "__main__":
    main()
