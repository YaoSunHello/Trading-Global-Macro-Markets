"""Read manually downloaded State Street SPDR fund files (navhist, holdings, factsheet, distributions).

State Street supplies no daily index history: fund-versus-index figures exist only in the factsheet.
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

FACT_LABELS = {
    "ISIN": "isin", "Index Ticker": "index_ticker", "Inception Date": "inception_date",
    "Share Class Currency": "share_class_currency", "TER": "ter", "Income Treatment": "income",
    "Replication Method": "method", "Domicile": "domicile", "Fund Umbrella": "umbrella",
    "Share Class Assets (millions)": "share_class_assets_millions",
    "Total Fund Assets (millions)": "fund_assets_millions",
}


def _workbook(path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # the exports carry no default style
        return pd.read_excel(path, header=None, sheet_name=0)


def _table(raw, first_column, path):
    """Return (preamble, table) split at the row containing ``first_column``."""
    hits = raw.index[raw.apply(lambda row: row.astype(str).str.strip().eq(first_column).any(), axis=1)]
    if not len(hits):
        raise ValueError(f"{Path(path).name}: no '{first_column}' header")
    table = raw.loc[hits[0] + 1:].copy()
    table.columns = [str(value).strip() for value in raw.loc[hits[0]]]
    return raw.loc[:hits[0] - 1], table


def _check_isin(preamble, isin, path):
    if not preamble.astype(str).apply(lambda column: column.str.strip().eq(isin)).any().any():
        raise ValueError(f"{Path(path).name}: ISIN {isin} not in file header")


def read_nav(path, isin):
    """Return (NAV series, shares-outstanding series, currency). NAV is NOT split-adjusted."""
    preamble, table = _table(_workbook(path), "Date", path)
    _check_isin(preamble, isin, path)
    table["date"] = pd.to_datetime(table["Date"], format="%d-%b-%Y", errors="coerce")
    table = table.dropna(subset=["date"]).set_index("date").sort_index()
    if table.index.duplicated().any() or table.empty:
        raise ValueError(f"{Path(path).name}: empty or duplicate NAV dates")
    currency = preamble[preamble[0].astype(str).str.startswith("NAV Currency")][1]
    nav = pd.to_numeric(table["NAV"], errors="raise").astype(float)
    if (nav <= 0).any():
        raise ValueError(f"{Path(path).name}: non-positive NAV")
    shares = pd.to_numeric(table["Shares Outstanding"], errors="coerce")
    return nav, shares, str(currency.iloc[0]).strip() if len(currency) else None


def read_holdings(path, isin):
    preamble, table = _table(_workbook(path), "ISIN", path)
    _check_isin(preamble, isin, path)
    as_of = preamble[preamble[0].astype(str).str.startswith("Holdings As Of")][1]
    table["Percent of Fund"] = pd.to_numeric(table["Percent of Fund"], errors="coerce")
    table = table[table["Percent of Fund"].notna() & table["Security Name"].notna()]
    date = pd.to_datetime(as_of.iloc[0], format="%d-%b-%Y") if len(as_of) else None
    return date, table.reset_index(drop=True)


def read_distributions(path, isin):
    """Return (per-share distributions indexed by ex-date, currency) for one ISIN."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        table = pd.read_excel(path, sheet_name=0)
    rows = table[table["ISIN"] == isin]
    if rows.empty:
        raise ValueError(f"{Path(path).name}: no distributions for {isin}")
    dates = pd.to_datetime(rows["EX-DATE"], format="%d/%m/%Y")
    amounts = pd.to_numeric(rows["DISTRIBUTION"], errors="raise")
    currencies = set(rows["CURRENCY"])
    if len(currencies) != 1:
        raise ValueError(f"{Path(path).name}: mixed distribution currencies")
    return pd.Series(amounts.to_numpy(), index=dates).groupby(level=0).sum(), currencies.pop()


def parse_factsheet(text):
    """Parse factsheet text into facts, the as-of date and annualised fund-net and index returns."""
    facts = {}
    for label, key in FACT_LABELS.items():
        match = re.search(rf"^{re.escape(label)} +(.+)$", text, re.M)
        if match:
            facts[key] = match.group(1).strip()
    match = re.search(r"Index Name\s+(.+?)\s+Index Ticker", text, re.S)
    if match:
        facts["index_name"] = " ".join(match.group(1).split())
    block = re.search(r"Index +Fund Gross +Difference +Fund Net +Difference\s+Annualised Returns \(%\)(.*?)Cumulative Performance",
                      text, re.S)
    if not block:
        raise ValueError("Factsheet has no annualised performance table")
    header = text[max(0, block.start() - 600):block.start()]
    dates = re.findall(r"\b(\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4})\b",
                       header)
    if not dates:
        raise ValueError("Factsheet performance date not found")
    as_of = max(pd.to_datetime(date, format="%d %B %Y") for date in dates)
    number = r"(-?\d+\.\d+|-)"
    published = []
    for row in re.finditer(rf"(\d+) +Year\s+{number}\s+{number}\s+{number}\s+{number}\s+{number}", block.group(1)):
        years, index, _, _, net, _ = row.groups()
        if index != "-" and net != "-":
            published.append({"as_of": as_of, "years": int(years), "fund_pct": float(net),
                              "benchmark_pct": float(index)})
    if not published:
        raise ValueError("Factsheet annualised table could not be parsed")
    return {"facts": facts, "as_of": as_of, "published": published}


def read_factsheet(path):
    return parse_factsheet("\n".join(page.extract_text() or "" for page in PdfReader(path).pages))
