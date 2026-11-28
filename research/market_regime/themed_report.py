"""Offline presentation revision of sealed market-regime and ETF evidence."""
import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
import math
from pathlib import Path
import shutil
import subprocess

import numpy as np
import pandas as pd

from research_reporting import (
    COLORS, SERIES, benchmark_cmap, chart_style, export_chart, register_fonts, style_identity,
)
from research_reporting.pdf import A4Report
from .performance_report import accepted_window, regime_episodes
from .run import ROOT, sha256, verify_run
from .spec import REGIMES

DEFAULT_SOURCE = ROOT / "research/market_regime/actual_runs/20261125T231059Z-6fbd7372"
SOURCE_FILES = (
    "metrics.csv", "metrics_lag1.csv", "identities.csv", "price_metrics.csv", "price_identities.csv",
    "top_candidates.csv", "bottom_candidates.csv", "coverage.csv", "ranking_own_life_stressed.csv",
    "ranking_config.json", "methodology.json", "performance_spec.json",
    "live_snapshot/summary.json", "inputs/historical_labels.parquet",
)
ADJUSTMENT_LIMITS = {"IHYU.L", "IEMB.L", "LQDE.L", "IGLO.L", "IDTL.L", "SDIG.L"}
NAMES = ["Goldilocks", "Overheating", "Stagflation", "Early recession", "Late recession"]


def load_evidence(source):
    verify_run(source)
    tables = {
        name.removesuffix(".csv"): pd.read_csv(source / name, float_precision="round_trip")
        for name in SOURCE_FILES if name.endswith(".csv")
    }
    tables["current"] = json.loads((source / "live_snapshot/summary.json").read_text())
    tables["labels"] = pd.read_parquet(source / "inputs/historical_labels.parquet")
    return tables


def timeline(labels):
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties

    history = accepted_window(labels)
    fig, (axis, stress) = plt.subplots(
        2, 1, figsize=(160 / 25.4, 66 / 25.4), sharex=True,
        gridspec_kw={"height_ratios": [5, 1]},
    )
    for row in regime_episodes(history).itertuples():
        start = mdates.date2num(row.start)
        end = mdates.date2num(row.end + pd.Timedelta(days=1))
        index = list(REGIMES[1:]).index(row.regime)
        axis.broken_barh([(start, end - start)], (index - .3, .6),
                        facecolors=SERIES[index], edgecolors="none")
    states = history.stressed.astype("boolean").where(history.valid.eq(True))
    change = states.ne(states.shift()).fillna(True) | states.isna() | states.shift().isna()
    for _, group in history.assign(_stress=states).groupby(change.cumsum(), sort=False):
        if group._stress.notna().all():
            start = mdates.date2num(group.index[0])
            end = mdates.date2num(group.index[-1] + pd.Timedelta(days=1))
            stress.broken_barh([(start, end - start)], (0, 1),
                              facecolors=SERIES[3] if bool(group._stress.iloc[0]) else COLORS["linen"])
    axis.set_yticks(range(5), NAMES, fontsize=8.5)
    axis.set_ylim(4.6, -.6)
    axis.tick_params(axis="x", bottom=False, labelbottom=False)
    stress.set_yticks([.5], ["Stress"], fontsize=8.5)
    stress.set_ylim(0, 1)
    stress.xaxis.set_major_locator(mdates.YearLocator())
    stress.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    stress.tick_params(axis="x", labelsize=8.5, rotation=45)
    stress.set_xlim(history.index[0], history.index[-1] + pd.Timedelta(days=1))
    axis.set_title("Five rule-based states; stress is a separate overlay", fontsize=10.5, pad=8)
    axis.title.set_fontproperties(FontProperties(
        fname=ROOT / "assets/fonts/inter/Inter-SemiBold.ttf", size=10.5,
    ))
    for ax in (axis, stress):
        ax.tick_params(length=0)
        ax.grid(False)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.subplots_adjust(left=.24, right=.99, top=.85, bottom=.22, hspace=.18)
    return fig


def rank_table(report, y, table, title, ledger):
    y = report.heading(y, title)
    for x, label in ((25, "Exposure"), (91, "Ticker"), (129, "Sharpe"), (159, "90% CI"), (185, "n / ep")):
        report.text(x, y, label.upper(), role="label", size=11, tracking=.88,
                    align="right" if x > 120 else "left")
    report.line(y + 5, color="ink")
    y += 8
    for row in table.itertuples():
        mark = " [D]" if row.circularity in {"direct", "proxy_direct"} else ""
        name = report.wrap(row.display_label + mark, 62, size=9.5)
        for i, line in enumerate(name):
            report.text(25, y + i * 4, line, size=9.5)
        report.text(91, y, row.ticker, size=9.5)
        report.text(91, y + 4, row.currency, size=8.5, color="slate")
        report.number(129, y, f"{row.sharpe:+.2f}")
        report.number(159, y, f"{row.sharpe_ci_low:+.2f}")
        report.number(159, y + 4, f"{row.sharpe_ci_high:+.2f}")
        report.number(185, y, f"{row.n_unique_label_sessions}")
        report.number(185, y + 4, f"{row.n_episodes}")
        report.line(y + 9)
        ledger.append({"panel": title, "instrument_id": row.instrument_id, "sharpe": row.sharpe,
                       "sharpe_ci_low": row.sharpe_ci_low, "sharpe_ci_high": row.sharpe_ci_high,
                       "n_unique_label_sessions": row.n_unique_label_sessions, "n_episodes": row.n_episodes})
        y += 12
    return y + 4


def matrix_pages(report, identities, metrics, *, price=False, ledger):
    from matplotlib.colors import Normalize, to_hex

    cmap = benchmark_cmap()
    norm = Normalize(-.3, .3) if price else Normalize(-2, 2)
    if not price:
        metrics = metrics.query("sample == 'own_life' and overlay == 'all' and variant == 'base'")
    for offset in range(0, len(identities), 10):
        chunk = identities.iloc[offset:offset + 10]
        y = report.page(
            "Price-series appendix" if price else "ETF comparison",
            "Price changes, not funded returns" if price else "Own-life ETF conditional Sharpe",
            (f"Rows {offset + 1}-{offset + len(chunk)} of {len(identities)}. "
             "Top number: annual mean price change (%)" if price else
             f"Rows {offset + 1}-{offset + len(chunk)} of {len(identities)}. Top number: Sharpe")
            + "; bottom number: unique governing label sessions.",
        )
        y = report.paragraph(
            25, y, "G = Goldilocks; O = Overheating; S = Stagflation; "
            "ER = Early recession; LR = Late recession.",
            size=8.5, color="slate", leading=1.25,
        ) + 3
        centers = [80 + 21 * (i + .5) for i in range(5)]
        for center, name in zip(centers, ("G", "O", "S", "ER", "LR")):
            report.text(center, y, name, size=11, role="label", align="center", tracking=.88)
        report.line(y + 5, color="ink")
        y += 8
        for identity in chunk.itertuples():
            mark = ""
            if not price:
                if identity.circularity in {"direct", "proxy_direct"}:
                    mark += " [D]"
                if identity.ticker in ADJUSTMENT_LIMITS:
                    mark += " [A]"
            name = report.wrap(identity.display_label + mark, 53, size=9.5)
            if len(name) > 3:
                raise ValueError("Exposure label needs a larger row; never clip it")
            for i, line in enumerate(name):
                report.text(25, y + i * 3.8, line, size=9.5)
            report.text(25, y + 11.5, identity.ticker + ("" if price else f" [{identity.currency}]"),
                        size=8.5, color="slate")
            for center, regime in zip(centers, REGIMES[1:]):
                selected = metrics[metrics.instrument_id.eq(identity.instrument_id) & metrics.regime.eq(regime)]
                if len(selected) > 1:
                    raise ValueError("Ambiguous displayed metric cell")
                cell = selected.iloc[0] if len(selected) else None
                value = None if cell is None else cell["annualized_mean_raw" if price else "sharpe"]
                available = pd.notna(value) and (not price or bool(cell.sufficient))
                if not available:
                    pending = not price and not bool(identity.source_verified)
                    report.text(center, y + 1, "Identity" if pending else "Thin" if price else "N/A",
                                size=8.5, align="center", color="slate")
                    if pending:
                        report.text(center, y + 5, "pending", size=8.5, align="center", color="slate")
                    elif price:
                        report.text(center, y + 5, "history", size=8.5, align="center", color="slate")
                    ledger.append({"panel": "prices" if price else "funds",
                                   "instrument_id": identity.instrument_id, "regime": regime,
                                   "displayed": False})
                    continue
                volatility = float(cell["raw_annualized_volatility" if price else "annualized_volatility"])
                area = volatility / .1 * (8 if price else 18)
                if not np.isfinite(area) or area < 0:
                    raise ValueError("Invalid volatility for displayed cell")
                report.canvas.setFillColor(to_hex(cmap(norm(value))))
                report.canvas.circle((center - 7.5) * report.unit,
                                     (297 - y - 2) * report.unit, math.sqrt(area / math.pi),
                                     fill=1, stroke=0)
                flag = "*" if not bool(cell.sufficient) else ""
                number = f"{100 * value:+.1f}" if price else f"{value:+.2f}{flag}"
                report.number(center + 7.8, y, number)
                report.number(center + 5, y + 5, int(cell.n_unique_label_sessions))
                ledger.append({"panel": "prices" if price else "funds",
                               "instrument_id": identity.instrument_id, "regime": regime,
                               "displayed": True, "value": float(value),
                               "volatility": volatility, "n_unique_label_sessions": int(cell.n_unique_label_sessions),
                               "sufficient": bool(cell.sufficient)})
            report.line(y + 15)
            y += 15.5
        note = ("Price colour: fixed -30%/+30% annual mean; area = raw volatility. No Sharpe or ranks. "
                "Thin = insufficient saved history. [F] marks futures-labeled prices; roll/financing remains unverified."
                if price else
                "Colour: fixed -2/+2 Sharpe, Rose to Linen to Harbour blue; area = excess volatility. "
                "* insufficient sample. [D] direct/proxy-direct circularity. [A] distribution-adjustment uncertainty.")
        report.paragraph(25, y + 3, note, size=8.5, color="slate", leading=1.25)


def methods_page(report):
    y = report.page("Methodology and limitations", "What the evidence does not establish")
    sections = [
        ("Returns and timing",
         "USD funds use prescribed three-month bill excess returns. GBP uses SONIA ACT/365; "
         "EUR uses EONIA through 2021, then ESTR ACT/360. Cash is subtracted once. Non-USD results "
         "are own-currency, not unhedged USD results or observed hedge returns. Pence are divided by 100. "
         "Native execution calendars/closes and fixed 252 annualisation are unchanged."),
        ("Validation scope",
         "Ranking requires 250 unique governing XNYS label sessions and three episodes. Own-life "
         "histories are unequal; common-window, calm/stressed and extra-session results are supporting "
         "sensitivities, never silent replacements of the primary ranks. Saved 90% stationary-bootstrap "
         "intervals use 2,000 draws, mean block 21 and seed 1729; they are not strategy confidence intervals."),
        ("Source and measurement limitations",
         "EQQQ, SEML and EEXF are withheld for unresolved identities. Six bond funds marked [A] have "
         "unverified distribution adjustments, including issuer-event mismatches for IEMB. [D] marks "
         "direct/proxy-direct source circularity; exclusion results are sensitivities, not primary rank filters. "
         "eToro price bars exclude the open 25 November snapshot and merge the latest-1,000 histories; "
         "rolls and financing are unverified. They are not funded return series."),
        ("Falsification, horizon and approval",
         "This is an as-of descriptive study, not a forecast or validated allocation strategy. Failed "
         "saved-input reproduction or incompatible source/return identities invalidate the affected evidence. "
         "Predictive claims require separate out-of-sample, cost/turnover and risk validation. Highest/lowest "
         "means conditional Sharpe, not recommended weights or short trades. Research and live-trading "
         "approval are both absent for this presentation revision."),
    ]
    for title, body in sections:
        height = 18 + len(report.wrap(body, 120)) * 10.5 * 1.6 / report.unit
        if y + height > 250:
            y = report.page("Methodology and limitations", "Applicability and research limits")
        y = report.heading(y, title)
        notes = {
            "Returns and timing": "Own currency\nNo FX conversion",
            "Validation scope": "250 sessions\n3 episodes\n90% intervals",
            "Source and measurement limitations": "3 identities withheld\n6 distribution checks",
            "Falsification, horizon and approval": "Research only\nNo trading approval",
        }
        report.paragraph(151, y, notes[title], width=34, size=8.5, color="slate")
        y = report.paragraph(25, y, body) + 8


def sensitivities(report, tables, ledger):
    y = report.page("Robustness context", "Sensitivity is not a new primary ranking",
                    "Saved current-regime cells for the original top/bottom candidates; no reranking or new fit.")
    for x, label in ((25, "Ticker"), (88, "Base"), (130, "Stress"), (178, "+1 session")):
        report.text(x, y, label.upper(), size=11, role="label",
                    align="right" if x > 25 else "left", tracking=.88)
    report.line(y + 6, color="ink")
    y += 11
    primary = tables["metrics"].query("sample == 'own_life' and overlay == 'all' and variant == 'base'")
    stress = tables["ranking_own_life_stressed"]
    lag = tables["metrics_lag1"].query("sample == 'own_life' and overlay == 'all' and variant == 'base'")
    for identity in pd.concat([tables["top_candidates"], tables["bottom_candidates"]]).itertuples():
        report.text(25, y, identity.ticker, size=9.5)
        values = {}
        for x, name, frame in ((88, "base", primary), (130, "stressed", stress), (178, "lag1", lag)):
            selected = frame[frame.instrument_id.eq(identity.instrument_id) &
                             frame.regime.eq(tables["current"]["regime"])]
            value = selected.sharpe.iloc[0] if len(selected) == 1 else np.nan
            if pd.notna(value):
                report.number(x, y, f"{value:+.2f}")
                values[name] = float(value)
            else:
                report.text(x, y, "N/A", size=9.5, align="right", color="slate")
                values[name] = None
        ledger.append({"panel": "sensitivities", "instrument_id": identity.instrument_id, **values})
        report.line(y + 7)
        y += 11
    report.paragraph(
        25, y + 8,
        "Stress cells can be thin. N/A means absent from the saved eligible stress ranking, not necessarily "
        "absent raw data. Common-window/exclusion comparisons and full uncertainty fields remain in the "
        "sealed tables. These sensitivities do not replace the primary own-life/all/base ranks or "
        "establish predictive or trading validity.",
    )


def generate(source, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    source, output = Path(source).resolve(), Path(output).resolve()
    if not source.is_relative_to(ROOT):
        raise ValueError("Use a sealed source inside this repository for portable release references")
    tables = load_evidence(source)
    if sha256(source / "manifest.json") != "0770a792b44ef146772c5ef3228e4ef0fddb87c568015a5177aeb8028006180d":
        raise ValueError("This authored presentation targets the reviewed 35-ETF baseline; review newer evidence separately")
    if tables["current"]["status"] != "ASOF_ASSESSMENT":
        raise ValueError("This presentation needs a saved valid as-of assessment, not a stale-state substitution")
    source_hashes = {name: sha256(source / name) for name in SOURCE_FILES}
    fonts = ROOT / "assets/fonts"
    register_fonts(fonts)
    identity = style_identity(ROOT / "yao-secret-theme.md")
    font_hashes = {str(p.relative_to(ROOT)): sha256(p) for p in sorted(fonts.rglob("*")) if p.is_file()}
    output.mkdir(parents=True, exist_ok=False)
    (output / "charts").mkdir()
    current = tables["current"]
    cutoff = pd.Timestamp(current["as_of_utc"]).strftime("%Y-%m-%d %H:%M UTC")
    source_label = "Frozen MacroDB/Yahoo/FRED/ECB; eToro price series"
    ledger = []
    with chart_style(require_fonts=True):
        market = A4Report(fonts, source=source_label, as_of=cutoff, title="Market regime | Yao's Secret")
        y = market.page("Market note | frozen snapshot", "Market regime\nand portfolio context",
                        f"Early recession / Stressed at the saved {cutoff} assessment.", cover=True)
        y = market.brief(y, "Growth and market-implied inflation were weak, while stress was elevated. "
                            "The saved persisted state was Early recession, not an official recession call. "
                            "This edition changes presentation only; it does not refresh the assessment.")
        y = market.heading(y, "The saved state")
        for label, value in (
            ("Growth G", current["G"]), ("Growth 63-update mean", current["G_mean63"]),
            ("Inflation I", current["I"]), ("Stress S", current["S"]),
        ):
            market.text(25, y, label)
            market.number(183, y, f"{value:+.3f}", size=10.5)
            ledger.append({"panel": "state", "name": label, "value": value})
            market.line(y + 6)
            y += 9
        y = market.paragraph(25, y + 5, f"State start: {current['persisted_state_start']}; "
                             f"age: {current['state_age_sessions']} XNYS sessions. "
                             f"Input observations: {current['live_feature_observation_range']}.", color="slate") + 5
        y = market.heading(y, "Horizon and falsification")
        market.paragraph(151, y, "As-of description\nNot a forecast", width=34, size=8.5, color="slate")
        market.paragraph(25, y, "This describes the saved session, not today's market or a future return horizon. "
                         "A failed saved-input replay or a different persisted rule state invalidates this snapshot. "
                         "Predictive usefulness remains unvalidated.", size=10.5)
        market.line(252, color="sand")
        rendered = datetime.now(timezone.utc).strftime("%d %b %Y")
        market.text(25, 255, f"Yao's Secret | Reformatted {rendered}; data not refreshed", size=8.5, color="slate")
        y = market.page("Rules and history", "A persisted state, not a forecast")
        figure = timeline(tables["labels"])
        y = market.chart(y, figure, height=66) + 4
        history = accepted_window(tables["labels"])
        y = market.paragraph(25, y, f"Accepted labels: {history.index[0].date()} to {history.index[-1].date()}. "
                             f"{int((~history.valid.eq(True)).sum())} undefined post-start sessions. "
                             "Rose strip = stressed; Linen = calm. Blank boundaries/invalid periods are not filled. "
                             "History is reconstructed/non-PIT; no invented 2008 labels.",
                             size=8.5, color="slate", leading=1.25) + 8
        y = market.heading(y, "The rules are unchanged")
        y = market.paragraph(25, y, "Growth/inflation signs use +/-0.25 hysteresis and five-session persistence. "
                             "Weak growth/low inflation is Early recession if G is at/below its 63-update mean, "
                             "Late recession if above. Stress enters above 2 and exits after five sessions at/below 2.") + 8
        y = market.heading(y, "Read performance with its limits")
        market.paragraph(25, y, "The companion ETF analysis retains 35 measured funds, three withheld identities "
                         "and 43 unranked price series. Own-currency returns, unequal histories, circular inputs "
                         "and unresolved distribution adjustments restrict comparisons. No weights, short trades "
                         "or investment/eToro eligibility approval are implied.")
        market.save(output / "market-regime.pdf")
        performance = A4Report(fonts, source=source_label, as_of=cutoff, title="ETF performance | Yao's Secret")
        y = performance.page("Research note | frozen evidence", "ETF performance\nacross macro regimes",
                             "Actual retained histories; convention-v1.3+M1 / performance-0.3.", cover=True)
        y = performance.brief(y, "The saved Early recession ranks favour US large-cap equities on conditional Sharpe. "
                                  "Estimation intervals overlap, so rank differences are not a validated forecast. "
                                  "All 38 proposed ETF rows remain visible; three unverified identities are withheld.")
        y = performance.heading(y, "Scope and reading guide")
        y = performance.paragraph(25, y, "35 measured ETFs; 38 proposed ETF rows; 43 separate price series. "
                                   "Five regime columns preserve the saved own-life/all/base panel. "
                                   "Primary ranks retain the existing minimum-cell rule and tie-break. "
                                   "The commodity/FX price appendix is not a funded-return or Sharpe ranking.") + 8
        y = performance.heading(y, "The question and time horizon")
        performance.paragraph(151, y, "Retrospective\nNo forward weights", width=34, size=8.5, color="slate")
        y = performance.paragraph(25, y, "How did these retained exposures perform under the accepted rule-based "
                                   "states? The horizon is retrospective through the saved 25 November cutoff, "
                                   "not a forward allocation recommendation. Invalid source identities or failed "
                                   "reproduction falsify affected measurements; predictive claims require new validation.") + 7
        performance.paragraph(25, y, "This reformatted candidate is not approved research or a strategy approved "
                              "for live trading. See the final methodology pages and the source archive for "
                              "validation evidence, complete metrics and applicability limits.", color="slate")
        performance.line(252, color="sand")
        performance.text(25, 255, f"Yao's Secret | Reformatted {rendered}; evidence unchanged", size=8.5, color="slate")
        y = performance.page("Saved current-regime comparison", "Highest and lowest conditional Sharpe",
                             "Early recession | own-life, all days | unequal histories; intervals are not forecasts.")
        y = rank_table(performance, y, tables["top_candidates"], "Highest conditional Sharpe", ledger)
        y = rank_table(performance, y, tables["bottom_candidates"], "Lowest conditional Sharpe", ledger)
        performance.paragraph(25, y, "n = unique governing label sessions; ep = episodes. [D] source circularity. "
                              "Lower/upper 90% interval endpoints are stacked. Lowest is not a short trade.",
                              size=8.5, color="slate", leading=1.25)
        matrix_pages(performance, tables["identities"], tables["metrics"], ledger=ledger)
        matrix_pages(performance, tables["price_identities"], tables["price_metrics"], price=True, ledger=ledger)
        sensitivities(performance, tables, ledger)
        methods_page(performance)
        performance.save(output / "etf-performance.pdf")
        export_chart(figure, output / "charts/regime-timeline.png", source=source_label, as_of=cutoff)
        export_chart(figure, output / "charts/regime-timeline.svg", source=source_label, as_of=cutoff)
        plt.close(figure)
    code_files = [
        Path(__file__).resolve(), ROOT / "src/research_reporting/__init__.py",
        ROOT / "src/research_reporting/pdf.py", ROOT / "yao-secret-theme.md", ROOT / "research/components.yaml",
    ]
    for path in code_files:
        destination = output / "code_snapshot" / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
    (output / "displayed-evidence.json").write_text(json.dumps(ledger, indent=2, allow_nan=False) + "\n")
    verify_run(source)
    if source_hashes != {name: sha256(source / name) for name in SOURCE_FILES}:
        raise ValueError("Frozen source changed during rendering")
    if identity != style_identity(ROOT / "yao-secret-theme.md") or font_hashes != {
            str(p.relative_to(ROOT)): sha256(p) for p in sorted(fonts.rglob("*")) if p.is_file()}:
        raise ValueError("Theme/font identity changed during rendering")
    manifest = {
        "schema_version": 1, "study_id": "market_regime", "release_version": output.name,
        "status": "candidate_presentation_revision_not_approved_research",
        "generated_at": datetime.now(timezone.utc).isoformat(), "data_as_of": current["as_of_utc"],
        "new_data_collection": False, "methodology_changed": False, "live_trading_approved": False,
        "source_archive": str(source.relative_to(ROOT)), "source_manifest_sha256": sha256(source / "manifest.json"),
        "source_artifacts": source_hashes, "reporting": {**identity, "page_format": "A4 portrait",
            "margins_mm": {"sides": 25, "top_bottom": 22}, "font_artifacts": font_hashes,
            "pages": {"market-regime.pdf": market.pages, "etf-performance.pdf": performance.pages}},
        "scope": {"measured_etfs": int(tables["identities"].source_verified.sum()),
                  "proposed_etf_rows": len(tables["identities"]), "unranked_price_series": len(tables["price_identities"])},
        "methodology": "Frozen convention-v1.3+M1, detector v1.2/1.2-S1, performance-0.3",
        "reuse": {
            "reused": ["Frozen metrics/ranks/labels and original source archive",
                       "research_reporting palette, chart export and font registration",
                       "accepted_window / regime_episodes and existing replay/seal validation"],
            "added": [{"name": "yao_a4_report", "version": "1.0.0", "parameters": {},
                       "registry": "research/components.yaml", "implementation": "src/research_reporting/pdf.py"}],
            "rationale": "The reviewed A2 renderer cannot provide the requested A4 typography/layout without "
                         "changing pinned code. Add a reusable presentation-only template, not duplicate analytics.",
        },
        "code": {"git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                 "dirty_source_snapshot": {str(p.relative_to(ROOT)): sha256(p) for p in code_files}},
        "dependencies": {name: metadata.version(name) for name in (
            "matplotlib", "reportlab", "PyMuPDF", "numpy", "pandas", "pyarrow", "fonttools", "Pillow")},
        "reproduction_command": (
            "PYTHONPATH=src:. python -m research.market_regime.themed_report --source "
            + str(source.relative_to(ROOT)) + " --out research/releases/market_regime/NEW_VERSION"),
        "review": {"status": "pending_human_research_review", "approval_date": None,
                  "conditions": ["Retrospective saved-input evidence; not a refreshed live assessment",
                                 "Own-currency/unequal-history and measurement limitations retained"]},
    }
    manifest["artifacts"] = {str(p.relative_to(output)): sha256(p)
                             for p in sorted(output.rglob("*")) if p.is_file()}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(generate(args.source, args.out)["reporting"]["pages"], indent=2))
