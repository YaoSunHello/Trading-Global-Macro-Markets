"""Pure native-observation features, availability alignment, scores and state machines."""
import json

import numpy as np
import pandas as pd

from .data import align_events
from .spec import DetectorSpec, FEATURES, REGIMES


def _standardize(values, window, minimum, floor):
    observed = values.dropna()
    rolling = observed.rolling(window, min_periods=minimum)
    std = rolling.std(ddof=1)
    return ((observed - rolling.mean()) / std.where(std >= floor)).reindex(values.index)


def feature_values(values, name, spec=DetectorSpec()):
    """Lookbacks count valid native observations, never as-of carried sessions."""
    valid = values.dropna()
    if name.startswith("g_") or name == "i_oil":
        window = spec.ratio_window if name in ("g_cycdef", "g_cugold") else spec.long_window
        raw = np.log(valid.where(valid > 0) / valid.rolling(window, min_periods=window).mean())
    elif name == "i_breakeven":
        raw = valid - valid.rolling(spec.long_window, min_periods=spec.long_window).mean()
    elif name == "s_rates":
        raw = (100 * valid).diff().rolling(spec.vol_window, min_periods=spec.vol_window).std(ddof=1)
    elif name == "s_oil":
        raw = np.log(valid.where(valid > 0)).diff().rolling(
            spec.vol_window, min_periods=spec.vol_window).std(ddof=1)
    else:
        raw = valid
    raw = raw.reindex(values.index)
    stress = name.startswith("s_")
    z = _standardize(raw, spec.stress_window if stress else spec.z_window,
                     spec.stress_window if stress else spec.z_min, spec.std_floor)
    return raw, z


def _context_value(history, name):
    values = history.value
    last = values.iloc[-1]
    if pd.isna(last):
        return np.nan, np.nan
    if name.startswith("cpi_"):
        previous = values.get(values.index[-1] - pd.DateOffset(years=1), np.nan)
        return last, 100 * (last / previous - 1) if pd.notna(previous) and previous != 0 else np.nan
    if name == "nfci":
        window = values.dropna().iloc[-260:]
        return last, float((window <= last).mean()) if len(window) == 260 else np.nan
    return last, last


def _event_schema(frame):
    frame = frame.reindex(sorted(frame.columns), axis=1)
    for column in ("usable_ts", "original_availability_ts", "ingested_at"):
        frame[column] = pd.to_datetime(frame[column], utc=True).astype("datetime64[ns, UTC]")
    frame["observation_date"] = pd.to_datetime(frame.observation_date).astype("datetime64[ns]")
    return frame


def native_events(versions, name, inputs, spec=DetectorSpec(), *, context=False):
    """Rebuild genuinely revised histories at release events, not latest-then-shift."""
    frames = [versions[versions.series_id.eq(s)].sort_values(["usable_ts", "bronze_id"]) for s in inputs]
    if any(f.empty for f in frames):
        return pd.DataFrame()
    columns = ["observation_date", "usable_ts", "bronze_id", "max_stale", "reconstructed",
               "pit_reliable", "original_availability_ts", "ingested_at"]
    unique = all(not f.observation_date.duplicated().any() and
                 f.sort_values("observation_date").usable_ts.is_monotonic_increasing for f in frames)
    if unique:
        if len(frames) == 1:
            history = frames[0].sort_values("observation_date").set_index("observation_date")
            values = history.value
            result = history[[c for c in columns if c != "observation_date"]].copy()
            result["event_id"] = name + ":" + history.bronze_id.astype(str)
        else:
            a, b = [f.set_index("observation_date") for f in frames]
            joined = a.join(b, how="inner", lsuffix="_a", rsuffix="_b").sort_index()
            values = joined.value_a / joined.value_b.where(joined.value_b > 0)
            result = pd.DataFrame(index=joined.index)
            for col in ("usable_ts", "max_stale", "bronze_id", "original_availability_ts", "ingested_at"):
                result[col] = joined[[col + "_a", col + "_b"]].max(axis=1)
            result["reconstructed"] = joined.reconstructed_a | joined.reconstructed_b
            result["pit_reliable"] = joined.pit_reliable_a & joined.pit_reliable_b
            result["event_id"] = name + ":" + joined.bronze_id_a.astype(str) + ":" + joined.bronze_id_b.astype(str)
        if context:
            raw, z = values.copy(), values.copy()
            if name.startswith("cpi_"):
                old = values.reindex(values.index - pd.DateOffset(years=1))
                old.index = values.index
                z = 100 * (values / old.where(old.ne(0)) - 1)
            elif name == "nfci":
                z = values.dropna().rolling(260, min_periods=260).apply(
                    lambda v: float((v <= v.iloc[-1]).mean())).reindex(values.index)
        else:
            raw, z = feature_values(values, name, spec)
        result["raw"] = raw
        result["value"] = z
        result["source_missing"] = values.isna()
        result["native_count"] = raw.notna().cumsum()
        result["name"] = name
        result["sources"] = json.dumps(inputs)
        result = result.reset_index()
        if len(frames) == 2:
            # A missing leg is an invalidating event even when no paired date exists.
            nulls = pd.concat([f[f.value.isna()][columns] for f in frames])
            if not nulls.empty:
                nulls = nulls.assign(raw=np.nan, value=np.nan, native_count=np.nan, name=name,
                                     sources=json.dumps(inputs), event_id=name + ":missing", source_missing=True)
                result = pd.concat([result, nulls], ignore_index=True)
        return _event_schema(result.sort_values(
            ["usable_ts", "observation_date", "bronze_id"]).reset_index(drop=True))
    if len(inputs) != 1:
        raise ValueError("Revised ratio legs need an explicitly approved joint vintage calculation")
    source = frames[0]
    history = {}
    rows = []
    for when, updates in source.groupby("usable_ts", sort=True):
        for row in updates.itertuples():
            history[row.observation_date] = row
        current = pd.DataFrame(
            [(d, r.value) for d, r in sorted(history.items())], columns=["date", "value"]).set_index("date")
        latest = history[current.index[-1]]
        if context:
            raw, value = _context_value(current, name)
            count = int(current.value.notna().sum())
        else:
            raw_values, z = feature_values(current.value, name, spec)
            raw, value = raw_values.iloc[-1], z.iloc[-1]
            count = int(raw_values.notna().sum())
        rows.append({
            "name": name, "observation_date": current.index[-1], "usable_ts": when,
            "bronze_id": latest.bronze_id, "max_stale": latest.max_stale,
            "reconstructed": latest.reconstructed, "pit_reliable": latest.pit_reliable,
            "original_availability_ts": latest.original_availability_ts, "ingested_at": latest.ingested_at,
            "raw": raw, "value": value, "native_count": count, "sources": json.dumps(inputs),
            "source_missing": pd.isna(latest.value),
            "event_id": f"{name}:{updates.bronze_id.max()}",
        })
    result = pd.DataFrame(rows)
    return _event_schema(result)


def classify(scores, spec=DetectorSpec()):
    """State transitions are on sessions, with no backdated persistence."""
    result = scores.copy()
    growth = inflation = previous = pending = stress = None
    count = off = 0
    rows = []
    for row in scores.itertuples():
        g, i, s = row.G, row.I, row.S
        valid = all(pd.notna(v) for v in (g, i, s))
        if valid:
            growth = (g >= 0) if growth is None else True if g > spec.dead_band else False if g < -spec.dead_band else growth
            inflation = (i >= 0) if inflation is None else True if i > spec.dead_band else False if i < -spec.dead_band else inflation
            if growth:
                raw = "OVERHEATING" if inflation else "GOLDILOCKS"
            elif inflation:
                raw = "STAGFLATION"
            elif pd.isna(row.G_mean63):
                valid = False
            else:
                raw = "EARLY_RECESSION" if g < row.G_mean63 else "LATE_RECESSION"
        if not valid:
            growth = inflation = previous = pending = stress = None
            count = off = 0
            rows.append(("UNDEFINED", "UNDEFINED", None, None, None, False))
            continue
        if previous is None:
            previous = raw
        elif raw == previous:
            pending, count = None, 0
        else:
            pending, count = (pending, count + 1) if pending == raw else (raw, 1)
            if count >= spec.dwell:
                previous, pending, count = raw, None, 0
        if stress is None or s > spec.stress_threshold:
            stress, off = bool(s > spec.stress_threshold), 0
        elif stress:
            off += 1
            if off >= spec.stress_off:
                stress, off = False, 0
        else:
            off = 0
        rows.append((raw, previous, "strong" if growth else "weak", "high" if inflation else "low",
                     stress, True))
    result[["regime_raw", "regime", "growth_state", "inflation_state", "stressed", "valid"]] = pd.DataFrame(
        rows, index=result.index)
    result["regime_id"] = result.regime.map({name: i for i, name in enumerate(REGIMES)})
    result["valid"] = result.valid.astype(bool)
    result["stressed"] = pd.array(result.stressed, dtype="boolean")
    return result


def detect(versions, schedule, spec=DetectorSpec(), *, exclude=()):
    excluded = set(exclude)
    unknown = excluded - set(FEATURES) - {s for members in FEATURES.values() for s in members} - {"g_equity"}
    if unknown:
        raise ValueError(f"Unknown excluded input: {sorted(unknown)}")
    aligned, events = {}, []
    scores = pd.DataFrame(index=schedule.index)
    scores["decision_ts"] = schedule["open"]
    for name, members in FEATURES.items():
        skip = name in excluded or bool(set(members) & excluded) or (
            name in ("g_spx", "g_ixic") and "g_equity" in excluded)
        e = pd.DataFrame() if skip else native_events(versions, name, members, spec)
        a = align_events(e, schedule)
        aligned[name] = a
        scores[name] = a.value
        if not e.empty:
            events.append(e)
    clipped = scores[list(FEATURES)].clip(-spec.clip, spec.clip)
    for name in FEATURES:
        if not name.startswith("s_"):
            scores[name + "_clipped"] = clipped[name]
    scores["g_equity"] = clipped[["g_spx", "g_ixic"]].mean(axis=1)
    scores["g_cycdef_block"] = clipped.g_cycdef
    scores["g_cugold_block"] = clipped.g_cugold
    growth = scores[["g_equity", "g_cycdef_block", "g_cugold_block"]]
    scores["growth_live_blocks"] = growth.notna().sum(axis=1)
    scores["G"] = growth.mean(axis=1).where(scores.growth_live_blocks >= spec.growth_min)
    inflation = clipped[["i_breakeven", "i_oil"]]
    reduced = bool(excluded & {"i_breakeven", "i_oil", "US.BREAKEVEN.5Y", "OIL.BRENT.SPOT"})
    scores["reduced"] = reduced
    scores["inflation_live_blocks"] = inflation.notna().sum(axis=1)
    scores["I"] = inflation.mean(axis=1).where(
        scores.inflation_live_blocks >= (1 if reduced else spec.inflation_min))
    stress = scores[["s_vix", "s_rates", "s_oil", "s_credit"]]
    scores["stress_live_members"] = stress.notna().sum(axis=1)
    scores["S"] = stress.max(axis=1).where(scores.stress_live_members >= spec.stress_min)
    identities, active, cutoffs, available, reconstructed = [], [], [], [], []
    for date in scores.index:
        live = {name: str(a.at[date, "event_id"]) for name, a in aligned.items()
                if pd.notna(a.at[date, "value"]) and "event_id" in a}
        identities.append(json.dumps(live, sort_keys=True))
        active.append(json.dumps(sorted({s for name in live for s in FEATURES[name]})))
        cutoffs.append(max((a.at[date, "observation_date"] for name, a in aligned.items() if name in live),
                           default=pd.NaT))
        available.append(max((a.at[date, "usable_ts"] for name, a in aligned.items() if name in live),
                             default=pd.NaT))
        reconstructed.append(any(bool(a.at[date, "reconstructed"]) for name, a in aligned.items()
                                 if name in live))
    scores["active_input_identities"] = identities
    scores["live_inputs"] = active
    scores["input_cutoff"] = cutoffs
    scores["input_usable_cutoff"] = pd.to_datetime(available, utc=True)
    scores["contains_reconstructed_inputs"] = reconstructed
    scores["spec_version"] = spec.version
    scores["semantics"] = spec.semantics
    growth_ids = pd.Series([
        json.dumps({k: v for k, v in json.loads(i).items() if k.startswith("g_")}, sort_keys=True)
        for i in identities], index=scores.index)
    new = growth_ids.ne(growth_ids.shift()) & scores.G.notna()
    native_g = scores.loc[new, "G"]
    average = native_g.rolling(spec.growth_mean_window, min_periods=spec.growth_mean_window).mean()
    scores["G_mean63"] = average.reindex(scores.index).ffill()
    starts = pd.Series(native_g.index, index=native_g.index).shift(spec.growth_mean_window - 1)
    scores["G_mean63_start"] = starts.reindex(scores.index).ffill()
    labels = classify(scores, spec)
    labels["pit_reliable"] = labels.valid & ~labels.contains_reconstructed_inputs
    details = []
    for name, a in aligned.items():
        detail = a.copy()
        detail["feature"] = name
        details.append(detail.reset_index())
    return {"labels": labels, "features": pd.concat(events, ignore_index=True),
            "aligned_features": pd.concat(details, ignore_index=True)}


def context_panel(versions, schedule, *, usd_source="DXY.close", spec=DetectorSpec()):
    columns = {
        "yield_2y": "US.TREASURY.CMT.2Y", "yield_10y": "US.TREASURY.CMT.10Y",
        "tbill": "US.TBILL.3M.DISCOUNT", "real_yield_10y": "US.TIPS.REAL.CMT.10Y",
        "breakeven_5y5y": "US.BREAKEVEN.5Y5Y_FWD", "usd": usd_source,
        "hy_oas": "US.CREDIT.HY.OAS", "nfci": "US.FINANCIAL_CONDITIONS.NFCI",
        "cpi_headline": "US.CPI.ALL_ITEMS.SA", "cpi_core": "US.CPI.CORE.SA",
        "vix": "VIX.close", "vix3m": "VIX3M.close", "spx": "SPX.close",
        "target_single": "US.FED_FUNDS.TARGET.SINGLE", "target_upper": "US.FED_FUNDS.TARGET.UPPER",
    }
    panel = pd.DataFrame(index=schedule.index)
    details = []
    for name, sid in columns.items():
        events = native_events(versions, name, (sid,), spec, context=True)
        a = align_events(events, schedule)
        panel[name] = a.value
        if name in ("cpi_headline", "cpi_core", "nfci"):
            panel[name + "_level"] = a.get("raw", np.nan)
        detail = a.reset_index()
        detail["context"] = name
        details.append(detail)
    panel["slope_2s10s"] = panel.yield_10y - panel.yield_2y
    panel["slope_3m10y"] = panel.yield_10y - panel.tbill
    panel["inverted_2s10s"] = panel.slope_2s10s.lt(0).where(panel.slope_2s10s.notna())
    panel["usd_trend55"] = np.nan
    panel["usd_trend200"] = np.nan
    usd = versions[versions.series_id.eq(usd_source)]
    for window in (55, 200):
        # Context trends use the same source-native/past-only machinery.
        from dataclasses import replace
        temporary = replace(spec, long_window=window)
        e = native_events(usd, "g_usd", (usd_source,), temporary)
        if not e.empty:
            e = e.copy()
            e["value"] = e.raw
            panel[f"usd_trend{window}"] = align_events(e, schedule).value
    target = panel.target_single.where(panel.index < pd.Timestamp("2008-12-16"), panel.target_upper)
    panel["fed_hiking"] = (target - target.shift(63)).ge(.25).where(target.notna() & target.shift(63).notna())
    panel["old_vix_regime"] = panel.vix.ge(panel.vix3m).where(panel.vix.notna() & panel.vix3m.notna())
    panel["nfci_tightest_quintile"] = panel.nfci.ge(.8).where(panel.nfci.notna())
    panel["cpi_core_high"] = panel.cpi_core.gt(2.5).where(panel.cpi_core.notna())
    panel["cpi_headline_high"] = panel.cpi_headline.gt(3).where(panel.cpi_headline.notna())
    hy = native_events(versions, "s_hy", ("US.CREDIT.HY.OAS",), spec)
    hya = align_events(hy, schedule)
    panel["hy_oas_z252"] = hya.value
    details.append(hya.reset_index().assign(context="hy_oas_z252"))
    return panel, pd.concat(details, ignore_index=True)
