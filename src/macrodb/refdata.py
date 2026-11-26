"""Load instrument reference attributes (classification, membership, symbols) into the long-format
ref_instrument_attribute table. New reference data = new attribute_id rows + a parser; no new table shape."""
from __future__ import annotations

import re
from pathlib import Path

ATTRIBUTES = [
    ("gics_sector", "GICS", "GICS sector", "text"),
    ("gics_sub_industry", "GICS", "GICS sub-industry (source gives sector and sub-industry only)", "text"),
    ("index_membership", "INDEX", "Index the instrument belongs to (snapshot, not point-in-time history)", "text"),
    ("symbol_yahoo", "SYMBOL", "Yahoo Finance symbol where it differs from instrument_id", "text"),
]


def parse_members_md(path: Path) -> tuple[str, list[dict]]:
    """Parse the 'S&P 500 members by GICS sector and sub-industry' Markdown extract."""
    p = Path(path)
    m = re.search(r"(\d{4}-\d{2}-\d{2})", p.name)
    if not m:
        raise ValueError(f"cannot read the as-of date from file name {p.name} (expected YYYY-MM-DD)")
    sector = sub = None
    rows: list[dict] = []
    for line in p.read_text().splitlines():
        if line.startswith("## "):
            sector, sub = line[3:].strip(), None
        elif line.startswith("### "):
            sub = re.sub(r"\s*\(\d+\)\s*$", "", line[4:].strip())
        elif line.startswith("|") and sector and sub:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 2 and cells[0] not in ("Ticker", "---") and not set(cells[0]) <= set("-:"):
                rows.append({"ticker": cells[0], "company": cells[1], "sector": sector, "sub_industry": sub})
    if len({r["ticker"] for r in rows}) != len(rows):
        raise ValueError("duplicate tickers in members file")
    return m.group(1), rows


def load_members(con, path: Path, source: str = "wikipedia_sp500_md", index_id: str = "SP500") -> dict:
    """Idempotent: re-loading the same snapshot changes nothing; a new as_of_date adds a new snapshot."""
    as_of, rows = parse_members_md(path)
    for aid, scheme, desc, vt in ATTRIBUTES:
        if con.execute("SELECT 1 FROM ref_attribute WHERE attribute_id=?", [aid]).fetchone() is None:
            con.execute("INSERT INTO ref_attribute VALUES (?,?,?,?)", [aid, scheme, desc, vt])
    n_new_instr = n_attr = 0
    for r in rows:
        t = r["ticker"]
        if con.execute("SELECT 1 FROM ref_instrument WHERE instrument_id=?", [t]).fetchone() is None:
            con.execute("INSERT INTO ref_instrument (instrument_id, name, asset_class, currency) VALUES (?,?,?,?)",
                        [t, r["company"], "equity", "USD"])
            n_new_instr += 1
        facts = {"gics_sector": r["sector"], "gics_sub_industry": r["sub_industry"], "index_membership": index_id}
        if "." in t:
            facts["symbol_yahoo"] = t.replace(".", "-")
        for aid, val in facts.items():
            cur = con.execute("SELECT 1 FROM ref_instrument_attribute WHERE instrument_id=? AND attribute_id=? "
                              "AND as_of_date=? AND source=?", [t, aid, as_of, source]).fetchone()
            if cur is None:
                con.execute("INSERT INTO ref_instrument_attribute (instrument_id, attribute_id, as_of_date, source, value) "
                            "VALUES (?,?,?,?,?)", [t, aid, as_of, source, val])
                n_attr += 1
    return {"as_of": as_of, "securities": len(rows), "new_instruments": n_new_instr, "new_attributes": n_attr}


# ------------------------------------------------------------------------------------------------ calendars
CALENDARS = {          # calendar_id -> (description, factory(years) -> {date: name})
    "US_BANK": "US federal / Federal Reserve bank holidays",
    "UK_BANK": "UK bank holidays (England and Wales)",
    "EU_TARGET": "ECB TARGET2 settlement holidays",
    "US_NYSE": "NYSE trading holidays",
}


def _holiday_map(calendar_id: str, years) -> dict:
    import holidays
    if calendar_id == "US_BANK":
        return dict(holidays.US(years=years))
    if calendar_id == "UK_BANK":
        return dict(holidays.UK(years=years, subdiv="ENG"))
    if calendar_id == "EU_TARGET":
        return dict(holidays.financial_holidays("ECB", years=years))
    if calendar_id == "US_NYSE":
        return dict(holidays.financial_holidays("NYSE", years=years))
    raise KeyError(calendar_id)


def load_calendars(con, start_year: int = 1990, end_year: int = 2030, calendars=None) -> dict:
    """Idempotent: rebuilds the given calendars for the year range from the installed `holidays` package."""
    import holidays
    import pandas as pd
    source = f"python-holidays {holidays.__version__}"
    days = pd.date_range(f"{start_year}-01-01", f"{end_year}-12-31", freq="D")
    out = {}
    for cid in (calendars or CALENDARS):
        hol = _holiday_map(cid, range(start_year, end_year + 1))
        df = pd.DataFrame({"calendar_id": cid, "cal_date": days.date})
        df["is_weekend"] = days.dayofweek >= 5
        df["holiday_name"] = df.cal_date.map(hol)
        df["is_business_day"] = ~df.is_weekend & df.holiday_name.isna()
        df["source"] = source
        con.execute("DELETE FROM ref_calendar WHERE calendar_id=? AND cal_date BETWEEN ? AND ?",
                    [cid, days[0].date(), days[-1].date()])
        con.execute("INSERT INTO ref_calendar SELECT calendar_id, cal_date, is_business_day, is_weekend, holiday_name, source FROM df")
        out[cid] = int(df.is_business_day.sum())
    return out
