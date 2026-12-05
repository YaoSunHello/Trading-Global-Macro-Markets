"""Explicit native-close timing and USD valuations; central reads only after approval gates."""
import numpy as np
import pandas as pd

from .performance_spec import FUNDED, PerformanceSpec


def utc(values):
    return pd.to_datetime(values, utc=True).astype("datetime64[ns, UTC]")


def risk_free_events(versions):
    """At a bulk vintage release use the latest native quote, including explicit nulls."""
    from .marketregime import native_events
    events = native_events(versions, "risk_free", ("US.TBILL.3M.DISCOUNT",), context=True)
    if events.empty:
        return pd.DataFrame({"usable_ts": pd.Series(dtype="datetime64[ns, UTC]"),
                             "discount_decimal": pd.Series(dtype=float)})
    events = events.sort_values(["usable_ts", "observation_date", "bronze_id"]).drop_duplicates(
        "usable_ts", keep="last")
    result = events[["usable_ts", "value"]].rename(columns={"value": "discount_decimal"})
    result["discount_decimal"] /= 100
    return result.reset_index(drop=True)


def usd_levels(prices, instrument, fx=None):
    """Prices must include every expected native close, including explicit missing rows."""
    instrument.validate()
    f = prices.copy()
    f["close_ts"] = utc(f.close_ts)
    f = f.sort_values("close_ts").reset_index(drop=True)
    if f.close_ts.isna().any() or f.close_ts.duplicated().any():
        raise ValueError("Native close timestamps must be unique and known")
    if pd.to_datetime(f.observation_date).duplicated().any():
        raise ValueError("One native daily bar per observation date required")
    if (pd.to_datetime(f.observation_date) < pd.Timestamp(instrument.listing_start)).any():
        raise ValueError(f"{instrument.instrument_id}: data predates verified listing; no automatic history splicing")
    f["local_level"] = f.level.where(f.level > 0) / instrument.quote_scale
    ratio = f.local_level / f.local_level.shift()
    if instrument.return_kind.startswith("fund_") and (
            ratio.between(98, 102) | ratio.between(1 / 102, 1 / 98)).any():
        raise ValueError("Possible 100x quote-unit jump; review units, never auto-correct history")
    f["fx_status"] = "live"
    if instrument.return_basis == "own_currency":
        f["usd_per_local"], f["fx_quote_ts"] = np.nan, pd.NaT
        f["fx_status"] = "own_currency_no_fx"
    elif instrument.currency == "USD":
        f["usd_per_local"] = 1.
        f["fx_quote_ts"] = f.close_ts
    else:
        if fx is None or fx.empty:
            f["usd_per_local"], f["fx_quote_ts"], f["fx_status"] = np.nan, pd.NaT, "missing_fx"
        else:
            if not instrument.fx_series_id or instrument.fx_direction not in ("usd_per_local", "local_per_usd"):
                raise ValueError("Provided FX quotes require an explicit identity and direction")
            q = fx.copy()
            q["quote_ts"] = utc(q.quote_ts)
            q = q.sort_values("quote_ts")
            if q.quote_ts.duplicated().any():
                raise ValueError("Ambiguous FX endpoint quotes")
            q["fx_value"] = q.value.where(q.value > 0)
            f = pd.merge_asof(f, q[["quote_ts", "fx_value"]], left_on="close_ts", right_on="quote_ts",
                              direction="backward", tolerance=pd.Timedelta(seconds=instrument.fx_max_age_seconds))
            f["usd_per_local"] = (f.fx_value if instrument.fx_direction == "usd_per_local" else 1 / f.fx_value)
            f["fx_quote_ts"] = f.quote_ts
            same_date = (f.fx_quote_ts.dt.tz_convert(instrument.timezone or "UTC").dt.date ==
                         f.close_ts.dt.tz_convert(instrument.timezone or "UTC").dt.date)
            f.loc[~same_date, "usd_per_local"] = np.nan
            f.loc[f.usd_per_local.isna(), "fx_status"] = "missing_or_stale_fx"
    f["fx_gap_hours"] = (utc(f.fx_quote_ts) - f.close_ts).dt.total_seconds() / 3600
    f["usd_level"] = f.local_level * f.usd_per_local
    f["measurement_level"] = f.local_level if instrument.return_basis == "own_currency" else f.usd_level
    return f


def native_returns(prices, instrument, fx=None):
    f = usd_levels(prices, instrument, fx)
    if instrument.return_kind == "fund_distributions":
        if "distribution" not in f:
            raise ValueError("Explicit ex-date distributions, including verified zero days, required")
        if f.distribution.dropna().lt(0).any():
            raise ValueError("Negative distribution; tax/fees require an explicit return convention")
        local_gross = (f.local_level + f.distribution / instrument.distribution_scale) / f.local_level.shift()
        gross = local_gross if instrument.return_basis == "own_currency" else (
            local_gross * f.usd_per_local / f.usd_per_local.shift())
    else:
        gross = f.measurement_level / f.measurement_level.shift()
    out = f.copy()
    out["start_ts"], out["end_ts"] = f.close_ts.shift(), f.close_ts
    out["start_date"] = pd.to_datetime(f.observation_date).shift()
    out["end_date"] = pd.to_datetime(f.observation_date)
    out["calendar_days"] = (out.end_date - out.start_date).dt.days
    out["history_is_backfilled"] = (
        out.start_date < pd.Timestamp(instrument.live_history_start)
        if instrument.live_history_start else False)
    out["raw_return"] = (gross - 1).where(np.isfinite(gross) & (gross > 0))
    out["native_ordinal"] = np.arange(len(out))
    native_missing = f.local_level.isna() | f.local_level.shift().isna()
    fx_missing = (f.usd_per_local.isna() | f.usd_per_local.shift().isna()
                  if instrument.return_basis == "usd" else pd.Series(False, index=f.index))
    final = f.get("bar_status", pd.Series("final", index=f.index))
    not_final = final.eq("native_close_not_final") | final.shift().eq("native_close_not_final")
    out["return_status"] = np.select(
        [not_final, native_missing, fx_missing, out.raw_return.isna()],
        ["native_close_not_final", "native_bar_missing", "fx_missing", "missing_cashflow_or_invalid_return"],
        default="live")
    out["raw_return"] = out.raw_return.where(out.return_status.eq("live"))
    return out.iloc[1:].reset_index(drop=True)


def attach_labels(intervals, labels, schedule, spec=PerformanceSpec()):
    """For US closes: L(t) owns close(t)->close(t+1), never the return ending on t."""
    f = intervals.copy().sort_values("start_ts")
    l = labels.copy()
    l["label_date"] = l.index
    l["execution_ts"] = utc(schedule["close"].shift(-spec.extra_execution_sessions))
    l["label_decision_ts"] = utc(schedule["open"])
    state = l.regime.astype(str)
    stress = l.stressed.astype("string").fillna("undefined")
    l["regime_episode"] = state.ne(state.shift()).fillna(True).cumsum()
    joint = state + ":" + stress
    l["joint_episode"] = joint.ne(joint.shift()).fillna(True).cumsum()
    l["stress_episode"] = stress.ne(stress.shift()).fillna(True).cumsum()
    keep = ["label_date", "execution_ts", "label_decision_ts", "regime", "stressed", "valid",
            "regime_episode", "joint_episode", "stress_episode"]
    if "reduced" in l:
        keep.append("reduced")
    out = pd.merge_asof(f, l[keep].dropna(subset="execution_ts").sort_values("execution_ts"),
                        left_on="start_ts", right_on="execution_ts", direction="backward",
                        allow_exact_matches=True)
    out["label_valid"] = out.valid.eq(True) & out.regime.ne("UNDEFINED")
    if (out.loc[out.label_valid, "label_decision_ts"] >= out.loc[out.label_valid, "start_ts"]).any():
        raise ValueError("Label was not available before the return interval")
    return out


def bill_returns(intervals, events, age_calendar, spec=PerformanceSpec()):
    base = intervals[["start_ts", "end_ts", "calendar_days"]].copy()
    base["_order"] = np.arange(len(base))
    base = base.sort_values("start_ts")
    if events.empty:
        return pd.DataFrame({"risk_free": np.nan, "rf_status": "missing", "rf_age_sessions": np.nan,
                             "rf_usable_ts": pd.NaT}, index=intervals.index)
    e = events[["usable_ts", "discount_decimal"]].copy()
    e["usable_ts"] = utc(e.usable_ts)
    if e.usable_ts.duplicated().any():
        raise ValueError("Risk-free release events must have one effective value per timestamp")
    f = pd.merge_asof(base, e.sort_values("usable_ts"), left_on="start_ts", right_on="usable_ts",
                      direction="backward", allow_exact_matches=False)
    known = f.usable_ts.notna()
    age = np.full(len(f), np.nan)
    for_dates = lambda x: x.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    calendar = pd.DatetimeIndex(age_calendar)
    age[known] = calendar.searchsorted(for_dates(f.loc[known, "start_ts"])) - calendar.searchsorted(
        for_dates(f.loc[known, "usable_ts"]))
    d = f.discount_decimal
    annual = 365 * d / (360 - 91 * d).where((360 - 91 * d) > 0)
    f["rf_status"] = np.select(
        [~known, age > spec.rf_max_stale, annual.isna()], ["missing", "stale", "invalid_or_missing"],
        default="live")
    f["risk_free"] = (annual * f.calendar_days / 365).where(f.rf_status.eq("live"))
    f["rf_age_sessions"] = age
    result = f.sort_values("_order")[["risk_free", "rf_status", "rf_age_sessions", "usable_ts"]]
    result.index = intervals.index
    return result.rename(columns={"usable_ts": "rf_usable_ts"})


def benchmark_returns(intervals, levels):
    q = levels[["close_ts", "usd_level"]].copy()
    q["close_ts"] = utc(q.close_ts)
    if q.close_ts.duplicated().any():
        raise ValueError("Ambiguous benchmark close")
    lookup = q.set_index("close_ts").usd_level
    start = intervals.start_ts.map(lookup)
    end = intervals.end_ts.map(lookup)
    return end / start - 1


def overnight_returns(intervals, events, age_calendar, *, day_count, spec=PerformanceSpec()):
    base = intervals[["start_ts", "calendar_days"]].copy()
    base["_order"] = np.arange(len(base))
    if events.empty:
        return pd.DataFrame({"risk_free": np.nan, "rf_status": "missing", "rf_age_sessions": np.nan,
                             "rf_usable_ts": pd.NaT}, index=intervals.index)
    by = ["cash_phase"] if "cash_phase" in events else []
    e = events[["usable_ts", "rate_decimal", "observation_date", *by]].copy()
    e["usable_ts"] = utc(e.usable_ts)
    if e.duplicated(["usable_ts", *by]).any():
        raise ValueError("Overnight cash events need one effective quote per release clock")
    if by:
        phases = set(e.cash_phase)
        base["cash_phase"] = (np.where(base.start_ts.dt.year >= 2022, "ESTR", "EONIA")
                              if phases == {"EONIA", "ESTR"} else next(iter(phases)))
    f = pd.merge_asof(base.sort_values("start_ts"), e.sort_values("usable_ts"),
                      left_on="start_ts", right_on="usable_ts", direction="backward",
                      allow_exact_matches=False, by=by or None)
    calendar = pd.DatetimeIndex(events.attrs.get("age_calendar", age_calendar)).tz_localize(None).normalize()
    start = f.start_ts.dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize()
    observation = pd.to_datetime(f.observation_date)
    age = calendar.searchsorted(start) - calendar.searchsorted(observation)
    f["rf_status"] = np.select(
        [f.usable_ts.isna(), age > spec.rf_max_stale, ~np.isfinite(f.rate_decimal)],
        ["missing", "stale", "invalid_or_missing"], default="live")
    f["risk_free"] = (f.rate_decimal * f.calendar_days / day_count).where(f.rf_status.eq("live"))
    f["rf_age_sessions"] = np.where(f.usable_ts.notna(), age, np.nan)
    result = f.sort_values("_order")[["risk_free", "rf_status", "rf_age_sessions", "usable_ts"]]
    result.index = intervals.index
    result = result.rename(columns={"usable_ts": "rf_usable_ts"})
    if by and phases == {"EONIA", "ESTR"}:
        boundary = pd.Timestamp("2022-01-01")
        start = pd.to_datetime(intervals.get("start_date", intervals.start_ts.dt.tz_localize(None).dt.normalize()))
        end = start + pd.to_timedelta(intervals.calendar_days, unit="D")
        crossing = (start < boundary) & (end > boundary)
        if crossing.any():
            alternate = overnight_returns(intervals.loc[crossing], events[events.cash_phase.eq("ESTR")],
                                           age_calendar, day_count=day_count, spec=spec)
            before = (boundary - start[crossing]).dt.days / intervals.loc[crossing, "calendar_days"]
            result.loc[crossing, "risk_free"] = (
                result.loc[crossing, "risk_free"] * before + alternate.risk_free * (1 - before))
            result.loc[crossing, "rf_status"] = np.where(
                result.loc[crossing, "risk_free"].notna(), "live", "transition_cash_missing")
            result.loc[crossing, "rf_usable_ts"] = pd.concat(
                [result.loc[crossing, "rf_usable_ts"], alternate.rf_usable_ts], axis=1).max(axis=1)
            result.loc[crossing, "rf_age_sessions"] = pd.concat(
                [result.loc[crossing, "rf_age_sessions"], alternate.rf_age_sessions], axis=1).max(axis=1)
    return result


def prepare_panel(prices, instrument, labels, schedule, rf_events, age_calendar, benchmark_levels,
                  *, fx=None, spec=PerformanceSpec()):
    f = attach_labels(native_returns(prices, instrument, fx), labels, schedule, spec)
    if instrument.return_basis == "own_currency" and instrument.return_kind in FUNDED:
        f = f.join(overnight_returns(f, rf_events, age_calendar, day_count=instrument.cash_day_count, spec=spec))
    elif instrument.return_basis == "own_currency":
        f = f.join(pd.DataFrame({"risk_free": np.nan, "rf_status": "not_applicable",
                                "rf_age_sessions": np.nan, "rf_usable_ts": pd.NaT}, index=f.index))
    else:
        f = f.join(bill_returns(f, rf_events, age_calendar, spec))
    if instrument.return_kind in FUNDED:
        f["excess_return"] = f.raw_return - f.risk_free
    elif instrument.return_kind == "index_excess_return":
        f["excess_return"] = f.raw_return
    else:
        f["excess_return"] = np.nan
    f["benchmark_return"] = (np.nan if instrument.return_basis == "own_currency"
                             else benchmark_returns(f, benchmark_levels))
    f["benchmark_excess"] = f.benchmark_return - f.risk_free
    f["benchmark_status"] = np.where(f.benchmark_excess.notna(), "exact_interval", "unmatched_or_missing_rf")
    f["instrument_id"], f["comparison_group"] = instrument.instrument_id, instrument.comparison_group
    f["risk_adjusted_eligible"] = instrument.risk_adjusted
    return f


def load_central_inputs(instruments, benchmark, *, end, as_of=None):
    """Read approved identities only; unavailable history stays explicitly missing."""
    import exchange_calendars as xcals
    from macrodb import MacroDB
    from macrodb.providers.base import SeriesRequest
    from macrodb.providers.yahoo import BASE, YahooAdapter
    from .data import confirm_bars

    db = MacroDB(read_only=True)
    cutoff = pd.Timestamp(as_of) if as_of is not None else pd.Timestamp.now(tz="UTC")
    if cutoff.tzinfo is None:
        raise ValueError("Explicit timezone required for central as-of reads")
    cutoff = cutoff.tz_convert("UTC")
    prices, fx, provenance = {}, {}, {}
    def central_get(series_id, **kwargs):
        try:
            f = db.get(series_id, end=end, vintage="all", quality="all", include_estimates=False, **kwargs)
            known = utc(f.ingested_at).lt(cutoff) & (
                ~f.pit_reliable | utc(f.availability_ts).lt(cutoff))
            return f[known].sort_values(["observation_date", "bronze_id"]).drop_duplicates(
                "observation_date", keep="last").reset_index(drop=True)
        except KeyError as error:
            if "unknown series" not in str(error):
                raise
            return pd.DataFrame()
    def verified_closes(f):
        verified = utc(f.ingested_at)
        if f.provider_id.nunique() != 1:
            raise ValueError("Ambiguous source")
        if f.provider_id.iloc[0] == "yahoo":
            symbol, field = f.source_series_id.iloc[0], f.field_id.iloc[0]
            response = db.con.execute(
                "SELECT response_id,fetched_at FROM prov_raw_response WHERE request_url=? AND fetched_at<? "
                "ORDER BY fetched_at DESC,response_id DESC LIMIT 1",
                [BASE + "/" + symbol, cutoff.tz_localize(None).to_pydatetime()]).fetchone()
            if response:
                obs = YahooAdapter.parse(db.raw_response(response[0]), SeriesRequest("yahoo", symbol, [field], "D"))
                proof = pd.DataFrame({"observation_date": pd.to_datetime([o.observation_date for o in obs]),
                                      "value": [o.value_num for o in obs]})
                verified = confirm_bars(f, proof, response[1])
        return verified
    try:
        for instrument in (*instruments, benchmark):
            f = central_get(instrument.price_series_id, provider=instrument.provider or None)
            cal = xcals.get_calendar(instrument.calendar, start=instrument.listing_start, end=end)
            s = cal.schedule.loc[instrument.listing_start:end]
            close = s["close"]
            if instrument.valuation_time:
                close = pd.Series(pd.to_datetime(s.index.astype(str) + " " + instrument.valuation_time).tz_localize(
                    instrument.timezone).tz_convert("UTC"), index=s.index)
            grid = pd.DataFrame({"observation_date": s.index, "close_ts": close.to_numpy()})
            if f.empty:
                native = grid.assign(level=np.nan, bar_status="missing")
                if instrument.return_kind == "fund_distributions":
                    native["distribution"] = np.nan
                prices[instrument.instrument_id] = native
                provenance[instrument.instrument_id] = pd.DataFrame({
                    "series_id": [instrument.price_series_id], "status": ["unavailable"],
                    "reason": ["No centrally stored approved history; no simulated or proxy substitution"]})
                continue
            if f.provider_id.nunique() != 1:
                raise ValueError("Ambiguous source")
            f["observation_date"] = pd.to_datetime(f.observation_date)
            before_listing = f.observation_date < pd.Timestamp(instrument.listing_start)
            if before_listing.any():
                provenance[instrument.instrument_id + "_excluded_prelisting"] = f[before_listing].assign(
                    exclusion_reason="before_verified_trading_line_start_no_splicing")
                f = f[~before_listing].reset_index(drop=True)
            verified = verified_closes(f)
            f["verified_at"] = verified
            f["close_ts"] = f.observation_date.map(close)
            f["bar_status"] = np.where(f.verified_at.ge(f.close_ts), "final", "native_close_not_final")
            f["level"] = f.value.where(~f.dq_status.isin(["missing", "invalid"]) &
                                        f.verified_at.ge(f.close_ts))
            native = grid.merge(
                f.drop(columns="close_ts"), on="observation_date", how="left", validate="one_to_one")
            if instrument.return_kind == "fund_distributions":
                d = central_get(instrument.distribution_series_id)
                if d.empty:
                    native["distribution"] = np.nan
                else:
                    d["observation_date"] = pd.to_datetime(d.observation_date)
                    d["value"] = d.value.where(~d.dq_status.isin(["missing", "invalid"]))
                    d = d.rename(columns={c: "distribution" if c == "value" else "distribution_" + c
                                          for c in d.columns if c != "observation_date"})
                    native = native.merge(d, on="observation_date", how="left", validate="one_to_one")
            prices[instrument.instrument_id] = native
            provenance[instrument.instrument_id] = f
            if instrument.currency != "USD":
                q = central_get(instrument.fx_series_id)
                if q.empty:
                    fx[instrument.instrument_id] = pd.DataFrame({
                        "quote_ts": pd.Series(dtype="datetime64[ns, UTC]"),
                        "value": pd.Series(dtype=float)})
                    continue
                q["quote_ts"] = pd.to_datetime(q.observation_date.astype(str) + " " + instrument.fx_valuation_time
                                               ).dt.tz_localize(instrument.fx_timezone).dt.tz_convert("UTC")
                q["verified_at"] = verified_closes(q)
                q["bar_status"] = np.where(q.verified_at.ge(q.quote_ts), "final", "native_close_not_final")
                q["value"] = q.value.where(~q.dq_status.isin(["missing", "invalid"]) &
                                          q.verified_at.ge(q.quote_ts))
                fx[instrument.instrument_id] = q
    finally:
        db.close()
    return prices, fx, provenance
