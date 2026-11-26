"""Verify and import original eToro snapshots through the central append-only writer."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path

from macrodb.providers.base import FetchedPage, FetchResult
from macrodb.providers.etoro import BASE, EtoroAdapter


def verified_snapshot(directory):
    root = Path(directory).resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    for row in manifest["records"]:
        path = (root / row["file"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Snapshot path escapes its original directory")
        content = path.read_bytes()
        if row["http_status"] != 200 or len(content) != row["bytes"] or (
                hashlib.sha256(content).hexdigest() != row["sha256"]):
            raise ValueError(f"Snapshot integrity failed: {row['file']}")
    daily = {str(r["instrument_id"]): r for r in manifest["records"] if "instrument_id" in r}
    if not daily:
        raise ValueError("Snapshot contains no daily instruments")
    return root, daily


def cached_adapter(directory):
    root, records = verified_snapshot(directory)
    class SnapshotAdapter(EtoroAdapter):
        def fetch(self, req, since=None, until=None):
            row = records[req.source_series_id]
            content = (root / row["file"]).read_bytes()
            fetched = datetime.fromisoformat(row["fetched_at_utc"])
            observations = self.parse(content, req, fetched_at=fetched, until=until)
            url = f"{BASE}/instruments/{int(req.source_series_id)}/history/candles/asc/OneDay/1000"
            return FetchResult(pages=[FetchedPage(
                url, {"original_snapshot_fetched_at": fetched.isoformat(), "sha256": row["sha256"]},
                200, content, "application/json", observations)])
    return SnapshotAdapter(None, {}), records


def ingest_snapshot(directory, report_directory):
    from macrodb import MacroDB
    from macrodb.catalog import sync_all
    from macrodb.ingest import Ingester
    from macrodb.silver import SilverBuilder
    from macrodb.reports import write_reports
    from macrodb.registry import ProviderRegistry
    adapter, records = cached_adapter(directory)
    out = Path(report_directory)
    out.mkdir(parents=True, exist_ok=False)
    db = MacroDB()
    try:
        registry = ProviderRegistry.from_yaml(db.settings.providers_yaml)
        sync_all(db.con, db.settings, registry)
        registry.register_instance("etoro", adapter)
        series = [f"ETORO_{key}.{field}" for key in records
                  for field in ("open", "high", "low", "close", "volume")]
        result = Ingester(db.con, db.settings, registry).run(
            series, ["etoro"], "full", True,
            note="Original eToro snapshot; open bars excluded using ORIGINAL fetch time; history appended")
        (out / "ingestion_outcomes.json").write_text(json.dumps(result, indent=2) + "\n")
        if result["errors"]:
            raise ValueError("eToro central import failed; inspect central ingestion task evidence")
        silver = SilverBuilder(db.con).build(series)
        (out / "silver.json").write_text(json.dumps(silver, indent=2) + "\n")
        list(write_reports(db.con, out / "quality", series))
        return result
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--reports", required=True)
    args = parser.parse_args()
    print(ingest_snapshot(args.snapshot, args.reports))
