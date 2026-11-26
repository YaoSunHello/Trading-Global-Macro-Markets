"""Append-only as-of evaluation, with explicit reconstructed prior-state initialization."""
import json

import pandas as pd

from .data import confirm_bars, prepare_versions
from .marketregime import classify, detect
from .performance_run import DIAGNOSTIC
from .run import _json_bytes, _write, sha256, verify_run
from .spec import DetectorSpec


def known_versions(frame, cutoff):
    return frame[pd.to_datetime(frame.ingested_at, utc=True) < pd.Timestamp(cutoff)].copy()


def continue_state(prior, current):
    """Replay the accepted prior scores; add only one assessment per new session."""
    if current.index[0] <= prior.index[-1]:
        raise ValueError("As-of continuation needs a new session, not another dwell tick on an old day")
    scores = pd.concat([prior, current], axis=0)
    ids = scores.active_input_identities.map(lambda s: json.dumps(
        {k: v for k, v in json.loads(s).items() if k.startswith("g_")}, sort_keys=True))
    new = ids.ne(ids.shift()) & scores.G.notna()
    native = scores.loc[new, "G"]
    scores["G_mean63"] = native.rolling(63, min_periods=63).mean().reindex(scores.index).ffill()
    return classify(scores).iloc[[-1]]


def prior_state(directory, accepted, calendar, cutoff, session):
    """Use one latest sealed assessment per prior session; unknown gaps reset state."""
    candidates = {}
    records = []
    for sealed in directory.parent.parent.glob("*/SEALED.json"):
        path = sealed.parent / "live_snapshot"
        if not (path / "summary.json").exists():
            continue
        summary = json.loads((path / "summary.json").read_text())
        date = pd.Timestamp(summary["assessment_session"])
        when = pd.Timestamp(summary["as_of_utc"])
        if accepted.index[-1] < date < session and when < cutoff:
            previous = candidates.get(date)
            if previous is None or when > previous[0]:
                candidates[date] = (when, sealed.parent)
    frames = [accepted]
    for date, (_, run) in sorted(candidates.items()):
        verify_run(run)
        frames.append(pd.read_parquet(run / "live_snapshot/assessment.parquet"))
        records.append({"session": str(date.date()), "run": str(run), "manifest_sha256": sha256(run / "manifest.json")})
    prior = pd.concat(frames) if len(frames) > 1 else accepted.copy()
    expected = calendar[(calendar >= accepted.index[0]) & (calendar < session)]
    gaps = expected.difference(prior.index)
    prior = prior.reindex(expected)
    prior["active_input_identities"] = prior.active_input_identities.fillna("{}")
    return prior, records, gaps


def save_live_snapshot(directory, cutoff):
    import exchange_calendars as xcals
    from macrodb import MacroDB
    from macrodb.providers.base import SeriesRequest
    from macrodb.providers.yahoo import BASE, YahooAdapter

    cutoff = pd.Timestamp(cutoff)
    if cutoff.tzinfo is None:
        raise ValueError("Explicit timezone required for as-of cutoff")
    cutoff = cutoff.tz_convert("UTC")
    initialization_time = pd.to_datetime(DIAGNOSTIC.name.split("-")[0], format="%Y%m%dT%H%M%SZ", utc=True)
    if cutoff < initialization_time:
        raise ValueError("Cutoff predates accepted initialization; this is not a historical live/PIT replay")
    full = xcals.get_calendar("XNYS", start="1950-01-01",
                              end=cutoff.tz_localize(None).normalize() + pd.Timedelta(days=20)).schedule
    date = full.index[full.index <= cutoff.tz_localize(None).normalize()][-1]
    schedule = full.loc[[date]].copy()
    schedule["open"] = cutoff
    schedule.attrs["age_calendar"] = full.index
    db = MacroDB(read_only=True)
    frames, exclusions = [], []
    try:
        calendars = db.con.execute(
            "SELECT * FROM ref_calendar WHERE calendar_id IN ('US_BANK','UK_BANK') ORDER BY 1,2").fetchdf()
        for requirement in DetectorSpec().inputs:
            if requirement.role != "detector" and requirement.series_id != "US.TBILL.3M.DISCOUNT":
                continue
            source = known_versions(db.get(requirement.series_id, provider=requirement.provider,
                                   vintage="all", quality="all", include_estimates=False), cutoff)
            if requirement.provider == "yahoo":
                source = source.sort_values("bronze_id").drop_duplicates("observation_date", keep="last")
                symbol = source.source_series_id.iloc[0]
                response = db.con.execute(
                    "SELECT response_id,fetched_at FROM prov_raw_response WHERE request_url=? AND fetched_at<? "
                    "ORDER BY fetched_at DESC,response_id DESC LIMIT 1",
                    [BASE + "/" + symbol, cutoff.tz_localize(None).to_pydatetime()]).fetchone()
                if response:
                    observations = YahooAdapter.parse(db.raw_response(response[0]),
                                    SeriesRequest("yahoo", symbol, ["close"], "D"))
                    proof = pd.DataFrame({"observation_date": pd.to_datetime([o.observation_date for o in observations]),
                                          "value": [o.value_num for o in observations]})
                    source["bar_verified_at"] = confirm_bars(source, proof, response[1])
                    source["verification_response_id"] = response[0]
            prepared, rejected = prepare_versions(source, requirement, full, calendars)
            prepared["first_seen_at"] = prepared.ingested_at
            timing = [prepared.usable_ts, prepared.first_seen_at]
            if "bar_verified_at" in prepared:
                timing.append(pd.to_datetime(prepared.bar_verified_at, utc=True))
            prepared["live_available_ts"] = pd.concat(timing, axis=1).max(axis=1)
            eligible = prepared.live_available_ts.lt(cutoff)
            exclusions.append(rejected)
            frames.append(prepared[eligible])
    finally:
        db.close()
    versions = pd.concat(frames, ignore_index=True)
    accepted = pd.read_parquet(DIAGNOSTIC / "labels.parquet")
    prior, prior_runs, gaps = prior_state(directory, accepted, full.index, cutoff, date)
    snapshot = detect(versions, schedule)
    current = snapshot["labels"]
    status = "ASOF_ASSESSMENT"
    if date <= accepted.index[-1]:
        status = "NO_NEW_SESSION_LAST_DATED_ONLY"
        current = accepted.iloc[[-1]]
    else:
        current = continue_state(prior, current)
    if not bool(current.valid.iloc[0]):
        status = "CURRENT_UNAVAILABLE"
    directory.mkdir(parents=True, exist_ok=False)
    versions.to_parquet(directory / "inputs.parquet", index=False)
    pd.concat(exclusions, ignore_index=True).to_parquet(directory / "input_exclusions.parquet", index=False)
    saved_schedule = schedule.copy()
    saved_schedule.attrs = {}
    saved_schedule.to_parquet(directory / "schedule.parquet")
    current.to_parquet(directory / "assessment.parquet")
    saved_prior = prior.copy()
    saved_prior.attrs = {}
    saved_prior.to_parquet(directory / "prior_scores.parquet")
    snapshot["aligned_features"].to_csv(directory / "freshness.csv", index=False)
    summary = {
        "status": status, "as_of_utc": cutoff.isoformat(), "assessment_session": str(date.date()),
        "regime": str(current.regime.iloc[0]),
        "stressed": bool(current.stressed.iloc[0]) if bool(current.valid.iloc[0]) else None,
        "G": float(current.G.iloc[0]), "I": float(current.I.iloc[0]), "S": float(current.S.iloc[0]),
        "last_valid_dated_regime": str(prior[prior.valid.eq(True)].regime.iloc[-1]),
        "last_valid_date": str(prior[prior.valid.eq(True)].index[-1].date()),
        "prior_state_initialization": "accepted historical scores; reconstructed/non-PIT pre-monitoring initialization",
        "prior_labels_sha256": sha256(DIAGNOSTIC / "labels.parquet"),
        "available_before_cutoff": bool(versions.live_available_ts.lt(cutoff).all()),
        "first_seen_before_cutoff": bool(versions.first_seen_at.lt(cutoff).all()),
        "source_lag_rule_retained": True,
        "not_a_before_open_trading_signal": True,
        "historical_initialization_not_pit": True,
        "G_mean63": float(current.G_mean63.iloc[0]),
        "prior_sealed_live_runs": prior_runs,
        "undefined_monitoring_gap_sessions": [str(d.date()) for d in gaps],
        "persistence_replay_policy": "one latest sealed prior assessment per session; missing sessions reset, never invented",
    }
    freshness = snapshot["aligned_features"]
    live_dates = pd.to_datetime(freshness.loc[freshness.input_status.eq("live"), "observation_date"]).dropna()
    summary["live_feature_observation_range"] = (
        f"{live_dates.min().date()} to {live_dates.max().date()}" if len(live_dates) else "unavailable")
    if bool(current.valid.iloc[0]):
        combined = pd.concat([prior.regime, current.regime])
        last_change = combined.ne(combined.shift())
        summary["persisted_state_start"] = str(combined.index[last_change][-1].date())
    _write(directory / "summary.json", _json_bytes(summary))
    return summary
