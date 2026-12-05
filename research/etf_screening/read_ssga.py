"""Read all downloaded State Street folders into flat files. Offline; does not touch MacroDB.

    PYTHONPATH=src:. python3 -m research.etf_screening.read_ssga
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from macrodb.etf import ssga
from research.etf_screening.common import sha256
from research_library.etf import returns, tracking

ROOT = Path(__file__).resolve().parents[2]
RECONCILE_TOLERANCE_BP = 5.0
LARGE_MOVE = 0.15
CODE = ["src/macrodb/etf/ssga.py", "src/research_library/etf/returns.py", "src/research_library/etf/tracking.py",
        "research/etf_screening/read_ssga.py", "research/etf_screening/common.py"]


def _one(folder, pattern, required=True):
    found = sorted(folder.glob(pattern))
    if len(found) > 1 or (required and not found):
        raise ValueError(f"expected one file matching {pattern}, found {len(found)}")
    return found[0] if found else None


def read_folder(folder):
    isin, ticker = folder.name.split("_", 1)
    nav_file, holding_file = _one(folder, "navhist*.xlsx"), _one(folder, "holdings-daily*.xlsx")
    sheet_file = _one(folder, "factsheet*.pdf")
    distribution_file = _one(folder, "*distributions*.xlsx", required=False)
    sheet = ssga.read_factsheet(sheet_file)
    facts, flags, actions = sheet["facts"], [], []
    if facts.get("isin") != isin:
        raise ValueError(f"factsheet ISIN is {facts.get('isin')}, folder is {isin}")
    nav, shares, currency = ssga.read_nav(nav_file, isin)
    holdings_as_of, holdings = ssga.read_holdings(holding_file, isin)

    splits = returns.detect_splits(nav, shares)
    for date, factor in splits.items():
        flags.append(f"split_adjusted:{factor:g}:1")
        actions.append({"date": date.date(), "kind": "split", "value": factor})
    distributions = None
    if "Distribution" in facts.get("income", ""):
        if distribution_file is None:
            raise ValueError("distributing fund without a distribution file: total return unavailable")
        distributions, paid_currency = ssga.read_distributions(distribution_file, isin)
        if paid_currency != currency:
            raise ValueError(f"distributions in {paid_currency}, NAV in {currency}")
        distributions = distributions[distributions.index <= nav.index[-1]]
    adjusted, levels = returns.total_return(nav, splits, distributions)
    moves = adjusted.pct_change()
    for date, move in moves[moves.abs() > LARGE_MOVE].items():
        actions.append({"date": date.date(), "kind": "large_move_review", "value": move})

    checks = []
    for record in sheet["published"]:
        rebuilt = tracking.annualised_to(levels, record["as_of"], record["years"])
        if rebuilt is None:
            continue
        difference = (rebuilt - record["fund_pct"]) * 100
        checks.append({**record, "fund_diff_bp": difference,
                       "within_tolerance": bool(abs(difference) <= RECONCILE_TOLERANCE_BP)})
    if not checks:
        flags.append("not_reconciled")
    elif not all(check["within_tolerance"] for check in checks):
        flags.append("reconciliation_outside_tolerance")
    weight_sum = holdings["Percent of Fund"].sum()
    if abs(weight_sum - 100) > 1:
        flags.append(f"holdings_weight_sum:{weight_sum:.2f}")

    performance = [{
        "years": record["years"], "end": record["as_of"].date(), "fund_pct": record["fund_pct"],
        "benchmark_pct": record["benchmark_pct"], "td_bp": (record["fund_pct"] - record["benchmark_pct"]) * 100,
        "te_daily_bp": None, "te_weekly_bp": None, "te_monthly_bp": None,
        "basis": "issuer_reported", "confidence": "lower",
    } for record in sheet["published"]]
    summary = {
        "isin": isin, "ticker": ticker, "issuing_company": facts.get("umbrella"),
        "ter_pct": float(facts["ter"].rstrip("%")) if "ter" in facts else None,
        "share_class_currency": facts.get("share_class_currency"), "income": facts.get("income"),
        "method": facts.get("method"), "launch_date": facts.get("inception_date"),
        "share_class_assets_millions": facts.get("share_class_assets_millions"),
        "fund_assets_millions": facts.get("fund_assets_millions"),
        "benchmark": facts.get("index_name"), "benchmark_ticker": facts.get("index_ticker"),
        "factsheet_as_of": sheet["as_of"].date(), "nav_currency": currency,
        "nav_start": nav.index[0].date(), "nav_end": nav.index[-1].date(),
        "holdings_as_of": holdings_as_of.date() if holdings_as_of is not None else None,
        "holding_lines": len(holdings), "holding_weight_sum_pct": round(weight_sum, 2),
        "largest_line_pct": holdings["Percent of Fund"].max(), "flags": ";".join(flags),
    }
    series = pd.DataFrame({"nav": nav, "nav_split_adjusted": adjusted, "fund_tr": levels, "shares": shares})
    used = [nav_file, holding_file, sheet_file] + ([distribution_file] if distributions is not None else [])
    inputs = {str(path.relative_to(ROOT)): sha256(path) for path in used}
    return summary, performance, checks, actions, series, holdings, inputs


def run(inbox, output):
    output.mkdir(parents=True, exist_ok=False)
    for name in ("series", "holdings"):
        (output / name).mkdir()
    funds, rows, checks, actions, failures, inputs = [], [], [], [], [], {}
    folders = sorted(path for path in inbox.glob("*_*") if path.is_dir() and list(path.glob("navhist*.xlsx")))
    for folder in folders:
        try:
            summary, performance, checked, acted, series, holdings, used = read_folder(folder)
        except Exception as error:  # report every folder; one bad export must not hide the others
            failures.append({"folder": folder.name, "error": f"{type(error).__name__}: {error}"})
            continue
        key = {"isin": summary["isin"], "ticker": summary["ticker"]}
        funds.append(summary)
        rows += [{**key, **row} for row in performance]
        checks += [{**key, **check} for check in checked]
        actions += [{**key, **action} for action in acted]
        series.rename_axis("date").to_parquet(output / "series" / f"{key['isin']}.parquet")
        holdings.astype({c: str for c in holdings.columns if holdings[c].dtype == object}).to_parquet(
            output / "holdings" / f"{key['isin']}.parquet")
        inputs.update(used)
    for name, records in (("funds", funds), ("tracking", rows), ("reconciliation", checks),
                          ("corporate_actions", actions), ("failures", failures)):
        pd.DataFrame(records).to_csv(output / f"{name}.csv", index=False, float_format="%.4f")
    manifest = {
        "run_at": datetime.now(timezone.utc).isoformat(), "status": "exploratory_not_validated",
        "parameters": {"reconcile_tolerance_bp": RECONCILE_TOLERANCE_BP, "large_move_review": LARGE_MOVE},
        "code_sha256": {name: sha256(ROOT / name) for name in CODE}, "input_sha256": inputs,
        "folders": len(folders), "read": len(funds), "failed": len(failures),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inbox", type=Path, default=ROOT / "data/etf_screening/inbox")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    parser.add_argument("--output", type=Path, default=ROOT / "data/etf_screening/processed" / f"ssga_{stamp}")
    args = parser.parse_args()
    manifest = run(args.inbox, args.output)
    print(f"read {manifest['read']} of {manifest['folders']} folders, {manifest['failed']} failed -> {args.output}")


if __name__ == "__main__":
    main()
