"""Read manually downloaded Invesco UK ETF files.

No daily NAV or index history has been found for Invesco, so fund-versus-index figures come only from
the factsheet (cumulative returns to the latest month-end, annualised here).
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

NUMBER = r"-?\d+(?:\.\d+)?"


def factsheet_text(path):
    return " ".join(" ".join(page.extract_text() or "" for page in PdfReader(path).pages).split())


def parse_factsheet(flat):
    def find(pattern):
        match = re.search(pattern, flat)
        return match.group(1).strip() if match else None

    as_of = pd.to_datetime(find(r"As of (\d{1,2} \w+ \d{4})"), format="%d %B %Y", errors="coerce")
    cumulative = re.search(rf"Cumulative performance as at (\d{{1,2}} \w+ \d{{4}}) \(%\) 1Y 3Y 5Y 10Y Fund inception "
                           rf"ETF ((?:{NUMBER} ){{4}}{NUMBER}) Index ((?:{NUMBER} ){{4}}{NUMBER})", flat)
    calendar = re.search(rf"Calendar year performance \(%\) ((?:20\d{{2}} ){{10}})ETF ((?:{NUMBER} ){{9}}{NUMBER}) "
                         rf"Index ((?:{NUMBER} ){{9}}{NUMBER})", flat)
    rolling = re.search(rf"Standardised rolling 12 month performance \(%\)(?: [\d.]+)+ ETF ((?:{NUMBER} ){{9}}{NUMBER}) "
                        rf"Index ((?:{NUMBER} ){{9}}{NUMBER})", flat)
    if pd.isna(as_of) or not cumulative:
        raise ValueError("Factsheet date or cumulative performance not found")
    floats = lambda text: [float(v) for v in text.split()]
    etf, index = floats(cumulative.group(2)), floats(cumulative.group(3))
    result = {
        "as_of": pd.to_datetime(cumulative.group(1), format="%d %B %Y"),
        "cumulative": [{"years": y, "fund_pct": etf[i], "benchmark_pct": index[i]} for i, y in enumerate((1, 3, 5, 10))],
        "calendar": ([{"year": int(y), "fund_pct": a, "benchmark_pct": b} for y, a, b in
                      zip(calendar.group(1).split(), floats(calendar.group(2)), floats(calendar.group(3)))]
                     if calendar else []),
        "rolling": ({"fund": floats(rolling.group(1)), "benchmark": floats(rolling.group(2))} if rolling else None),
        "facts": {
            "ter": find(r"Ongoing charge 1 (\d+\.\d+)% p\.a\."), "swap_fee": find(r"Swap fee 1 (\d+\.\d+)% p\.a\."),
            "launch_date": find(r"Share class launch date (\d{1,2} \w+ \d{4})"),
            "fund_size_millions": find(r"Fund size USD ([\d,]+\.?\d*)m"),
            "nav_per_share": find(r"NAV per share USD ([\d,]+\.?\d*)"),
            "method": find(r"Replication method (\w+)"), "umbrella": find(r"Umbrella fund (Invesco Markets(?: III)? plc)"),
            "income": find(r"Dividend treatment (\w+)"),
            "index_name": find(r"Currency hedged \w+ Index (.+?) Index currency"),
            "index_ticker": find(r"Index Bloomberg ticker (\S+)"), "isin": find(r"ISIN code (\S+)"),
        },
    }
    return result


def annualise(cumulative_pct, years):
    return ((1 + cumulative_pct / 100) ** (1 / years) - 1) * 100


def rolling_consistency(parsed, tolerance=0.001):
    """Compare compounding the newest k standardised 12-month returns with the published k-year cumulative."""
    rolling, rows = parsed["rolling"], []
    if rolling is None:
        return rows
    for record in parsed["cumulative"]:
        years = record["years"]
        for name in ("fund", "benchmark"):
            compounded = 1.0
            for value in rolling[name][:years]:
                compounded *= 1 + value / 100
            published = 1 + record[f"{name}_pct"] / 100
            rows.append({"years": years, "series": name, "compounded_pct": (compounded - 1) * 100,
                         "published_pct": record[f"{name}_pct"],
                         "consistent": bool(abs(compounded / published - 1) <= tolerance)})
    return rows


def read_weights(path):
    """Return (as-of date, frame) from an Invesco exposure or swap-basket export (weight as a fraction)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        raw = pd.read_excel(path, header=None, sheet_name=0)
    hits = raw.index[raw.apply(lambda row: row.astype(str).str.strip().eq("Weight").any(), axis=1)]
    if not len(hits):
        raise ValueError(f"{Path(path).name}: no 'Weight' header")
    table = raw.loc[hits[0] + 1:].copy()
    table.columns = [str(v).strip() for v in raw.loc[hits[0]]]
    note = next((str(v) for v in raw[0] if str(v).startswith("Data as of")), None)
    as_of = pd.to_datetime(note.removeprefix("Data as of ").strip(), format="%d/%m/%Y", errors="coerce") if note else None
    table["weight_pct"] = pd.to_numeric(table["Weight"], errors="coerce") * 100
    return as_of, table[table["weight_pct"].notna()].reset_index(drop=True)
