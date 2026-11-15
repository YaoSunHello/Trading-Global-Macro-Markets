import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from macrodb import MacroDB

from ..calendar_pit import Calendar
from ..data import Inputs, ts
from ..policy_cycles.run import frame_hash
from ..policy_cycles.states import classify_events, cycles, panel
from . import feature as F, spec as S

OUT = Path("results/equity_treasury")
MARKETS = {"y2": "US.TREASURY.CMT.2Y", "y5": "US.TREASURY.CMT.5Y",
           "y10": "US.TREASURY.CMT.10Y", "bills": "US.TBILL.3M.DISCOUNT"}
POOL = Path(__file__).resolve().parents[1] / "signal_pool.yaml"


def main(out=OUT, freeze_only=False):
    out = Path(out)
    db = MacroDB(read_only=True)
    try:
        inp = Inputs(db, include_estimates=False)
        symbols = S.FEATURE["cyclical"] + S.FEATURE["defensive"]
        versions = {s: inp.versions(f"{s}.adj_close") for s in symbols}
        if any(f.empty for f in versions.values()):
            raise RuntimeError("Missing sector inputs; run central macrodb ingestion first")
        market = {k: inp.daily(sid).loc[S.SPEC["start"]:] for k, sid in MARKETS.items()}
        spy = inp.daily("SPY.adj_close")
        cpi = inp.versions("US.CPI.ALL_ITEMS.SA")
        sessions = market["y10"].index
        events = db.policy_events(start=S.SPEC["start"])
        events = events[pd.to_datetime(events.known_at, utc=True) <= ts(sessions[-1], 16).tz_convert("UTC")]
        source_ids = [f"{s}.adj_close" for s in symbols] + list(MARKETS.values()) + [
            "SPY.adj_close", "US.CPI.ALL_ITEMS.SA"]
        sources = db.con.execute(f"""
            SELECT DISTINCT r.* FROM prov_raw_response r WHERE r.provider_id='fomc' OR r.response_id IN (
                SELECT b.response_id FROM bronze_observation b
                JOIN ref_provider_series p USING(provider_id,source_series_id,field_id)
                WHERE p.series_id IN ({','.join('?' * len(source_ids))}))
            ORDER BY r.response_id
        """, source_ids).fetchdf()
        hashes = {**{k: frame_hash(v) for k, v in versions.items()},
                  **{k: frame_hash(v) for k, v in market.items()},
                  "equity_calendar": frame_hash(spy), "cpi_versions": frame_hash(cpi),
                  "policy_events": frame_hash(events), "source_manifest": frame_hash(sources),
                  "signal_pool": hashlib.sha256(POOL.read_bytes()).hexdigest()}
        sha = S.freeze(out, hashes)
        if freeze_only:
            print("Frozen before outcomes:", sha)
            return
        history = classify_events(events)
        cycle_table = cycles(history)
        cal = Calendar(sessions, lag=S.SPEC["execution_lag_sessions"])
        decisions = cal.formation
        feature = F.build_feature(versions, spy.index, decisions)
        feature = feature.join(panel(history, decisions).drop(columns="decision_ts")).join(
            F.inflation_panel(cpi, decisions))
        from . import outcomes as O
        outputs = O.compute(out, hashes, feature, cycle_table, market, sessions)
        feature.to_csv(out / "feature_history.csv", index_label="decision_date")
        sources.to_csv(out / "source_manifest.csv", index=False)
        events.to_csv(out / "policy_events.csv", index=False)
        cycle_table.to_csv(out / "cycles.csv", index=False)
        coverage = []
        for symbol, v in versions.items():
            coverage.append({"symbol": symbol, "source": "yahoo", "series_id": f"{symbol}.adj_close",
                             "versions": len(v), "first_observation": v.observation_date.min(),
                             "last_observation": v.observation_date.max(),
                             "first_actual_availability": v.availability_ts.min(),
                             "verified_pit_rows": int(v.pit_reliable.sum()),
                             "source_response_ids": json.dumps(sources.loc[
                                 sources.request_url.str.endswith("/" + symbol), "response_id"].tolist())})
        pd.DataFrame(coverage).to_csv(out / "input_coverage.csv", index=False)
        for name, df in outputs.items():
            df.to_csv(out / f"{name}.csv", index=False)
        meta = {"run_at": datetime.now(timezone.utc).isoformat(), "spec_sha256": sha,
                "first_market_session": str(sessions[0].date()), "last_market_session": str(sessions[-1].date()),
                "feature_months": int(feature.feature.notna().sum()),
                "strict_pit_feature_months": int(feature.strict_pit_available.sum()),
                "reserved_note": S.SPEC["reserved_note"], "input_hashes": hashes}
        (out / "run_metadata.json").write_text(json.dumps(meta, indent=2))
        from .report import write_report
        write_report(out)
        print(json.dumps({k: v for k, v in meta.items() if k != "input_hashes"}, indent=2))
        print("findings:", out / "FINDINGS.md")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--freeze-only", action="store_true")
    args = parser.parse_args()
    main(args.out, args.freeze_only)
