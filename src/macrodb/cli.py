from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import sys

import yaml

from . import catalog, db
from .access import MacroDB
from .ingest import Ingester
from .registry import ProviderRegistry
from .reports import write_reports
from .settings import Settings, load_dotenv
from .silver import SilverBuilder


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="macrodb")
    ap.add_argument("--home", help="data directory (default $MACRODB_HOME or ./data)")
    ap.add_argument("--config", help="config directory (default $MACRODB_CONFIG or ./config)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create schema and sync providers/reference/catalog from config")
    p = sub.add_parser("ingest", help="fetch -> raw archive -> Bronze")
    p.add_argument("--series", nargs="*"); p.add_argument("--provider", nargs="*")
    p.add_argument("--full", action="store_true", help="refetch full history instead of the 30-day refresh/catch-up window")
    p.add_argument("--include-disabled", action="store_true")
    p = sub.add_parser("build-silver", help="Bronze -> Silver for pending series")
    p.add_argument("--series", nargs="*"); p.add_argument("--full", action="store_true", help="rebuild every series")
    p = sub.add_parser("report", help="write coverage & quality reports")
    p.add_argument("--series", nargs="*")
    p = sub.add_parser("catalog-report", help="read-only dataset/source/coverage/storage/update inventory")
    p.add_argument("--out", type=Path)
    p = sub.add_parser("assess-data", help="read-only pre-study coverage gap screen; never fetches data")
    p.add_argument("requirements", type=Path)
    p.add_argument("--out", type=Path)
    p = sub.add_parser("export", help="export Parquet snapshots")
    p = sub.add_parser("query", help="print series data")
    p.add_argument("series", nargs="+"); p.add_argument("--start"); p.add_argument("--end")
    p.add_argument("--provider", nargs="*"); p.add_argument("--as-of"); p.add_argument("--vintage", default="latest")
    p.add_argument("--quality", default="usable"); p.add_argument("--wide", action="store_true")
    p.add_argument("--include-estimates", action="store_true", help="fill gaps with explicitly labeled approved estimates")
    p.add_argument("--exclude-estimates", action="store_true", help="show official source observations only")
    p = sub.add_parser("estimate-month", help="store an approved geometric estimate between adjacent official FRED months")
    p.add_argument("series"); p.add_argument("month"); p.add_argument("value", type=float)
    sub.add_parser("series", help="list canonical series")
    p = sub.add_parser("policy-events", help="list centrally stored FOMC announcements")
    p.add_argument("--start"); p.add_argument("--end")
    p = sub.add_parser("import-policy-cache", help="one-time offline migration of the former research source cache")
    p.add_argument("path"); p.add_argument("--as-of")
    a = ap.parse_args(argv)

    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    kw = {k: v for k, v in (("home", a.home), ("config_dir", a.config)) if v}
    st = Settings(**kw)
    read_only = a.cmd in {"catalog-report", "assess-data"}
    con = db.connect(st, read_only=read_only)

    if read_only:
        try:
            from .research import assess_gaps, data_catalog

            registry = ProviderRegistry.from_yaml(st.providers_yaml)
            inventory = data_catalog(con, st, registry)
            if a.cmd == "catalog-report":
                output = a.out or st.reports_dir / "data_catalog.csv"
                output.parent.mkdir(parents=True, exist_ok=True)
                inventory.to_csv(output, index=False)
                print(output)
                return 0
            assessment = assess_gaps(inventory, yaml.safe_load(a.requirements.read_text()))
            text = json.dumps(assessment, indent=2, default=str)
            if a.out:
                a.out.parent.mkdir(parents=True, exist_ok=True)
                a.out.write_text(text + "\n")
            print(text)
            return 2 if any(item["issues"] for item in assessment["items"]) else 0
        finally:
            con.close()
    registry = ProviderRegistry.from_yaml(st.providers_yaml)
    if a.cmd == "init":
        print(json.dumps(catalog.sync_all(con, st, registry)))
    elif a.cmd == "ingest":
        catalog.sync_all(con, st, registry)
        res = Ingester(con, st, registry).run(a.series, a.provider, "full" if a.full else "incremental", a.include_disabled)
        print(json.dumps(res))
        return 0 if res["errors"] == 0 else 2
    elif a.cmd == "build-silver":
        print(json.dumps(SilverBuilder(con).build(a.series, a.full)))
    elif a.cmd == "report":
        for p in write_reports(con, st.reports_dir, a.series):
            print(p)
    elif a.cmd == "export":
        for p in db.export_parquet(con, st):
            print(p)
    elif a.cmd == "series":
        print(MacroDB(st, con=con).list_series().to_string(index=False))
    elif a.cmd == "policy-events":
        print(MacroDB(st, con=con).policy_events(a.start, a.end).to_string(index=False))
    elif a.cmd == "import-policy-cache":
        from .policy import PolicyIngester
        catalog.sync_all(con, st, registry)
        print(json.dumps(PolicyIngester(con, st, registry).import_cache(a.path, a.as_of)))
    elif a.cmd == "query":
        df = MacroDB(st, con=con).get(a.series, a.start, a.end, a.provider, as_of=a.as_of, vintage=a.vintage,
                                      quality=a.quality, wide=a.wide, include_estimates=not a.exclude_estimates)
        print(df.to_string())
    elif a.cmd == "estimate-month":
        from .estimates import record_geometric_estimate
        print(json.dumps({"estimate_id": record_geometric_estimate(MacroDB(st, con=con), a.series, a.month, a.value)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
