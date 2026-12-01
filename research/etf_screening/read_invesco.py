"""Read all downloaded Invesco folders into flat files. Offline; does not touch MacroDB.

No daily NAV or index history is available for these funds: fund-versus-index figures are issuer-reported
and tracking error is left blank.

    PYTHONPATH=src:. python3 -m research.etf_screening.read_invesco
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from macrodb.etf import invesco
from research.etf_screening.common import sha256

ROOT = Path(__file__).resolve().parents[2]
CODE = ["src/macrodb/etf/invesco.py", "research/etf_screening/read_invesco.py", "research/etf_screening/common.py"]


def read_folder(folder):
    isin, ticker = folder.name.split("_", 1)
    sheets = sorted(folder.glob("*_factsheet_en*.pdf"))
    if len(sheets) != 1:
        raise ValueError(f"expected one factsheet, found {len(sheets)}")
    parsed = invesco.parse_factsheet(invesco.factsheet_text(sheets[0]))
    facts, flags = parsed["facts"], []
    if facts["isin"] != isin:
        raise ValueError(f"factsheet ISIN is {facts['isin']}, folder is {isin}")
    checks = [{**row} for row in invesco.rolling_consistency(parsed)]
    if not checks:
        flags.append("rolling_check_unavailable")
    elif not all(check["consistent"] for check in checks):
        flags.append("rolling_vs_cumulative_inconsistent")

    exposure_file = next(iter(sorted(folder.glob("Top_10_exposures-holdings.xlsx"))), None)
    basket_file = next(iter(sorted(folder.glob("View_Basket_Constituents-holdings.xlsx"))), None)
    weights, used = {}, [sheets[0]]
    for kind, path in (("exposure", exposure_file), ("basket", basket_file)):
        if path is not None:
            weights[kind] = invesco.read_weights(path)
            used.append(path)
    if "exposure" not in weights:
        flags.append("no_holdings_file")
    if facts["method"] == "Synthetic" and "basket" not in weights:
        flags.append("swap_basket_missing")
    for kind, (as_of, table) in weights.items():
        total = table["weight_pct"].sum()
        if abs(total - 100) > 1:
            flags.append(f"{kind}_weight_sum:{total:.2f}")
    exposure = weights.get("exposure", (None, None))
    summary = {
        "isin": isin, "ticker": ticker, "issuing_company": facts["umbrella"],
        "ter_pct": float(facts["ter"]) if facts["ter"] else None,
        "swap_fee_pct": float(facts["swap_fee"]) if facts["swap_fee"] else None, "income": facts["income"],
        "method": facts["method"], "launch_date": facts["launch_date"],
        "fund_size_millions": facts["fund_size_millions"], "nav_per_share": facts["nav_per_share"],
        "benchmark": facts["index_name"], "benchmark_ticker": facts["index_ticker"],
        "factsheet_as_of": parsed["as_of"].date(),
        "exposure_as_of": exposure[0].date() if exposure[0] is not None and pd.notna(exposure[0]) else None,
        "exposure_lines": len(exposure[1]) if exposure[1] is not None else 0,
        "basket_lines": len(weights["basket"][1]) if "basket" in weights else 0,
        "largest_line_pct": exposure[1]["weight_pct"].max() if exposure[1] is not None else None,
        "flags": ";".join(flags),
    }
    performance = []
    for record in parsed["cumulative"]:
        fund = invesco.annualise(record["fund_pct"], record["years"])
        index = invesco.annualise(record["benchmark_pct"], record["years"])
        performance.append({
            "years": record["years"], "end": parsed["as_of"].date(), "fund_pct": fund, "benchmark_pct": index,
            "td_bp": (fund - index) * 100, "te_daily_bp": None, "te_weekly_bp": None, "te_monthly_bp": None,
            "basis": "issuer_reported", "confidence": "lower"})
    tables = {kind: table for kind, (as_of, table) in weights.items()}
    inputs = {str(path.relative_to(ROOT)): sha256(path) for path in used}
    return summary, performance, checks, tables, inputs


def run(inbox, output):
    output.mkdir(parents=True, exist_ok=False)
    (output / "holdings").mkdir()
    funds, rows, checks, failures, inputs = [], [], [], [], {}
    folders = sorted(path for path in inbox.glob("*_*") if path.is_dir() and list(path.glob("*_factsheet_en*.pdf")))
    for folder in folders:
        try:
            summary, performance, checked, tables, used = read_folder(folder)
        except Exception as error:  # report every folder; one bad export must not hide the others
            failures.append({"folder": folder.name, "error": f"{type(error).__name__}: {error}"})
            continue
        key = {"isin": summary["isin"], "ticker": summary["ticker"]}
        funds.append(summary)
        rows += [{**key, **row} for row in performance]
        checks += [{**key, **check} for check in checked]
        for kind, table in tables.items():
            table.astype({c: str for c in table.columns if table[c].dtype == object}).to_parquet(
                output / "holdings" / f"{key['isin']}_{kind}.parquet")
        inputs.update(used)
    for name, records in (("funds", funds), ("tracking", rows), ("rolling_checks", checks), ("failures", failures)):
        pd.DataFrame(records).to_csv(output / f"{name}.csv", index=False, float_format="%.4f")
    manifest = {
        "run_at": datetime.now(timezone.utc).isoformat(), "status": "exploratory_not_validated",
        "code_sha256": {name: sha256(ROOT / name) for name in CODE}, "input_sha256": inputs,
        "folders": len(folders), "read": len(funds), "failed": len(failures),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inbox", type=Path, default=ROOT / "data/etf_screening/inbox")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    parser.add_argument("--output", type=Path, default=ROOT / "data/etf_screening/processed" / f"invesco_{stamp}")
    args = parser.parse_args()
    manifest = run(args.inbox, args.output)
    print(f"read {manifest['read']} of {manifest['folders']} folders, {manifest['failed']} failed -> {args.output}")


if __name__ == "__main__":
    main()
