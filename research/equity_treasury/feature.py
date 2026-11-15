import json

import numpy as np
import pandas as pd

from ..data import ts
from ..hiking_cycles.signals import prepare_versions
from . import spec as S


def build_feature(versions, calendar, decisions):
    calendar = pd.DatetimeIndex(calendar).sort_values().unique()
    prices, lineage = {}, {}
    for symbol in S.FEATURE["cyclical"] + S.FEATURE["defensive"]:
        frame = versions[symbol].sort_values(["ingested_at", "bronze_id"]).drop_duplicates(
            "observation_date", keep="last").set_index("observation_date").reindex(calendar)
        value = frame.value.astype(float)
        completed = pd.Series([ts(d, 16).tz_convert("UTC") for d in calendar], index=calendar)
        fetched = pd.to_datetime(frame.ingested_at, utc=True)
        prices[symbol] = value.where((value > 0) & frame.dq_status.isin(["ok", "suspect"]) & (completed <= fetched))
        lineage[symbol] = frame
    prices = pd.DataFrame(prices, index=calendar)
    daily = prices.pct_change(fill_method=None)
    cyc = daily[S.FEATURE["cyclical"]].mean(axis=1, skipna=False)
    defensive = daily[S.FEATURE["defensive"]].mean(axis=1, skipna=False)
    lookback = S.FEATURE["lookback_sessions"]
    feature = ((1 + cyc) / (1 + defensive)).rolling(lookback, min_periods=lookback).apply(
        np.prod, raw=True) - 1
    rows = []
    for day in pd.DatetimeIndex(decisions):
        decision_ts = ts(day, 16).tz_convert("UTC")
        pos = calendar.searchsorted(day, side="left") - 1
        row = {"decision_date": day, "decision_ts": decision_ts, "feature": np.nan,
               "definition_version": S.FEATURE["version"], "signal_id": S.FEATURE["signal_id"],
               "source": "macrodb:yahoo:adj_close", "strict_pit_available": False,
               "availability_basis": "reconstructed historical market-close assumption; not verified PIT",
               "feature_missing_reason": "insufficient or missing 43-close window"}
        if pos >= lookback and pos + 1 < len(calendar):
            known = ts(calendar[pos + 1], 16).tz_convert("UTC")
            row.update(feature_start=calendar[pos - lookback], feature_end=calendar[pos],
                       market_known_at_assumed=known)
            if known <= decision_ts and pd.notna(feature.iloc[pos]):
                frames = [f.iloc[pos - lookback:pos + 1] for f in lineage.values()]
                actual = max(pd.to_datetime(f.availability_ts, utc=True).max() for f in frames)
                row.update(feature=float(feature.iloc[pos]), max_source_available_at=actual,
                           input_bronze_ids=json.dumps(sorted(int(b) for f in frames for b in f.bronze_id)),
                           strict_pit_available=actual <= decision_ts, feature_missing_reason="")
        rows.append(row)
    return pd.DataFrame(rows).set_index("decision_date")


def inflation_panel(versions, decisions):
    records = prepare_versions(versions).to_dict("records")
    cursor, state, rows = 0, {}, []
    for day in pd.DatetimeIndex(decisions).sort_values():
        when = ts(day, 16).tz_convert("UTC")
        while cursor < len(records) and records[cursor]["known_at"] <= when:
            record = records[cursor]
            state[record["observation_date"]] = record
            cursor += 1
        dates = [d for d in state if d <= day]
        latest = max(dates) if dates else pd.NaT
        used = []

        def value(date):
            r = state.get(date)
            if r is None:
                return np.nan
            used.append(r)
            return float(r["value"]) if r["dq_status"] in ("ok", "suspect") else np.nan

        def yoy(date):
            current, previous = value(date), value(date - pd.DateOffset(years=1))
            return (current / previous - 1) * 100 if previous > 0 else np.nan

        a = b = np.nan
        if pd.notna(latest) and (day - (latest + pd.offsets.MonthEnd(0))).days <= 90:
            a, b = yoy(latest), yoy(latest - pd.DateOffset(months=3))
        delta = a - b
        group = "inflation_unknown"
        if np.isfinite(a) and np.isfinite(delta):
            group = ("high" if a >= 3.5 else "not_high") + (
                "_rising" if delta > .30 else "_falling" if delta < -.30 else "_flat")
        rows.append({"decision_date": day, "inflation_group": group, "inflation_yoy": a,
                     "inflation_dyoy3": delta, "inflation_observation_month": latest,
                     "inflation_max_known_at": max((r["known_at"] for r in used), default=pd.NaT),
                     "inflation_bronze_ids": json.dumps(sorted({int(r["bronze_id"]) for r in used}))})
    return pd.DataFrame(rows).set_index("decision_date")
