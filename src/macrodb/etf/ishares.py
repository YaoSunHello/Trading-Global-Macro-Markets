"""Read manually downloaded iShares fund files.

Inputs are untrusted issuer exports. The ``*_fund.xls`` file is SpreadsheetML XML (not a binary
workbook) and is read with regular expressions, so no XML entities are expanded.
"""
from __future__ import annotations

import csv
import html
import io
import re
from pathlib import Path

import pandas as pd

SHEETS_REQUIRED = ("Key Facts", "Historical NAVs", "Growth of Hypothetical 10,000", "Performance Returns")


def parse_date(text, fmt="%d/%b/%Y"):
    """Parse an iShares date; the export spells September as ``Sept``. Return None if not a date."""
    try:
        value = pd.to_datetime(str(text).strip().replace("Sept", "Sep"), format=fmt)
    except (ValueError, TypeError):
        return None
    return None if pd.isna(value) else value


def parse_number(text):
    try:
        return float(str(text).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


def read_sheets(path):
    """Return {sheet name: [[cell text, ...], ...]}. Empty cells are omitted by the export."""
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    parts = re.split(r'<ss:Worksheet ss:Name="([^"]*)"', text)
    sheets = {}
    for name, body in zip(parts[1::2], parts[2::2]):
        sheets[name] = [
            [html.unescape(cell).strip() for cell in re.findall(r"<ss:Data[^>]*>(.*?)</ss:Data>", row, re.S)]
            for row in re.findall(r"<ss:Row.*?</ss:Row>", body, re.S)
        ]
    missing = [name for name in SHEETS_REQUIRED if name not in sheets]
    if missing:
        raise ValueError(f"{Path(path).name}: missing sheets {missing}")
    return sheets


def _series(rows, column, fmt):
    values = {}
    for row in rows:
        if len(row) <= column:
            continue
        date, number = parse_date(row[0], fmt), parse_number(row[column])
        if date is None or number is None:
            continue
        if date in values and values[date] != number:
            raise ValueError(f"Conflicting values for {date.date()}")
        values[date] = number
    return pd.Series(values, dtype=float).sort_index()


def _facts(sheets):
    facts = {}
    for name in ("Key Facts", "Portfolio Characteristics"):
        for row in sheets.get(name, []):
            if len(row) >= 2:
                as_of = row[2].removeprefix("as of ").strip() if len(row) > 2 else None
                facts[row[0]] = {"value": row[1], "as_of": as_of}
    return facts


def published_annualised(rows):
    """Parse 'Annualised' blocks into records of as_of, years, fund_pct, benchmark_pct."""
    records, section, as_of, labels, fund = [], None, None, [], None
    for row in rows:
        if not row:
            continue
        head = row[0]
        if head in ("Discrete", "Annualised", "Cumulative", "Calendar Year"):
            section = head
        if "as of" in row:
            as_of = parse_date(row[row.index("as of") + 1]) if row.index("as of") + 1 < len(row) else None
        elif re.fullmatch(r"\d+y|\d+m|YTD", head):
            labels = row
        elif head.startswith("Total Return"):
            fund = row[1:]
        elif head.startswith("Benchmark") and fund is not None:
            if section == "Annualised" and as_of is not None:
                for label, f, b in zip(labels, fund, row[1:]):
                    match = re.fullmatch(r"(\d+)y", label)
                    if match and parse_number(f) is not None and parse_number(b) is not None:
                        records.append({"as_of": as_of, "years": int(match.group(1)),
                                        "fund_pct": parse_number(f), "benchmark_pct": parse_number(b)})
            fund = None
    return records


def read_fund_file(path):
    """Return facts, NAV series, growth series (fund, benchmark) and published annualised returns."""
    sheets = read_sheets(path)
    nav = _series(sheets["Historical NAVs"], 1, "%d/%b/%Y")
    growth = sheets["Growth of Hypothetical 10,000"]
    header = next((row for row in growth if len(row) >= 3 and parse_date(row[0], "%a, %d %b %Y") is None), None)
    if header is None or nav.empty:
        raise ValueError(f"{Path(path).name}: no NAV history or no fund/benchmark growth columns")
    return {
        "facts": _facts(sheets),
        "nav": nav,
        "fund": _series(growth, 1, "%a, %d %b %Y"),
        "benchmark": _series(growth, 2, "%a, %d %b %Y"),
        "benchmark_name": header[-1],
        "published": published_annualised(sheets["Performance Returns"]),
    }


def read_holdings(path):
    """Return (as-of date, holdings frame). Rows without a numeric weight (footers) are dropped."""
    lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    start = next((i for i, line in enumerate(lines) if "Weight (%)" in line), None)
    if start is None:
        raise ValueError(f"{Path(path).name}: no 'Weight (%)' header")
    as_of = None
    for row in csv.reader(lines[:start]):
        if len(row) > 1 and row[0].startswith("Fund Holdings as of"):
            as_of = parse_date(row[1])
    frame = pd.read_csv(io.StringIO("\n".join(lines[start:])), thousands=",", dtype={"Ticker": str, "Issuer Ticker": str})
    frame["Weight (%)"] = pd.to_numeric(frame["Weight (%)"], errors="coerce")
    return as_of, frame[frame["Weight (%)"].notna()].reset_index(drop=True)
