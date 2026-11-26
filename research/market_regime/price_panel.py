"""Frozen convention v1.3 descriptive eToro panel; never funded or ranked."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .performance_data import attach_labels
from .spec import REGIMES


def load_prices(snapshot, as_of):
    from macrodb import MacroDB
    from .etoro_acquisition import verified_snapshot
    root, records = verified_snapshot(snapshot)
    names = {}
    for path in (root / "lists").glob("*.json"):
        for row in json.loads(path.read_bytes()).get("instrumentDisplayDatas", []):
            names[str(row["instrumentID"])] = row
    db = MacroDB(read_only=True)
    prices, provenance, identities = {}, {}, []
    try:
        for key in sorted(records, key=int):
            sid = "ETORO_" + key + ".close"
            f = db.con.execute("""
                SELECT s.*, json_extract_string(b.source_attrs,'$.snapshot_duplicate_date') AS ambiguous
                FROM silver_observation s JOIN bronze_observation b USING(bronze_id)
                WHERE s.series_id=? AND s.ingested_at<?
                QUALIFY row_number() OVER(PARTITION BY s.observation_date
                                           ORDER BY s.ingested_at DESC,s.bronze_id DESC)=1
                ORDER BY s.observation_date
                """, [sid, pd.Timestamp(as_of).tz_localize(None).to_pydatetime()]).fetchdf()
            if f.empty:
                raise ValueError(f"Missing central eToro series {sid}")
            provenance[key] = f
            level = f.set_index("observation_date").value.copy()
            level.loc[f.set_index("observation_date").ambiguous.eq("true")] = np.nan
            grid = pd.bdate_range(level.index.min(), level.index.max()).union(level.index).sort_values()
            meta = names[key]
            inverse = meta["symbolFull"] in {"USDJPY", "USDCHF"}
            measured = 1 / level.where(level.gt(0)) if inverse else level
            prices[key] = pd.DataFrame({"observation_date": grid,
                                        "source_level": level.reindex(grid).to_numpy(),
                                        "level": measured.reindex(grid).to_numpy(),
                                        "close_ts": (grid + pd.Timedelta(days=1)).tz_localize("UTC")})
            label = meta["instrumentDisplayName"].replace(" (Non Expiry)", "").replace(
                " (Expiring Future)", " [F]")
            if inverse:
                label = meta["symbolFull"][3:] + " vs USD"
            elif meta["symbolFull"] in {"EURUSD", "GBPUSD"}:
                label = meta["symbolFull"][:3] + " vs USD"
            identities.append({"instrument_id": key, "display_label": label,
                               "ticker": meta["symbolFull"], "full_name": meta["instrumentDisplayName"],
                               "series_id": sid, "direction": "inverse raw level" if inverse else "raw level",
                               "calendar_limit": "unknown vendor calendar; conservative weekday grid plus actual dates",
                               "return_basis": "unadjusted price only; roll/funding unverified"})
    finally:
        db.close()
    return prices, provenance, pd.DataFrame(identities)


def descriptive_panel(prices, labels, schedule):
    rows, intervals = [], []
    for key, f in prices.items():
        f = f.copy()
        f["start_ts"], f["end_ts"] = f.close_ts.shift(), f.close_ts
        f["raw_return"] = f.level / f.level.shift() - 1
        f.loc[~(f.level.gt(0) & f.level.shift().gt(0)), "raw_return"] = np.nan
        f.loc[~np.isfinite(f.raw_return), "raw_return"] = np.nan
        f = f[f.start_ts.notna()].copy()
        f = attach_labels(f, labels, schedule)
        intervals.append(f.assign(instrument_id=key))
        for regime in REGIMES[1:]:
            cell = f[f.label_valid & f.regime.eq(regime) & f.raw_return.notna()]
            values = cell.raw_return.to_numpy()
            mean = values.mean() * 252 if len(values) else np.nan
            vol = values.std(ddof=1) * np.sqrt(252) if len(values) > 1 else np.nan
            n = cell.label_date.nunique()
            episodes = cell.regime_episode.nunique()
            rows.append({"instrument_id": key, "regime": regime,
                         "annualized_mean_raw": mean, "raw_annualized_volatility": vol,
                         "hit_rate": (values > 0).mean() if len(values) else np.nan,
                         "return_vol": mean / vol if vol > 0 else np.nan,
                         "n_unique_label_sessions": n, "n_days": len(values), "n_episodes": episodes,
                         "sufficient": n >= 250 and episodes >= 3, "ranked": False})
    return pd.DataFrame(rows), pd.concat(intervals, ignore_index=True)
