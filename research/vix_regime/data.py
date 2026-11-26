"""Read the central database only; reconstruct availability explicitly, never in storage."""
import pandas as pd

from macrodb import MacroDB
from signal_backtest.inputs import InputPolicy, InputRequirement, PointInTimeInputs, Universe
from signal_backtest.market import MarketData, PriceConvention
from signal_backtest.provenance import frame_hash

CANDIDATES = ("XOP", "XAR", "XLV", "XLY", "XLP", "IEF")
FIELDS = ("open", "high", "low", "close", "adj_close", "volume")
NY = "America/New_York"


def load_data(start=None, end=None, *, reconstruct=False):
    if not reconstruct:
        raise ValueError("Explicit --reconstruct-market-availability is required; no historical vintage archive exists")
    import exchange_calendars as xcals
    db = MacroDB(read_only=True)
    frames, hashes, raw_signal = {}, {}, []
    try:
        for asset in (*CANDIDATES, "SPY"):
            parts = {}
            for field in FIELDS:
                source = db.get(f"{asset}.{field}", provider="yahoo", quality="all", include_estimates=False)
                if source.empty:
                    raise ValueError(f"Missing {asset}.{field}; ingest centrally with --full first")
                hashes[f"{asset}.{field}"] = frame_hash(source)
                parts[field] = source.set_index("observation_date").value.astype(float)
            frames[asset] = pd.DataFrame(parts).sort_index()
        for sid in ("VIX.close", "VIX3M.close"):
            source = db.get(sid, provider="yahoo", quality="all", include_estimates=False)
            if source.empty:
                raise ValueError(f"Missing {sid}; ingest centrally first")
            hashes[sid] = frame_hash(source)
            raw_signal.append(source)
    finally:
        db.close()
    first = max(f.index.min() for f in frames.values())
    last = min(f.index.max() for f in frames.values())
    first = max(first, pd.Timestamp(start)) if start else first
    last = min(last, pd.Timestamp(end)) if end else last
    if first >= last:
        raise ValueError("No common sample")
    calendar = xcals.get_calendar("XNYS", start=first - pd.Timedelta(days=14), end=last + pd.Timedelta(days=7))
    schedule = calendar.schedule
    # Exclude today's still-forming daily bars and all later sessions.
    schedule = schedule[schedule["close"] < pd.Timestamp.now(tz="UTC")]
    dates = schedule.index[(schedule.index >= first) & (schedule.index <= last)]
    if len(dates) < 3:
        raise ValueError("At least three completed common sessions required")
    clocks = schedule.loc[dates]
    bars = {}
    for asset, frame in frames.items():
        d = frame.reindex(dates).copy()
        if d.isna().any().any() or (d[["open", "high", "low", "close", "adj_close"]] <= 0).any().any():
            bad = d.index[d.isna().any(axis=1)].strftime("%Y-%m-%d").tolist()
            raise ValueError(f"Missing/invalid common-session prices for {asset}: {bad[:10]}; no interpolation")
        factor = d.adj_close / d.close
        d.loc[:, ["open", "high", "low", "close"]] = d[["open", "high", "low", "close"]].mul(factor, axis=0)
        d["volume"] /= factor
        d["open_ts"] = clocks.open.to_numpy()
        d.index = pd.DatetimeIndex(clocks.close, name="close_ts")
        bars[asset] = d.drop(columns="adj_close")
    versions = prepare_index_versions(pd.concat(raw_signal, ignore_index=True), schedule.index)
    convention = PriceConvention(
        basis="uniformly_adjusted_ohlc", corporate_actions="uniform_back_adjustment",
        dividends="embedded_in_all_adjusted_prices", reconstructed=True,
        availability_note="Restated Yahoo OHLC scaled by adj_close/close; adjusted units, not historical raw shares. "
                          "XNYS actual session clocks including early closes; VIX inputs usable next day only.")
    session_dates = tuple(schedule.index[schedule.index <= dates[-1]].strftime("%Y-%m-%d"))
    return versions, MarketData(bars, convention, hashes), session_dates


def prepare_index_versions(source, completed_session_dates):
    """Exclude non-session rows (including Yahoo holiday nulls), retaining actual session gaps."""
    versions = source[source.observation_date.isin(completed_session_dates)].copy()
    versions["original_available_at"] = versions.availability_ts
    obs_dates = pd.to_datetime(versions.observation_date)
    # Daily VIX final values can post after the equity close. Never consume same-day final values.
    versions["observation_date"] = (obs_dates.dt.tz_localize(NY) + pd.Timedelta(hours=16, minutes=30)).dt.tz_convert("UTC")
    versions["availability_ts"] = (obs_dates + pd.Timedelta(days=1)).dt.tz_localize(NY).dt.tz_convert("UTC")
    versions["availability_basis"] = "reconstructed_next_day_midnight"
    versions["pit_reliable"] = False
    versions["assumption"] = "Latest restated Yahoo VIX index history assumed usable next calendar midnight ET; not verified release clocks"
    # Bronze IDs and full-source hashes retain auditability; the signal needs only these columns.
    columns = ["series_id", "observation_date", "value", "availability_ts", "availability_basis", "pit_reliable",
               "bronze_id", "dq_status", "dq_flags", "ingested_at", "original_available_at", "assumption", "provider_id"]
    return versions[columns].reset_index(drop=True)


def pair_inputs(versions, candidate):
    return PointInTimeInputs(versions, [InputRequirement(s, "7d", "yahoo") for s in ("VIX.close", "VIX3M.close")],
                             InputPolicy(allow_reconstructed=True),
                             Universe([candidate, "SPY"], note="Fixed user-selected ETF/SPY rotation portfolio"))
