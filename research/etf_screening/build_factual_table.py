"""Combine the five issuer reader outputs into one factual table. Descriptive only: no scores, ranks or picks.

    PYTHONPATH=src:. python3 -m research.etf_screening.build_factual_table
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from research.etf_screening.common import sha256
from research.etf_screening.universe import load_universe

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data/etf_screening/processed"
CHECKLIST = ROOT / "research/etf_screening/docs/DOWNLOAD_CHECKLIST.md"
SEGMENTS = ROOT / "config/etf_screening/segments.yaml"
PROFILE = ROOT / "config/etf_screening/research_universe_v1.yaml"
AS_OF = pd.Timestamp("2026-11-30")
ISSUERS = {"ishares": "iShares", "ssga": "State Street", "dws": "Xtrackers", "vanguard": "Vanguard", "invesco": "Invesco"}
FEE_TYPE = {"iShares": "TER", "State Street": "TER", "Xtrackers": "all-in fee", "Vanguard": "OCF", "Invesco": "ongoing charge"}
CURRENCY = {"US$": "USD", "$": "USD", "£": "GBP", "€": "EUR"}
SKIPPED = {"SPXS": "swap basket", "MXWO": "fund supplement"}


def read_checklist(path=CHECKLIST):
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 6 and re.fullmatch(r"\[[x~ ]\]", cells[0]) and re.fullmatch(r"[A-Z]{2}[A-Z0-9]{10}", cells[2]):
            rows.append({"ticker": cells[1], "isin": cells[2], "name": cells[3], "segment": cells[4]})
    return pd.DataFrame(rows)


def parse_date(text):
    text = str(text).strip().replace("Sept", "Sep")
    for fmt in ("%d/%b/%Y", "%d-%b-%Y", "%d %B %Y", "%d %b %Y", "%d/%m/%Y"):
        try:
            return pd.to_datetime(text, format=fmt)
        except ValueError:
            continue
    return pd.NaT


def assets_millions(text):
    """Return (millions, currency) from the forms the issuers use, or (None, None)."""
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return None, None
    text = str(text).strip()
    match = re.fullmatch(r"([A-Z]{3}) ([\d,]+(?:\.\d+)?)", text)            # iShares: USD 8,444,352,357
    if match:
        return float(match.group(2).replace(",", "")) / 1e6, match.group(1)
    match = re.fullmatch(r"([\d.,]+) ([BM]) ([A-Z]{3})", text)               # DWS: 23.26 B GBP
    if match:
        return float(match.group(1).replace(",", "")) * (1000 if match.group(2) == "B" else 1), match.group(3)
    match = re.fullmatch(r"(US\$|\$|£|€)?([\d,]+(?:\.\d+)?)", text)           # State Street/Vanguard/Invesco: millions
    if match:
        return float(match.group(2).replace(",", "")), CURRENCY.get(match.group(1))
    return None, None


def normalise_income(text):
    text = str(text)
    if re.search(r"Accumulat|Capitaliz", text, re.I):
        return "Accumulating"
    return "Distributing" if re.search(r"Distribut", text, re.I) else None


def structure(text):
    return "Synthetic" if re.search(r"Synthetic|Swap", str(text), re.I) else "Physical"


def latest_run(issuer):
    runs = sorted(PROCESSED.glob(f"{issuer}_*"))
    if not runs:
        raise FileNotFoundError(f"no {issuer} run in {PROCESSED}")
    manifest = json.loads((runs[-1] / "manifest.json").read_text())
    if manifest["failed"] or manifest["read"] != manifest["folders"]:
        raise ValueError(f"{runs[-1].name}: {manifest['failed']} failed folders")
    return runs[-1]


def tidy(funds, issuer):
    """Map one issuer's reader columns onto the common schema."""
    out = pd.DataFrame({"isin": funds["isin"]})
    out["issuer"] = ISSUERS[issuer]
    out["issuing_company"] = funds["issuing_company"]
    out["fee_pct"] = funds["ter_pct"]
    out["fee_type"] = FEE_TYPE[ISSUERS[issuer]]
    out["swap_fee_pct"] = funds["swap_fee_pct"] if "swap_fee_pct" in funds else None
    out["income"] = funds["income"].map(normalise_income)
    if issuer == "ishares":
        text = funds["structure"].astype(str) + " " + funds["method"].astype(str)
        reported = funds["method"]
    elif issuer == "vanguard":  # factsheet and product page: "Investment method Physical" for both funds
        text, reported = pd.Series("Physical", index=funds.index), pd.Series("Physical index", index=funds.index)
    else:
        text = reported = funds["method"]
    out["structure"] = text.map(structure)
    out["replication_reported"] = reported
    out["benchmark"] = funds["benchmark"]
    out["benchmark_ticker"] = funds["benchmark_ticker"] if "benchmark_ticker" in funds else None
    out["launch_date"] = funds["launch_date"].map(parse_date)
    column = {"ishares": "fund_net_assets", "ssga": "fund_assets_millions", "dws": "fund_assets",
              "vanguard": "fund_assets_millions", "invesco": "fund_size_millions"}[issuer]
    sized = funds[column].map(assets_millions)
    out["fund_assets_m"] = sized.map(lambda pair: pair[0])
    currency = sized.map(lambda pair: pair[1])
    if issuer == "vanguard":
        currency = "USD"
    if issuer == "invesco":
        currency = "USD"
    out["assets_currency"] = currency
    out["nav_start"] = pd.to_datetime(funds["nav_start"]) if "nav_start" in funds else pd.NaT
    holdings_date = {"ishares": "holdings_as_of", "ssga": "holdings_as_of", "dws": "holdings_as_of_label",
                     "vanguard": "holdings_as_of", "invesco": "exposure_as_of"}[issuer]
    out["holdings_as_of"] = pd.to_datetime(funds[holdings_date], errors="coerce")
    lines = {"invesco": "exposure_lines"}.get(issuer, "holding_lines")
    out["holding_lines"] = funds[lines]
    out["largest_line_pct"] = funds["largest_line_pct"]
    out["holdings_weight_sum_pct"] = funds["holding_weight_sum_pct"] if "holding_weight_sum_pct" in funds else None
    out["holdings_kind"] = funds["holdings_kind"] if "holdings_kind" in funds else "fund_holdings"
    out["reader_flags"] = funds["flags"].fillna("")
    return out


def tracking_columns(tracking):
    """One row per ISIN with TD and TE by window."""
    tracking = tracking[tracking["status"].fillna("ok") == "ok"]
    rows = {}
    for isin, group in tracking.groupby("isin"):
        by_years = group.set_index("years")
        row = {"isin": isin, "td_basis": group["basis"].iloc[0]}
        for years in (1, 3, 5):
            row[f"td_{years}y_bp"] = by_years["td_bp"].get(years)
        anchor = by_years.loc[3] if 3 in by_years.index else by_years.iloc[0]
        row["td_window_end"] = pd.to_datetime(anchor["end"])
        for name, years, column in (("te_3y_monthly_bp", 3, "te_monthly_bp"), ("te_3y_weekly_bp", 3, "te_weekly_bp"),
                                    ("te_3y_daily_bp", 3, "te_daily_bp"), ("te_5y_monthly_bp", 5, "te_monthly_bp")):
            row[name] = by_years[column].get(years)
        rows[isin] = row
    return pd.DataFrame(rows.values())


def data_gaps(row):
    gaps = []
    if row["td_basis"] != "calculated":
        gaps.append("no daily index history: TD is issuer-reported and TE is blank")
    if pd.isna(row["nav_start"]):
        gaps.append("no daily NAV history")
    if row["ticker"] in SKIPPED:
        gaps.append(f"{SKIPPED[row['ticker']]} not collected")
    if not row["holding_lines"]:
        gaps.append("no holdings file")
    return "; ".join(gaps)


def build(processed=PROCESSED):
    universe = load_universe()
    universe = universe[universe["status"] == "collected"]      # candidates have no files yet
    checklist = universe.rename(columns={"segment_id": "segment"})[["ticker", "isin", "name", "segment", "role"]]
    parts, tracking, inputs = [], [], {}
    for issuer in ISSUERS:
        run = latest_run(issuer)
        parts.append(tidy(pd.read_csv(run / "funds.csv"), issuer))
        frame = pd.read_csv(run / "tracking.csv")
        if "basis" not in frame:  # the iShares runner calculates from daily series and does not label the basis
            frame["basis"] = "calculated"
        tracking.append(frame)
        inputs[run.name] = {name: sha256(run / name) for name in ("funds.csv", "tracking.csv", "manifest.json")}
    table = pd.concat(parts, ignore_index=True)
    if table["isin"].duplicated().any() or set(table["isin"]) != set(checklist["isin"]):
        raise ValueError(f"readers cover {len(set(table['isin']))} ISINs; checklist has {len(checklist)}. "
                         f"In etfs.yaml but not read (wrong or missing files in the inbox folder): {sorted(set(checklist['isin']) - set(table['isin']))}. "
                         f"Read but not in etfs.yaml: {sorted(set(table['isin']) - set(checklist['isin']))}")
    table = checklist.merge(table, on="isin", how="left")
    table = table.merge(tracking_columns(pd.concat(tracking, ignore_index=True)), on="isin", how="left")
    table["age_years"] = ((AS_OF - table["launch_date"]).dt.days / 365.25).round(1)
    config = yaml.safe_load(SEGMENTS.read_text())["segments"]
    groups = {s["segment_id"]: s["peer_group"] for s in config}
    classes = {s["segment_id"]: s["asset_class"] for s in config}
    unknown = set(table["segment"]) - set(groups)
    if unknown:
        raise ValueError(f"segments missing from {SEGMENTS.name}: {sorted(unknown)}")
    minimum = yaml.safe_load(PROFILE.read_text())["score"]["peer_minimum"]
    table["peer_group"] = table["segment"].map(groups)
    table["asset_class"] = table["segment"].map(classes)
    table["peers_in_segment"] = table.groupby("segment")["isin"].transform("count")
    table["peers_in_group"] = table.groupby("peer_group")["isin"].transform("count")
    table["group_meets_minimum"] = table["peers_in_group"] >= minimum
    table["data_gaps"] = table.apply(data_gaps, axis=1)
    order = ["ticker", "isin", "name", "segment", "role", "asset_class", "peers_in_segment", "peer_group", "peers_in_group", "group_meets_minimum", "issuer", "issuing_company", "income", "structure",
             "replication_reported", "fee_pct", "fee_type", "swap_fee_pct", "fund_assets_m", "assets_currency", "launch_date",
             "age_years", "benchmark", "benchmark_ticker", "td_basis", "td_window_end", "td_1y_bp", "td_3y_bp", "td_5y_bp",
             "te_3y_monthly_bp", "te_3y_weekly_bp", "te_3y_daily_bp", "te_5y_monthly_bp", "nav_start", "holdings_as_of",
             "holding_lines", "largest_line_pct", "holdings_weight_sum_pct", "holdings_kind", "reader_flags", "data_gaps"]
    return table[order].sort_values(["segment", "ticker"]).reset_index(drop=True), inputs


NOTES = [
    ("Purpose", "Descriptive facts for the 51 downloaded ETFs. No scores, ranks, gates or selections. Not investment advice."),
    ("Status", "Exploratory and unvalidated. Readers reconcile to issuer-published returns, but no value here is approved research."),
    ("As-of dates", "Fund sizes, holdings and returns are as of different dates (mostly 31 Oct to 30 Nov 2026). See td_window_end and holdings_as_of."),
    ("Sign convention", "td_*_bp is annualised fund return minus annualised benchmark return, in basis points a year. Positive means the fund beat its index."),
    ("td_basis", "calculated: from daily NAV and daily index history (iShares, Xtrackers). issuer_reported: from issuer tables to the latest month-end (State Street, Vanguard, Invesco). Treat issuer_reported as lower confidence; tracking error is blank for these."),
    ("Index return basis", "Indices differ (net, gross, net of tax). A fund-minus-index gap is not comparable across funds until the return basis is verified."),
    ("Tracking error", "Sample standard deviation of periodic return differences, annualised. Monthly, weekly and daily can differ a lot, especially for bond funds. Complete 3-year and 5-year windows only. Days with a fund-index gap above 5% are excluded as data faults (listed in each issuer run)."),
    ("Fee", "fee_type differs by issuer (TER, OCF, all-in fee, ongoing charge); synthetic funds also carry a swap fee. Not like-for-like."),
    ("Fund size", "fund_assets_m is in millions of assets_currency, not converted. Dates differ; Xtrackers pages show GBP."),
    ("asset_class", "From the draft segments. Each asset class has its own evaluation profile in config/etf_screening/research_universe_v1.yaml (evaluation_standards); thresholds are blank until calibrated."),
    ("role", "primary or comparison, from config/etf_screening/etfs.yaml."),
    ("peers_in_segment", "Funds in this download within the same draft segment."),
    ("peer_group", "Proposed coarser peer group (config/etf_screening/segments.yaml). Merges never mix hedging, factor methodology, duration or credit. Unapproved."),
    ("peers_in_group", "Funds in this download within the same peer group. group_meets_minimum is true at or above the draft percentile minimum of 10; below it the methodology uses absolute anchors, which are not yet defined."),
    ("Holdings", "Holdings dates, depth and weight totals differ. Xtrackers swap fund holdings are the substitute basket; Invesco files are index exposure."),
    ("Not collected", "SPXS swap basket and MXWO fund supplement; daily NAV for the three Invesco funds; several umbrella prospectuses and annual reports (see the download checklist)."),
    ("Not included", "Securities lending, spreads, premium/discount, liquidity, counterparty and collateral data."),
]


def write(table, inputs, output):
    output.mkdir(parents=True, exist_ok=False)
    table.to_csv(output / "factual_table.csv", index=False, float_format="%.4f", date_format="%Y-%m-%d")
    with pd.ExcelWriter(output / "factual_table.xlsx", engine="openpyxl", datetime_format="yyyy-mm-dd") as book:
        table.to_excel(book, sheet_name="funds", index=False)
        pd.DataFrame(NOTES, columns=["topic", "note"]).to_excel(book, sheet_name="notes", index=False)
        sheet = book.sheets["funds"]
        sheet.freeze_panes = "C2"
        for column in sheet.columns:
            width = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column[:60])
            sheet.column_dimensions[column[0].column_letter].width = min(max(width + 2, 8), 46)
        notes = book.sheets["notes"]
        notes.column_dimensions["A"].width, notes.column_dimensions["B"].width = 22, 120
    manifest = {"built_at": datetime.now(timezone.utc).isoformat(), "status": "exploratory_not_validated",
                "funds": len(table), "input_runs": inputs, "etfs_yaml_sha256": sha256(ROOT / "config/etf_screening/etfs.yaml"), "segments_sha256": sha256(SEGMENTS), "profile_sha256": sha256(PROFILE),
                "code_sha256": sha256(Path(__file__))}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    parser.add_argument("--output", type=Path, default=PROCESSED / f"factual_table_{stamp}")
    args = parser.parse_args()
    table, inputs = build()
    write(table, inputs, args.output)
    print(f"{len(table)} funds -> {args.output}")


if __name__ == "__main__":
    main()
