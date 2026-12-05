"""Central data and explicit availability; no network access or Silver mutation."""
from dataclasses import dataclass
import hashlib
import json

import numpy as np
import pandas as pd

from .spec import DetectorSpec

NY = "America/New_York"


def frame_digest(frame):
    values = frame.copy()
    for column in values.select_dtypes("object"):
        values[column] = values[column].map(
            lambda x: json.dumps(list(x)) if isinstance(x, (list, np.ndarray)) else str(x))
    digest = hashlib.sha256("|".join(values.columns).encode())
    digest.update(pd.util.hash_pandas_object(values, index=False).to_numpy().tobytes())
    return digest.hexdigest()


def confirm_bars(source, proof, fetched_at):
    """A later archived response can confirm an unchanged append-only Bronze value."""
    proof = proof[["observation_date", "value"]].drop_duplicates()
    matching = source[["observation_date", "value"]].merge(
        proof, on=["observation_date", "value"], how="left", indicator=True,
        validate="many_to_one")["_merge"].eq("both")
    verified = pd.Series(pd.NaT, index=source.index, dtype="datetime64[ns, UTC]")
    verified.loc[matching.to_numpy()] = pd.to_datetime(fetched_at, utc=True)
    return pd.concat([verified, pd.to_datetime(source.ingested_at, utc=True)], axis=1).max(axis=1)


def rule_times(dates, rule, schedule):
    dates = pd.DatetimeIndex(pd.to_datetime(dates)).tz_localize(None).normalize()
    if rule == "yahoo_midnight":
        return (dates + pd.Timedelta(days=1)).tz_localize(NY).tz_convert("UTC")
    if rule == "brent_seven_days":
        return (dates + pd.Timedelta(days=7)).tz_localize(NY).tz_convert("UTC")
    if rule == "fred_next_session_18":
        positions = schedule.index.searchsorted(dates, side="right")
        if (positions >= len(schedule)).any():
            raise ValueError("Calendar must extend beyond the final observation")
        return (schedule.index.take(positions) + pd.Timedelta(hours=18)).tz_localize(NY).tz_convert("UTC")
    if rule == "vintage_only":
        return pd.DatetimeIndex([pd.NaT] * len(dates), tz="UTC")
    raise ValueError(f"No approved availability rule: {rule}")


def prepare_versions(source, requirement, schedule, source_calendars):
    """Keep provenance beside effective times; return accepted rows and rejection evidence."""
    f = source.copy().reset_index(drop=True)
    f["observation_date"] = pd.to_datetime(f.observation_date).dt.normalize()
    f["original_availability_ts"] = pd.to_datetime(f.availability_ts, utc=True)
    f["original_availability_basis"] = f.availability_basis
    f["original_pit_reliable"] = f.pit_reliable
    f["ingested_at"] = pd.to_datetime(f.ingested_at, utc=True)
    f["rule_id"] = requirement.rule
    f["max_stale"] = requirement.max_stale
    f["spec_version"] = "1.2"
    f["reconstructed"] = ~f.original_pit_reliable
    rule = pd.Series(rule_times(f.observation_date, requirement.rule, schedule), index=f.index)
    actual = f.original_availability_ts.copy()
    date_only = f.original_availability_basis.eq("vintage") & f.published_at.isna()
    if date_only.any():
        days = pd.to_datetime(f.loc[date_only, "realtime_start"]).dt.normalize()
        actual.loc[date_only] = (days + pd.Timedelta(days=1)).dt.tz_localize(NY).dt.tz_convert("UTC")
    f["usable_ts"] = rule
    reliable = f.original_pit_reliable
    f.loc[reliable, "usable_ts"] = pd.concat([actual, rule], axis=1).max(axis=1).loc[reliable]
    f["availability_basis"] = np.where(
        reliable, "PIT_with_conservative_floor", "reconstructed_" + requirement.rule)
    f["date_only_vintage"] = date_only
    f.loc[f.reconstructed, "pit_reliable"] = False
    f["exclusion_reason"] = ""
    nonpublication = pd.Series(False, index=f.index)
    if requirement.provider == "fred":
        holidays = source_calendars[
            source_calendars.calendar_id.isin(requirement.calendars) & ~source_calendars.is_business_day
        ].cal_date
        nonpublication = f.value.isna() & f.observation_date.isin(pd.to_datetime(holidays))
    if requirement.provider == "yahoo":
        equity_clock = requirement.series_id not in ("DXY.close", "HG.close", "GC.close")
        if equity_clock:
            f.loc[~f.observation_date.isin(schedule.index), "exclusion_reason"] = "non_XNYS_row"
        verified = pd.to_datetime(f.get("bar_verified_at", f.ingested_at), utc=True)
        close = pd.to_datetime(f.observation_date.map(schedule["close"]), utc=True)
        # Futures/FX source days can extend beyond the equity close.
        if not equity_clock:
            close = pd.Series(rule_times(f.observation_date, "yahoo_midnight", schedule), index=f.index)
        f.loc[verified < close, "exclusion_reason"] = "bar_not_final"
    f.loc[nonpublication, "exclusion_reason"] = "source_holiday_nonpublication"
    f.loc[f.usable_ts.isna(), "exclusion_reason"] = "no_approved_reconstruction"
    estimated = f.dq_flags.map(lambda flags: "ESTIMATED" in flags)
    f.loc[estimated, "exclusion_reason"] = "stored_estimate_excluded"
    f.loc[f.dq_status.isin(["missing", "invalid"]), "value"] = np.nan
    rejected = f.loc[f.exclusion_reason.ne(""), [
        "series_id", "observation_date", "bronze_id", "exclusion_reason", "value"]].copy()
    f = f[f.exclusion_reason.eq("")].drop(columns="exclusion_reason")
    if (f.loc[reliable.reindex(f.index), "usable_ts"] <
            f.loc[reliable.reindex(f.index), "original_availability_ts"]).any():
        raise AssertionError("A genuine PIT release was moved earlier")
    return f, rejected


def align_events(events, schedule, *, value_column="value"):
    """Strictly-before-open as-of join; an explicit missing update is not skipped."""
    base = pd.DataFrame({"date": schedule.index, "decision_ts": schedule["open"].to_numpy()})
    if events.empty:
        base[value_column] = np.nan
        base["input_status"] = "pre_inception"
        base["age_sessions"] = np.nan
        return base.set_index("date")
    e = events.sort_values(["usable_ts", "observation_date", "bronze_id"])
    aligned = pd.merge_asof(base, e, left_on="decision_ts", right_on="usable_ts",
                            direction="backward", allow_exact_matches=False)
    age = np.full(len(aligned), np.nan)
    known = aligned.usable_ts.notna()
    dates = aligned.loc[known, "usable_ts"].dt.tz_convert(NY).dt.tz_localize(None).dt.normalize()
    age_calendar = schedule.attrs.get("age_calendar", schedule.index)
    age[known] = age_calendar.searchsorted(aligned.loc[known, "date"]) - age_calendar.searchsorted(dates)
    aligned["age_sessions"] = age
    aligned["input_status"] = np.select(
        [~known, age > aligned.max_stale, aligned[value_column].isna()],
        ["pre_inception", "stale", "explicit_missing"], default="live")
    if "source_missing" in aligned:
        warm = known & aligned[value_column].isna() & aligned.source_missing.eq(False)
        aligned.loc[warm & aligned.input_status.ne("stale"), "input_status"] = "warm_up_or_zero_variance"
    aligned.loc[aligned.input_status.ne("live"), value_column] = np.nan
    return aligned.set_index("date")


@dataclass
class DataBundle:
    versions: pd.DataFrame
    schedule: pd.DataFrame
    calendar: pd.DataFrame
    exclusions: pd.DataFrame
    identities: dict
    finality: pd.DataFrame
    recession: pd.DataFrame


def load_data(spec=DetectorSpec(), *, start="2000-01-01", end=None):
    import exchange_calendars as xcals
    from macrodb import MacroDB
    from macrodb.providers.base import SeriesRequest
    from macrodb.providers.yahoo import BASE, YahooAdapter

    now = pd.Timestamp.now(tz="UTC")
    stop = min(pd.Timestamp(end).tz_localize("UTC") + pd.Timedelta(days=1), now) if end else now
    calendar = xcals.get_calendar("XNYS", start="1950-01-01",
                                 end=stop.tz_localize(None).normalize() + pd.Timedelta(days=20))
    full_schedule = calendar.schedule
    sessions = full_schedule[(full_schedule["close"] < stop) & (full_schedule.index >= pd.Timestamp(start))]
    sessions = sessions.copy()
    sessions.attrs["age_calendar"] = full_schedule.index
    if sessions.empty:
        raise ValueError("No completed XNYS sessions")
    db = MacroDB(read_only=True)
    frames, exclusions, identities, finality = [], [], {}, []
    try:
        sources = db.con.execute(
            "SELECT * FROM ref_calendar WHERE calendar_id IN ('US_BANK','UK_BANK') ORDER BY 1,2").fetchdf()
        identities["source_calendars"] = frame_digest(sources)
        for requirement in spec.inputs:
            source = db.get(requirement.series_id, provider=requirement.provider, vintage="all",
                            quality="all", include_estimates=False)
            if source.empty:
                if requirement.role == "detector":
                    raise ValueError(f"Missing central detector input {requirement.series_id}")
                continue
            identities[requirement.series_id] = frame_digest(source)
            if requirement.provider == "yahoo":
                source = source.sort_values("bronze_id").drop_duplicates("observation_date", keep="last")
                symbol = source.source_series_id.iloc[0]
                response = db.con.execute(
                    "SELECT response_id,fetched_at FROM prov_raw_response WHERE request_url=? "
                    "ORDER BY response_id DESC LIMIT 1", [f"{BASE}/{symbol}"]).fetchone()
                verified = pd.Series(pd.NaT, index=source.index, dtype="datetime64[ns, UTC]")
                if response:
                    obs = YahooAdapter.parse(db.raw_response(response[0]),
                                             SeriesRequest("yahoo", symbol, ["close"], "D"))
                    proof = pd.DataFrame({"observation_date": pd.to_datetime([o.observation_date for o in obs]),
                                          "value": [o.value_num for o in obs]})
                    verified = confirm_bars(source, proof, response[1])
                source = source.copy()
                source["bar_verified_at"] = pd.concat(
                    [verified, pd.to_datetime(source.ingested_at, utc=True)], axis=1).max(axis=1)
                source["verification_response_id"] = response[0] if response else None
                finality.append(source[["series_id", "observation_date", "bronze_id",
                                        "ingested_at", "bar_verified_at", "verification_response_id"]])
            prepared, rejected = prepare_versions(source, requirement, full_schedule, sources)
            frames.append(prepared)
            exclusions.append(rejected)
        recession = db.get("US.RECESSION.NBER", provider="fred", quality="all", include_estimates=False)
        identities["retrospective_recession_context"] = frame_digest(recession)
    finally:
        db.close()
    return DataBundle(pd.concat(frames, ignore_index=True), sessions, sources,
                      pd.concat(exclusions, ignore_index=True), identities,
                      pd.concat(finality, ignore_index=True), recession)
