"""Read all downloaded Vanguard folders into flat files. Offline; does not touch MacroDB.

    PYTHONPATH=src:. python3 -m research.etf_screening.read_vanguard
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from macrodb.etf import vanguard
from research.etf_screening.common import sha256
from research_library.etf import returns, tracking

ROOT = Path(__file__).resolve().parents[2]
RECONCILE_TOLERANCE_BP = 5.0
LARGE_MOVE = 0.15
CODE = ["src/macrodb/etf/vanguard.py", "src/research_library/etf/returns.py", "src/research_library/etf/tracking.py",
        "research/etf_screening/read_vanguard.py", "research/etf_screening/common.py"]


def _one(folder, pattern, required=True):
    found = sorted(folder.glob(pattern))
    if len(found) > 1 or (required and not found):
        raise ValueError(f"expected one file matching {pattern}, found {len(found)}")
    return found[0] if found else None


def read_folder(folder):
    isin, ticker = folder.name.split("_", 1)
    price_file, holding_file = _one(folder, "Historical Prices*.xlsx"), _one(folder, "Holdings details*.xlsx")
    sheet_file = _one(folder, "*_EU_INT_UK_EN.pdf")
    distribution_file = _one(folder, "Distribution History*.xlsx", required=False)
    sheet = vanguard.read_factsheet(sheet_file)
    facts, flags, actions = sheet["facts"], [], []
    nav, nav_column = vanguard.read_prices(price_file)
    holdings_as_of, holdings = vanguard.read_holdings(holding_file)

    distributions = None
    if facts["income"] == "Distributing":
        if distribution_file is None:
            raise ValueError("distributing fund without a distribution file: total return unavailable")
        distributions, kinds = vanguard.read_distributions(distribution_file)
        if kinds != ["Income"]:
            flags.append(f"distribution_types:{'/'.join(kinds)}")
        distributions = distributions[distributions.index <= nav.index[-1]]
    adjusted, levels = returns.total_return(nav, None, distributions)
    moves = adjusted.pct_change()
    for date, move in moves[moves.abs() > LARGE_MOVE].items():
        actions.append({"date": date.date(), "kind": "large_move_review", "value": move})
    if len(actions):
        flags.append("large_moves_review")

    checks = []
    for record in sheet["published"]:
        rebuilt = tracking.annualised_to(levels, record["as_of"], record["years"])
        if rebuilt is None:
            continue
        difference = (rebuilt - record["fund_pct"]) * 100
        checks.append({**record, "fund_diff_bp": difference, "within_tolerance": bool(abs(difference) <= RECONCILE_TOLERANCE_BP)})
    if not checks:
        flags.append("not_reconciled")
    elif not all(check["within_tolerance"] for check in checks):
        flags.append("reconciliation_outside_tolerance")
    weight_sum = holdings["weight_pct"].sum()
    if abs(weight_sum - 100) > 1:
        flags.append(f"holdings_weight_sum:{weight_sum:.2f}")

    performance = [{
        "years": record["years"], "end": record["as_of"].date(), "fund_pct": record["fund_pct"],
        "benchmark_pct": record["benchmark_pct"], "td_bp": (record["fund_pct"] - record["benchmark_pct"]) * 100,
        "te_daily_bp": None, "te_weekly_bp": None, "te_monthly_bp": None,
        "basis": "issuer_reported", "confidence": "lower",
    } for record in sheet["published"]]
    summary = {
        "isin": isin, "ticker": ticker, "issuing_company": "Vanguard Funds plc", "title": facts["title"],
        "ter_pct": float(facts["ter"]) if facts["ter"] else None, "income": facts["income"],
        "launch_date": facts["inception"], "fund_assets_millions": facts["fund_assets_millions"],
        "share_class_assets_millions": facts["share_class_assets_millions"], "benchmark": facts["benchmark"],
        "benchmark_ticker": facts["index_ticker"], "factsheet_as_of": sheet["as_of"].date(), "nav_column": nav_column,
        "nav_start": nav.index[0].date(), "nav_end": nav.index[-1].date(),
        "holdings_as_of": holdings_as_of.date() if holdings_as_of is not None else None,
        "holding_lines": len(holdings), "holding_weight_sum_pct": round(weight_sum, 2),
        "largest_line_pct": holdings["weight_pct"].max(), "flags": ";".join(flags),
    }
    series = pd.DataFrame({"nav": nav, "fund_tr": levels})
    used = [price_file, holding_file, sheet_file] + ([distribution_file] if distributions is not None else [])
    inputs = {str(path.relative_to(ROOT)): sha256(path) for path in used}
    return summary, performance, checks, actions, series, holdings, inputs


def run(inbox, output):
    output.mkdir(parents=True, exist_ok=False)
    for name in ("series", "holdings"):
        (output / name).mkdir()
    funds, rows, checks, actions, failures, inputs = [], [], [], [], [], {}
    folders = sorted(path for path in inbox.glob("*_*") if path.is_dir() and list(path.glob("Historical Prices*.xlsx")))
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
    parser.add_argument("--output", type=Path, default=ROOT / "data/etf_screening/processed" / f"vanguard_{stamp}")
    args = parser.parse_args()
    manifest = run(args.inbox, args.output)
    print(f"read {manifest['read']} of {manifest['folders']} folders, {manifest['failed']} failed -> {args.output}")


if __name__ == "__main__":
    main()
