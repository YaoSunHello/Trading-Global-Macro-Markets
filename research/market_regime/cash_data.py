"""Central overnight quotes with explicit, conservative non-PIT release reconstruction."""
import numpy as np
import pandas as pd
from pandas.tseries.holiday import AbstractHolidayCalendar, GoodFriday, EasterMonday, Holiday
from pandas.tseries.offsets import CustomBusinessDay

SOURCES = {"GBP.CASH.SONIA": ("GBP", "SONIA"), "EUR.CASH.EONIA": ("EUR", "EONIA"),
           "EUR.CASH.ESTR": ("EUR", "ESTR")}


class TargetCalendar(AbstractHolidayCalendar):
    rules = [Holiday("New Year", month=1, day=1), GoodFriday, EasterMonday,
             Holiday("May Day", month=5, day=1), Holiday("Christmas", month=12, day=25),
             Holiday("Boxing Day", month=12, day=26)]


def cash_calendar(currency, start, end):
    if currency == "GBP":
        import exchange_calendars as xcals
        return xcals.get_calendar("XLON", start=start, end=end).sessions.tz_localize(None)
    if currency == "EUR":
        return pd.date_range(start, end, freq=CustomBusinessDay(calendar=TargetCalendar()))
    raise ValueError("Only approved GBP/EUR overnight cash calendars are supported")


def reconstruct_cash(frame, series_id, calendar):
    currency, phase = SOURCES[series_id]
    f = frame.copy()
    f["observation_date"] = pd.to_datetime(f.observation_date)
    f["original_availability_ts"] = pd.to_datetime(f.availability_ts, utc=True)
    f["original_ingested_at"] = pd.to_datetime(f.ingested_at, utc=True)
    f["original_pit_reliable"] = f.pit_reliable
    # SONIA's free public database is available one working day AFTER its next-day publication.
    lag = 2 if currency == "GBP" else 1
    offset = calendar.searchsorted(f.observation_date, side="right") + lag - 1
    business = f.observation_date.isin(calendar)
    f = f[business].copy()
    offset = offset[business.to_numpy()]
    if np.any(offset >= len(calendar)):
        raise ValueError("Cash release calendar must extend beyond the last observation")
    dates = calendar[offset]
    zone = "Europe/London" if currency == "GBP" else "Europe/Berlin"
    f["usable_ts"] = pd.DatetimeIndex(dates + pd.Timedelta(hours=12)).tz_localize(zone).tz_convert("UTC")
    genuine = f.original_pit_reliable.eq(True)
    f.loc[genuine, "usable_ts"] = pd.concat(
        [f.loc[genuine, "usable_ts"], f.loc[genuine, "original_availability_ts"]], axis=1).max(axis=1)
    f["rate_decimal"] = f.value.where(~f.dq_status.isin(["missing", "invalid"])) / 100
    f["cash_phase"], f["cash_currency"] = phase, currency
    f["availability_reconstructed"], f["pit_reliable"] = ~genuine, genuine
    f["availability_rule"] = f"observation + {lag} local cash business days, 12:00 {zone}; non-PIT"
    return f


def load_cash(as_of):
    from macrodb import MacroDB
    cutoff = pd.Timestamp(as_of)
    if cutoff.tzinfo is None:
        raise ValueError("Cash input cutoff requires a timezone")
    db = MacroDB(read_only=True)
    frames, calendars = {}, {}
    try:
        for series_id, (currency, _) in SOURCES.items():
            f = db.get(series_id, vintage="all", quality="all", include_estimates=False)
            f = f[pd.to_datetime(f.ingested_at, utc=True).lt(cutoff)].sort_values(
                ["observation_date", "bronze_id"]).drop_duplicates("observation_date", keep="last")
            if f.empty:
                raise ValueError(f"Missing centrally ingested local cash: {series_id}")
            start = pd.Timestamp(f.observation_date.min()).normalize()
            if currency in calendars:
                start = min(start, calendars[currency][0])
            end = cutoff.tz_localize(None).normalize() + pd.Timedelta(days=20)
            calendars[currency] = cash_calendar(currency, start, end)
            frames[series_id] = reconstruct_cash(f, series_id, calendars[currency])
    finally:
        db.close()
    events = {}
    for currency in ("GBP", "EUR"):
        events[currency] = pd.concat(
            [f for sid, f in frames.items() if SOURCES[sid][0] == currency], ignore_index=True)
        events[currency] = events[currency].sort_values(
            ["usable_ts", "observation_date", "bronze_id"]).drop_duplicates(
                ["usable_ts", "cash_phase"], keep="last").reset_index(drop=True)
        events[currency].attrs["age_calendar"] = calendars[currency]
    return events, frames, calendars


def ingest_cached_cash(directory):
    """Persist centrally fetched cache bytes; current-only FRED dates are not release clocks."""
    import hashlib
    import json
    from pathlib import Path
    from macrodb import MacroDB
    from macrodb.catalog import sync_all
    from macrodb.ingest import Ingester
    from macrodb.providers.base import FetchedPage, FetchResult
    from macrodb.providers.fred import FredAdapter
    from macrodb.providers.ecb import EcbAdapter
    from macrodb.reports import write_reports
    from macrodb.registry import ProviderRegistry
    from macrodb.silver import SilverBuilder
    root = Path(directory)
    records = json.loads((root / "fetch_outcomes.json").read_text())
    hashes = {}
    for provider, parent in (("fred", FredAdapter), ("ecb", EcbAdapter)):
        selected = {r["source"]: r for r in records if r["provider"] == provider}
        class Cached(parent):
            def fetch(self, req, since=None, until=None, selected=selected):
                row = selected[req.source_series_id]
                name = f"{row['provider']}_{req.source_series_id.replace('/', '_')}_00.raw"
                content = (root / name).read_bytes()
                hashes[name] = hashlib.sha256(content).hexdigest()
                observations = self.parse(content, req)
                if isinstance(observations, tuple):
                    observations = observations[0]
                    for observation in observations:
                        observation.realtime_start = observation.realtime_end = None
                return FetchResult(pages=[FetchedPage(row["page_urls"][0], row["page_params"][0],
                    200, content, row["page_types"][0], observations)])
        if provider == "fred":
            adapters = {provider: Cached(None, {})}
        else:
            adapters[provider] = Cached(None, {})
    db = MacroDB()
    try:
        registry = ProviderRegistry.from_yaml(db.settings.providers_yaml)
        sync_all(db.con, db.settings, registry)
        for provider, adapter in adapters.items():
            registry.register_instance(provider, adapter)
        result = Ingester(db.con, db.settings, registry).run(
            list(SOURCES), ["fred", "ecb"], "full", True, note="Frozen v1.3 local overnight cash cache")
        (root / "ingestion_outcomes.json").write_text(json.dumps(result, indent=2) + "\n")
        if result["errors"]:
            raise ValueError("Cash central import failed")
        silver = SilverBuilder(db.con).build(list(SOURCES))
        (root / "silver.json").write_text(json.dumps(silver, indent=2) + "\n")
        (root / "raw_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n")
        list(write_reports(db.con, root / "quality", list(SOURCES)))
        return result
    finally:
        db.close()
