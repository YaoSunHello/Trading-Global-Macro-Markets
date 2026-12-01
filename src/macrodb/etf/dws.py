"""Read manually downloaded DWS Xtrackers files (history, constituents, KIID text, product page print)."""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import pandas as pd
from pypdf import PdfReader


def _workbook(path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sheets = pd.read_excel(path, header=None, sheet_name=None)
    name = next(iter(sheets))
    return name, sheets[name]


def pdf_text(path):
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def read_history(path, isin):
    """Return NAV, index level, currency and any footnote about a benchmark change."""
    _, raw = _workbook(path)
    first = raw[0].astype(str).str.strip()
    header = first.index[first.eq("Date")]
    if not len(header):
        raise ValueError(f"{Path(path).name}: no 'Date' header")
    preamble = raw.loc[:header[0] - 1]
    if not preamble.astype(str).apply(lambda column: column.str.strip().eq(isin)).any().any():
        raise ValueError(f"{Path(path).name}: ISIN {isin} not in file header")
    names = [str(value).strip().rstrip("*").strip() for value in raw.loc[header[0]]]
    if "NAV" not in names or "Index Level" not in names:
        raise ValueError(f"{Path(path).name}: columns are {names}")
    body = raw.loc[header[0] + 1:]
    dates = pd.to_datetime(body[0], format="%d.%m.%Y", errors="coerce")
    body, dates = body[dates.notna()], dates[dates.notna()]
    if dates.duplicated().any() or not len(dates):
        raise ValueError(f"{Path(path).name}: empty or duplicate dates")

    def column(name):
        values = pd.to_numeric(body[names.index(name)], errors="coerce")
        return pd.Series(values.to_numpy(float), index=pd.DatetimeIndex(dates)).dropna().sort_index()

    currency = raw[first.eq("Currency")]
    notes = [str(value) for value in preamble.to_numpy().ravel()
             if re.search(r"chang\w+ .{0,40}benchmark", str(value), re.I)]
    return {"nav": column("NAV"), "index": column("Index Level"),
            "currency": str(currency.iloc[0, 1]).strip() if len(currency) else None,
            "benchmark_change_note": " ".join(notes[0].split()) if notes else None}


def read_constituents(path):
    """Return (sheet date label, frame with 'weight_pct'). For swap funds this is the substitute basket."""
    label, raw = _workbook(path)
    header = raw.index[raw.apply(lambda row: row.astype(str).str.strip().eq("Weighting").any(), axis=1)]
    if not len(header):
        raise ValueError(f"{Path(path).name}: no 'Weighting' header")
    table = raw.loc[header[0] + 1:].copy()
    table.columns = [str(value).strip() for value in raw.loc[header[0]]]
    table = table.loc[:, [c for c in table.columns if c != "nan"]]
    table["weight_pct"] = pd.to_numeric(table["Weighting"], errors="coerce") * 100
    return label, table[table["weight_pct"].notna() & table["ISIN"].notna()].reset_index(drop=True)


def parse_product_page(text):
    """Key facts and published returns from the saved product page text."""
    flat = " ".join(text.split())

    def find(pattern):
        match = re.search(pattern, flat)
        return match.group(1).strip() if match else None

    facts = {
        "ter": find(r"Fund all-in fee \(TER\) = (\d+\.\d+)%"),
        "income": find(r"(?:Distribution policy|Income treatment) (Capitalizing|Distributing)"),
        "share_class_currency": find(r"Share class currency ([A-Z]{3})"),
        "launch_date": find(r"Share class launch date (\d{2}/\d{2}/\d{4})"),
        "method": find(r"Investment methodology (.+?) (?:Portfolio structure|Securities)"),
        "fund_assets": find(r"AUM of fund As of \d{2}/\d{2}/\d{4} ([\d.,]+ [BM] [A-Z]{3})"),
    }
    percents = r"((?:-?\d+\.\d+% ){2,})"
    return {"facts": facts, **_published_returns(flat)}


def _published_returns(flat):
    """Annualised (1/3/5/10y) and calendar-year returns. '--' means not published.

    The page's rolling "Discrete" table is deliberately not used: on the XDWD print of 2026-12-01 its
    figures did not match the periods it was labelled with.
    """
    blocks = [(m.group(1), [None if v == "--" else float(v.rstrip("%")) for v in m.group(2).split()], m.start(), m.end())
              for m in re.finditer(r"(Total return|Benchmark) \([A-Z]{3}\) ((?:(?:-?\d+\.\d+%|--) ){2,})", flat + " ")]

    def following(i, size):
        """Benchmark block printed directly after block i, if any."""
        if i + 1 < len(blocks) and blocks[i + 1][0] == "Benchmark" and len(blocks[i + 1][1]) == size \
                and blocks[i + 1][2] - blocks[i][3] <= 1:
            return blocks[i + 1][1]
        return [None] * size

    annualised, calendar = [], []
    dated = re.search(r"(?:Annualised|Cumulative) Source: DWS (\d{2}/\d{2}/\d{4})", flat)
    first = next((i for i, b in enumerate(blocks) if b[0] == "Total return" and len(b[1]) == 7), None)
    if first is not None and dated and "1Y 2Y 3Y 4Y 5Y 10Y Since launch" in flat:
        as_of = pd.to_datetime(dated.group(1), format="%d/%m/%Y")
        fund, index = blocks[first][1], following(first, 7)
        for position, years in ((0, 1), (2, 3), (4, 5), (5, 10)):
            if fund[position] is not None:
                annualised.append({"as_of": as_of, "years": years, "fund_pct": fund[position],
                                   "benchmark_pct": index[position]})
        labels = re.search(r"Since launch ((?:20\d{2}\b ?){10})", flat)
        year = next((i for i, b in enumerate(blocks) if i > first and b[0] == "Total return" and len(b[1]) == 10), None)
        if labels and year is not None:
            for label, f, b in zip(labels.group(1).split(), blocks[year][1], following(year, 10)):
                if f is not None:
                    calendar.append({"year": int(label), "fund_pct": f, "benchmark_pct": b})
    return {"annualised": annualised, "calendar": calendar}


def parse_kiid(text):
    flat = " ".join(text.split())
    umbrella = re.search(r"a sub-fund of (Xtrackers[^.]*?)\. The management", flat)
    index = re.search(r"performance(?:, before fees and expenses,)? of the (.{5,90}?) \(index\)", flat)
    return {"umbrella": umbrella.group(1) if umbrella else None, "index_name": index.group(1) if index else None}
