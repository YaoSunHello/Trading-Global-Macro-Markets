"""Read manually downloaded Vanguard UK professional-site fund files.

Vanguard publishes daily NAV and distributions but no daily index, so fund-versus-benchmark figures
come from the factsheet (net of expenses, to the latest month-end).
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import pandas as pd
from pypdf import PdfReader


def _frame(path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.read_excel(path, header=None, sheet_name=0)


def _date(text, fmt="%d %b %Y"):
    return pd.to_datetime(str(text).strip().replace("Sept", "Sep"), format=fmt, errors="coerce")


def _money(text):
    match = re.search(r"-?[\d,]+\.?\d*", str(text))
    return float(match.group(0).replace(",", "")) if match else None


def _table(raw, column, path):
    hits = raw.index[raw.apply(lambda row: row.astype(str).str.strip().eq(column).any(), axis=1)]
    if not len(hits):
        raise ValueError(f"{Path(path).name}: no '{column}' header")
    table = raw.loc[hits[0] + 1:].copy()
    table.columns = [str(value).strip() for value in raw.loc[hits[0]]]
    return raw.loc[:hits[0] - 1], table


def read_prices(path):
    """Return (NAV series in fund currency, currency symbol text). Market prices are ignored."""
    preamble, table = _table(_frame(path), "Date", path)
    nav_column = next(c for c in table.columns if c.startswith("NAV"))
    table["date"] = table["Date"].map(_date)
    table = table.dropna(subset=["date"])
    nav = pd.Series([_money(v) for v in table[nav_column]], index=pd.DatetimeIndex(table["date"])).dropna().sort_index()
    if nav.index.duplicated().any() or nav.empty or (nav <= 0).any():
        raise ValueError(f"{Path(path).name}: empty, duplicate or non-positive NAV")
    return nav, nav_column


def read_distributions(path):
    _, table = _table(_frame(path), "Type", path)
    table["date"] = table["Ex-dividend date"].map(_date)
    table = table.dropna(subset=["date"])
    amounts = pd.Series([_money(v) for v in table["Distribution amount (per unit)"]], index=pd.DatetimeIndex(table["date"]))
    return amounts.groupby(level=0).sum().sort_index(), sorted(set(table["Type"]))


def read_holdings(path):
    preamble, table = _table(_frame(path), "Holding name", path)
    as_of = next((_date(str(v).removeprefix("As at ")) for v in preamble[0] if str(v).startswith("As at ")), None)
    table["weight_pct"] = pd.to_numeric(table["% of market value"].astype(str).str.rstrip("%"), errors="coerce")
    table = table[table["weight_pct"].notna() & table["Holding name"].notna()]
    return as_of, table.reset_index(drop=True)


def read_factsheet(path):
    flat = " ".join(" ".join(page.extract_text() or "" for page in PdfReader(path).pages).split())

    def find(pattern):
        match = re.search(pattern, flat)
        return match.group(1).strip() if match else None

    as_of = _date(find(r"Factsheet \| (\d{1,2} \w+ \d{4})"), "%d %B %Y")
    values = r"((?:(?:-?\d+\.\d+%|—) ){8})"
    block = re.search(rf"Fund \(Net of expenses\) {values}Benchmark {values}", flat)
    if as_of is pd.NaT or not block:
        raise ValueError("Factsheet date or performance table not found")
    number = lambda v: None if v == "—" else float(v.rstrip("%"))
    fund, index = [number(v) for v in block.group(1).split()], [number(v) for v in block.group(2).split()]
    published = [{"as_of": as_of, "years": years, "fund_pct": fund[i], "benchmark_pct": index[i]}
                 for years, i in ((1, 3), (3, 4), (5, 5), (10, 6)) if fund[i] is not None and index[i] is not None]
    title = find(r"Vanguard® (.+?) - An exchange-traded fund")
    return {
        "as_of": as_of, "published": published,
        "facts": {"title": title, "ter": find(r"Ongoing Charges Figure† (\d+\.\d+)%"),
                  "inception": find(r"Inception date: (\d{1,2} \w+ \d{4})"),
                  "fund_assets_millions": find(r"Total assets \(million\) \$([\d,]+)"),
                  "share_class_assets_millions": find(r"Share class assets \(million\) \$([\d,]+)"),
                  "index_ticker": find(r"SRRI‡ Index ticker .*? \d (\S+) UCITS"),
                  "benchmark": find(r"Benchmark — (.+?) Annualised"),
                  "income": "Distributing" if title and "Distributing" in title else
                            ("Accumulating" if title and "Accumulating" in title else None),
                  "stocks": find(r"Number of stocks ([\d,]+)")},
    }
