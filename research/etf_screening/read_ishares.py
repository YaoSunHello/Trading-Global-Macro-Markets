"""Read all downloaded iShares folders into flat files. Offline; does not touch MacroDB.

    PYTHONPATH=src:. python -m research.etf_screening.read_ishares
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from macrodb.etf import ishares
from research.etf_screening.common import sha256
from research_library.etf import tracking

ROOT = Path(__file__).resolve().parents[2]
RECONCILE_TOLERANCE_BP = 5.0
SPIKE_THRESHOLD = 0.05
CODE = ["src/macrodb/etf/ishares.py", "src/research_library/etf/tracking.py",
        "research/etf_screening/read_ishares.py",
        "research/etf_screening/common.py"]


def read_folder(folder):
    isin, ticker = folder.name.split("_", 1)
    fund_files, holding_files = sorted(folder.glob("*_fund.xls")), sorted(folder.glob("*_holdings.csv"))
    if len(fund_files) != 1 or len(holding_files) != 1:
        raise ValueError(f"expected one fund file and one holdings file, found {len(fund_files)} and {len(holding_files)}")
    data = ishares.read_fund_file(fund_files[0])
    holdings_as_of, holdings = ishares.read_holdings(holding_files[0])
    facts, flags = data["facts"], []

    def fact(*labels):
        return next((facts[label]["value"] for label in labels if label in facts), None)

    if fact("ISIN") != isin:
        raise ValueError(f"ISIN in file is {fact('ISIN')}, folder is {isin}")
    page_ticker = holding_files[0].name.split("_")[0]
    if page_ticker != ticker:
        flags.append(f"ticker_mismatch:{page_ticker}")
    weight_sum = holdings["Weight (%)"].sum()
    if abs(weight_sum - 100) > 1:
        flags.append(f"holdings_weight_sum:{weight_sum:.2f}")
    # Equity-type index names normally state "Net"; bond index names do not, so they are not flagged.
    if fact("Asset Class") != "Fixed Income" and not re.search(r"\bNet\b|\bNTR\b", data["benchmark_name"], re.I):
        flags.append("benchmark_return_basis_unverified")

    frame = tracking.align(data["nav"], data["fund"], data["benchmark"])
    filled = len(data["fund"].index.difference(data["nav"].index))
    if filled:
        flags.append(f"non_nav_dates_dropped:{filled}")
    if frame.index.to_series().diff().dt.days.max() > 10:
        flags.append("gap_over_10_days")
    stats = tracking.tracking_statistics(frame, spike_threshold=SPIKE_THRESHOLD)
    if len(stats["excluded"]):
        flags.append(f"days_excluded_as_faults:{len(stats['excluded'])}")
    for window in stats["windows"]:
        daily, monthly = window["te_daily_bp"], window["te_monthly_bp"]
        if window["years"] == 3 and daily and monthly and max(daily, monthly) > 3 * min(daily, monthly):
            flags.append("te_daily_monthly_disagree_3y")
    checks = tracking.reconcile_annualised(frame, data["published"])
    for check in checks:
        check["within_tolerance"] = bool(max(abs(check["fund_diff_bp"]), abs(check["benchmark_diff_bp"]))
                                         <= RECONCILE_TOLERANCE_BP)
    if not checks:
        flags.append("not_reconciled")
    elif not all(check["within_tolerance"] for check in checks):
        flags.append("reconciliation_outside_tolerance")

    summary = {
        "isin": isin, "ticker": ticker, "issuing_company": fact("Issuing Company"),
        "asset_class": fact("Asset Class"), "ter_pct": ishares.parse_number(fact("Total Expense Ratio")),
        "share_class_currency": fact("Share Class Currency"), "income": fact("Use of Income"),
        "structure": fact("Product Structure"), "method": fact("Methodology"),
        "launch_date": fact("Share Class Launch Date", "Inception Date", "Fund Launch Date"),
        "share_class_net_assets": fact("Net Assets of Share Class", "Net Assets"),
        "fund_net_assets": fact("Net Assets of Fund"), "benchmark": data["benchmark_name"],
        "nav_start": data["nav"].index[0].date(), "nav_end": data["nav"].index[-1].date(),
        "matched_end": frame.index[-1].date(), "holdings_as_of": holdings_as_of.date() if holdings_as_of is not None else None,
        "holding_lines": len(holdings), "holding_weight_sum_pct": round(weight_sum, 2),
        "largest_line_pct": holdings["Weight (%)"].max(), "flags": ";".join(flags),
    }
    series = pd.concat({"nav": data["nav"], "fund_tr": data["fund"], "benchmark_tr": data["benchmark"]}, axis=1).sort_index()
    inputs = {str(path.relative_to(ROOT)): sha256(path) for path in fund_files + holding_files}
    return summary, stats, checks, series, holdings, inputs


def run(inbox, output):
    output.mkdir(parents=True, exist_ok=False)
    for name in ("series", "holdings"):
        (output / name).mkdir()
    funds, rows, checks, days, failures, inputs = [], [], [], [], [], {}
    folders = sorted(path for path in inbox.glob("*_*") if path.is_dir() and list(path.glob("*_fund.xls")))
    for folder in folders:
        try:
            summary, stats, checked, series, holdings, used = read_folder(folder)
        except Exception as error:  # report every folder; one bad export must not hide the others
            failures.append({"folder": folder.name, "error": f"{type(error).__name__}: {error}"})
            continue
        key = {"isin": summary["isin"], "ticker": summary["ticker"]}
        funds.append(summary)
        rows += [{**key, **window} for window in stats["windows"]]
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
        "parameters": {"spike_threshold": SPIKE_THRESHOLD, "review_threshold": 0.01,
                       "reconcile_tolerance_bp": RECONCILE_TOLERANCE_BP, "windows_years": [1, 3, 5]},
        "code_sha256": {name: sha256(ROOT / name) for name in CODE}, "input_sha256": inputs,
        "folders": len(folders), "read": len(funds), "failed": len(failures),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inbox", type=Path, default=ROOT / "data/etf_screening/inbox")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    parser.add_argument("--output", type=Path, default=ROOT / "data/etf_screening/processed" / f"ishares_{stamp}")
    args = parser.parse_args()
    manifest = run(args.inbox, args.output)
    print(f"read {manifest['read']} of {manifest['folders']} folders, {manifest['failed']} failed -> {args.output}")


if __name__ == "__main__":
    main()
