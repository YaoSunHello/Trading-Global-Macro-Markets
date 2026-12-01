"""Read all downloaded DWS Xtrackers folders into flat files. Offline; does not touch MacroDB.

    PYTHONPATH=src:. python3 -m research.etf_screening.read_dws
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from macrodb.etf import dws
from research.etf_screening.common import sha256
from research_library.etf import tracking

ROOT = Path(__file__).resolve().parents[2]
RECONCILE_TOLERANCE_BP = 5.0
SPIKE_THRESHOLD = 0.05
CODE = ["src/macrodb/etf/dws.py", "src/research_library/etf/tracking.py",
        "research/etf_screening/read_dws.py", "research/etf_screening/common.py"]


def _longest_history(folder, isin):
    """Use the longest history export; every other export must agree with it where they overlap."""
    files = sorted(folder.glob("HistoricalData*.xlsx"))
    if not files:
        raise ValueError("no HistoricalData file")
    histories = {path: dws.read_history(path, isin) for path in files}
    chosen = max(files, key=lambda path: len(histories[path]["nav"]))
    for path in files:
        for name in ("nav", "index"):
            both = pd.concat([histories[chosen][name], histories[path][name]], axis=1, join="inner")
            if len(both) and ((both.iloc[:, 0] / both.iloc[:, 1] - 1).abs() > 1e-6).any():
                raise ValueError(f"{path.name} disagrees with {chosen.name} on {name}")
    return chosen, histories[chosen]


def _only(files, what):
    if len(files) != 1:
        raise ValueError(f"expected one {what}, found {len(files)}")
    return files[0]


def read_folder(folder):
    isin, ticker = folder.name.split("_", 1)
    history_file, history = _longest_history(folder, isin)
    holding_file = _only(sorted(folder.glob("Constituent*.xlsx")), "constituent file")
    kiid_file = _only(sorted(folder.glob("DWS_UKKIID*.pdf")), "KIID")
    page_file = _only(sorted(p for p in folder.glob("*.pdf") if p.name.startswith("Xtrackers") and isin in p.name
                             and "Report" not in p.name), "product page print")
    page = dws.parse_product_page(dws.pdf_text(page_file))
    kiid = dws.parse_kiid(dws.pdf_text(kiid_file))
    facts, flags = page["facts"], []
    if facts["income"] != "Capitalizing":
        raise ValueError(f"income treatment is {facts['income']}: NAV is not a total return without distributions")
    holdings_label, holdings = dws.read_constituents(holding_file)
    nav, index = history["nav"], history["index"]

    frame = tracking.align(nav, nav, index)
    stats = tracking.tracking_statistics(frame, spike_threshold=SPIKE_THRESHOLD)
    lag = (nav.index[-1] - index.index[-1]).days
    if lag > 4:
        flags.append(f"index_ends_{lag}_days_before_nav")
    if history["benchmark_change_note"]:
        flags.append("benchmark_changed")
    if len(stats["excluded"]):
        flags.append(f"days_excluded_as_faults:{len(stats['excluded'])}")
    swap = "Swap" in (facts["method"] or "")
    if swap:
        flags.append("holdings_are_substitute_basket")
    weight_sum = holdings["weight_pct"].sum()
    if abs(weight_sum - 100) > 1:
        flags.append(f"holdings_weight_sum:{weight_sum:.2f}")

    periods = [("annualised", r, r["as_of"] - pd.DateOffset(years=r["years"]), r["as_of"], r["years"])
               for r in page["annualised"]]
    periods += [("calendar", r, pd.Timestamp(r["year"] - 1, 12, 31), pd.Timestamp(r["year"], 12, 31), 1)
                for r in page["calendar"]]
    checks = []
    for kind, record, start, end, years in periods:
        row = {"kind": kind, "start": start.date(), "end": end.date(), "fund_pct": record["fund_pct"],
               "benchmark_pct": record["benchmark_pct"], "fund_diff_bp": None, "benchmark_diff_bp": None}
        for name, series, key in (("fund", nav, "fund_pct"), ("benchmark", index, "benchmark_pct")):
            first, last = series[:start], series[:end]
            if record[key] is None or not len(first) or not len(last) or (end - last.index[-1]).days > 7:
                continue
            if kind == "calendar" and name == "benchmark" and history["benchmark_change_note"]:
                continue  # the index level is reset at the change
            rebuilt = ((last.iloc[-1] / first.iloc[-1]) ** (1 / years) - 1) * 100
            row[f"{name}_diff_bp"] = (rebuilt - record[key]) * 100
        differences = [abs(v) for v in (row["fund_diff_bp"], row["benchmark_diff_bp"]) if v is not None]
        if differences:
            row["within_tolerance"] = bool(max(differences) <= RECONCILE_TOLERANCE_BP)
            checks.append(row)
    if not checks:
        flags.append("not_reconciled")
    elif not all(check["within_tolerance"] for check in checks):
        flags.append("reconciliation_outside_tolerance")

    summary = {
        "isin": isin, "ticker": ticker, "issuing_company": kiid["umbrella"],
        "ter_pct": float(facts["ter"]) if facts["ter"] else None,
        "share_class_currency": facts["share_class_currency"], "income": facts["income"], "method": facts["method"],
        "launch_date": facts["launch_date"], "fund_assets": facts["fund_assets"], "benchmark": kiid["index_name"],
        "benchmark_change_note": history["benchmark_change_note"], "nav_currency": history["currency"],
        "nav_start": nav.index[0].date(), "nav_end": nav.index[-1].date(), "matched_end": frame.index[-1].date(),
        "holdings_as_of_label": holdings_label, "holding_lines": len(holdings),
        "holding_weight_sum_pct": round(weight_sum, 2), "largest_line_pct": holdings["weight_pct"].max(),
        "holdings_kind": "substitute_basket" if swap else "fund_holdings", "flags": ";".join(flags),
    }
    series = pd.concat({"nav": nav, "fund_tr": nav, "benchmark_tr": index}, axis=1).sort_index()
    used = [history_file, holding_file, kiid_file, page_file]
    inputs = {str(path.relative_to(ROOT)): sha256(path) for path in used}
    return summary, stats, checks, series, holdings, inputs


def run(inbox, output):
    output.mkdir(parents=True, exist_ok=False)
    for name in ("series", "holdings"):
        (output / name).mkdir()
    funds, rows, checks, days, failures, inputs = [], [], [], [], [], {}
    folders = sorted(path for path in inbox.glob("*_*") if path.is_dir() and list(path.glob("DWS_UKKIID*.pdf")))
    for folder in folders:
        try:
            summary, stats, checked, series, holdings, used = read_folder(folder)
        except Exception as error:  # report every folder; one bad export must not hide the others
            failures.append({"folder": folder.name, "error": f"{type(error).__name__}: {error}"})
            continue
        key = {"isin": summary["isin"], "ticker": summary["ticker"]}
        funds.append(summary)
        rows += [{**key, **window, "basis": "calculated", "confidence": "standard"} for window in stats["windows"]]
        checks += [{**key, **check} for check in checked]
        for kind in ("excluded", "review"):
            days += [{**key, "date": date.date(), "gap_bp": gap * 1e4, "action": kind} for date, gap in stats[kind].items()]
        series.rename_axis("date").to_parquet(output / "series" / f"{key['isin']}.parquet")
        holdings.astype({c: str for c in holdings.columns if holdings[c].dtype == object}).to_parquet(
            output / "holdings" / f"{key['isin']}.parquet")
        inputs.update(used)
    for name, records in (("funds", funds), ("tracking", rows), ("reconciliation", checks),
                          ("flagged_days", days), ("failures", failures)):
        pd.DataFrame(records).to_csv(output / f"{name}.csv", index=False, float_format="%.4f")
    manifest = {
        "run_at": datetime.now(timezone.utc).isoformat(), "status": "exploratory_not_validated",
        "parameters": {"spike_threshold": SPIKE_THRESHOLD, "reconcile_tolerance_bp": RECONCILE_TOLERANCE_BP},
        "code_sha256": {name: sha256(ROOT / name) for name in CODE}, "input_sha256": inputs,
        "folders": len(folders), "read": len(funds), "failed": len(failures),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inbox", type=Path, default=ROOT / "data/etf_screening/inbox")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    parser.add_argument("--output", type=Path, default=ROOT / "data/etf_screening/processed" / f"dws_{stamp}")
    args = parser.parse_args()
    manifest = run(args.inbox, args.output)
    print(f"read {manifest['read']} of {manifest['folders']} folders, {manifest['failed']} failed -> {args.output}")


if __name__ == "__main__":
    main()
