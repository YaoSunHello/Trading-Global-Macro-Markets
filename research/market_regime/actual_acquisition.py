"""Serial central acquisition for the owner's proposed 38-line research scope."""
from datetime import datetime, timezone
import json
from pathlib import Path

import yaml

from .run import PACKAGE, ROOT


def acquire():
    from macrodb import catalog, db
    from macrodb.ingest import Ingester
    from macrodb.providers.base import SeriesRequest
    from macrodb.registry import ProviderRegistry
    from macrodb.settings import Settings, load_dotenv
    from macrodb.silver import SilverBuilder
    from .spec import DetectorSpec

    load_dotenv()
    settings = Settings()
    registry = ProviderRegistry.from_yaml(settings.providers_yaml)
    adapter = registry.get("yahoo")
    rows = json.loads((ROOT / "docs/ETF_CANDIDATE_INVENTORY.json").read_text())["candidates"]
    rows = [r for r in rows if r["list_role"] == "main_candidate"]
    out = PACKAGE / "actual_acquisition" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=False)
    results, metadata, entries = {}, {}, []
    for row in rows:
        symbol = row["search_ticker"]
        try:
            result = adapter.fetch(SeriesRequest("yahoo", symbol, ["close", "adj_close"], "D"))
            meta = json.loads(result.pages[0].content)["chart"]["result"][0]["meta"]
            currency = meta.get("currency")
            unit = {"USD": "usd", "EUR": "eur", "GBP": "gbp", "GBp": "gbp_pence", "GBX": "gbp_pence"}.get(currency)
            if not unit or meta.get("symbol", "").upper() != symbol.upper():
                raise ValueError("Unverified trading currency or ticker identity")
            dates = [o.observation_date for p in result.pages for o in p.observations if o.value_num is not None]
            if not dates:
                raise ValueError("No numeric fund history")
            canonical = "UCITS_" + row["candidate_id"]
            metadata[row["candidate_id"]] = {
                "status": "source_metadata_available", "requested_symbol": symbol, "meta": meta,
                "fetched_at": datetime.now(timezone.utc).isoformat(), "first_observed": str(min(dates)),
                "last_observed": str(max(dates)), "price_series_id": canonical + ".adj_close",
                "currency": "GBP" if currency in ("GBp", "GBX") else currency,
                "quote_scale": 100 if currency in ("GBp", "GBX") else 1,
                "investment_approval": "not granted; proposed research scope only",
            }
            results[symbol] = result
            entries.append({
                "instrument_id": canonical, "name": row["name"], "asset_class": "ucits_etf",
                "currency": currency, "exchange": row["exchange"], "price_unit": unit,
                "fields": ["close", "adj_close"],
                "sources": [{"provider": "yahoo", "source_series_id": symbol, "dataset": "yahoo_chart",
                             "priority": 1, "pit_support": "ingestion_only",
                             "params": {"observation_timezone": meta["exchangeTimezoneName"]},
                             "notes": "Owner-authorized proposed research scope. Actual trading-line quotes; "
                                      "adjusted history is restated/non-PIT. Not investment approval or eToro eligibility."}],
            })
            print(row["candidate_id"], symbol, currency, min(dates), max(dates), flush=True)
        except Exception as error:
            metadata[row["candidate_id"]] = {"status": "unavailable", "requested_symbol": symbol,
                                            "error": str(error)}
            print(row["candidate_id"], symbol, "UNAVAILABLE", str(error), flush=True)
        (out / "source_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    existing = yaml.safe_load(settings.catalog_yaml.read_text())
    ids = {i["instrument_id"] for i in existing["instruments"]}
    new = [e for e in entries if e["instrument_id"] not in ids]
    if new:
        block = yaml.safe_dump(new, sort_keys=False, allow_unicode=False)
        with settings.catalog_yaml.open("a") as stream:
            stream.write("\n" + "\n".join("  " + line for line in block.splitlines()) + "\n")
    class CachedAdapter:
        def __getattr__(self, name):
            return getattr(adapter, name)

        def fetch(self, req, **kwargs):
            return results[req.source_series_id]
    con = db.connect(settings)
    try:
        catalog.sync_all(con, settings, registry)
        registry._cache["yahoo"] = CachedAdapter()
        ids = [e["instrument_id"] + "." + f for e in entries for f in ("close", "adj_close")]
        outcomes = []
        if ids:
            outcomes.append(Ingester(con, settings, registry).run(ids, ["yahoo"], "full",
                            note="Owner-authorized 38 proposed UCITS research lines; verified metadata; no proxy splicing"))
        registry._cache["yahoo"] = adapter
        refresh = [i.series_id for i in DetectorSpec().inputs if i.role == "detector"] + [
            "US.TBILL.3M.DISCOUNT", "SPY.adj_close"]
        outcomes.append(Ingester(con, settings, registry).run(refresh, ["yahoo", "fred"],
                        note="Live as-of finality and availability refresh; central writers serial"))
        outcomes.append({"silver": SilverBuilder(con).build()})
        (out / "ingestion_outcomes.json").write_text(json.dumps(outcomes, indent=2) + "\n")
        print("ACQUISITION", out, json.dumps(outcomes), flush=True)
    finally:
        con.close()
    return out


if __name__ == "__main__":
    acquire()
