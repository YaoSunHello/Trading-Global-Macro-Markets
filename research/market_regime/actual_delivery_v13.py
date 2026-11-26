"""First partial-35 delivery using the same frozen analytical/report backend as monthly."""
import argparse
import json
from pathlib import Path
import shutil
import uuid

import pandas as pd

from . import monthly_delivery
from .performance_run import DIAGNOSTIC
from .performance_spec import PerformanceSpec
from .run import PACKAGE, ROOT, sha256, verify_run


BASELINE = PACKAGE / "actual_runs/20261125T213359Z-93fc198f"
SNAPSHOT = PACKAGE / "actual_acquisition/etoro_20261125T214939Z"
DOCUMENTS = {
    "inventory": BASELINE / "inventory.json",
    "identity_review": ROOT / "docs/ACTUAL_SOURCE_IDENTITY_REVIEW.json",
    "measurement_record": ROOT / "docs/PERFORMANCE_MEASUREMENT_RECORD.md",
    "ranking_config": ROOT / "docs/PERFORMANCE_RANKING_CONFIG.json",
    "display_labels": ROOT / "docs/DISPLAY_LABELS.md",
    "circularity_record": ROOT / "docs/PERFORMANCE_CIRCULARITY_RECORD.json",
    "performance_convention": ROOT / "docs/PERFORMANCE_CONVENTION_V1.md",
    "distribution_verification": ROOT / "docs/DISTRIBUTION_VERIFICATION_V1.json",
    "cash_identity_record": ROOT / "docs/DISTRIBUTION_CASH_IDENTITY_RECORD.md",
    "catalog_configuration": ROOT / "config/catalog.yaml",
    "provider_configuration": ROOT / "config/providers.yaml",
}


def config():
    return {"version": "monthly-research-3", "backend": "actual-research", "own_currency": True,
            "methodology_version": "convention-v1.3+M1",
            **{key: str(path) for key, path in DOCUMENTS.items()},
            "source_acquisition": str(BASELINE), "reviewed_report": str(BASELINE),
            "accepted_diagnostic": str(DIAGNOSTIC), "etoro_snapshot": str(SNAPSHOT),
            "initial_price_baseline": str(BASELINE), "output": str(PACKAGE / "monthly_runs"),
            "reviewed_hashes": {key: sha256(path) for key, path in DOCUMENTS.items()},
            "reviewed_code_hashes": {path.name: sha256(path) for path in PACKAGE.glob("*.py")}}


def produce(validation):
    verify_run(BASELINE); verify_run(DIAGNOSTIC)
    frozen = config()
    issues = monthly_delivery.setup_issues(frozen)
    if issues:
        raise ValueError("; ".join(issues))
    stamp = pd.Timestamp.now(tz="UTC").strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    directory = PACKAGE / "actual_runs" / stamp
    directory.mkdir()
    monthly_delivery.write_json(directory / "config.json", frozen)
    monthly_delivery.write_json(directory / "performance_spec.json", PerformanceSpec().configuration())
    monthly_delivery.write_json(directory / "methodology.json", {
        "version": "convention-v1.3+M1", "ranking_precedence": "M1, not convention section B",
        "owner_delivery_authorization": "Proceed with the partial 35-ETF report",
        "scope": "35 verified measured; EQQQ/SEML/EEXF withheld, not simulated or ranked",
        "investment_approval": False, "document_hashes": frozen["reviewed_hashes"],
        "code_hashes": frozen["reviewed_code_hashes"]})
    for key, path in DOCUMENTS.items():
        shutil.copyfile(path, directory / (key + Path(path).suffix))
    shutil.copyfile(validation, directory / "acceptance_tests.txt")
    for source in PACKAGE.glob("*.py"):
        target = directory / "code" / source.name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, target)
    for name in ("catalog.yaml", "providers.yaml", "reference.yaml"):
        target = directory / "central_configuration" / name; target.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / "config" / name, target)
    for name in ("etoro.py", "fred.py", "ecb.py", "yahoo.py"):
        target = directory / "code/central_providers" / name; target.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / "src/macrodb/providers" / name, target)
    for source in sorted((ROOT / "tests").glob("test_market*.py")) + [
            ROOT / "tests/test_etoro_provider.py", ROOT / "tests/test_monthly_delivery.py"]:
        target = directory / "code/tests" / source.name; target.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, target)
    for name in ("cash_v13_20261125", "etoro_import_v13_20261125"):
        shutil.copytree(PACKAGE / "actual_acquisition" / name, directory / "central_reports" / name)
    shutil.copytree(SNAPSHOT / "daily", directory / "original_etoro_snapshot/daily")
    shutil.copytree(SNAPSHOT / "lists", directory / "original_etoro_snapshot/lists")
    shutil.copyfile(SNAPSHOT / "manifest.json", directory / "original_etoro_snapshot/manifest.json")
    print("REFRESH_FINAL_DETECTOR_INPUTS", flush=True)
    monthly_delivery.refresh(frozen, directory)
    cutoff = pd.Timestamp.now(tz="UTC")
    print("ACTUAL_RUN", directory, "CUTOFF", cutoff.isoformat(), flush=True)
    receipt = monthly_delivery.build_report(frozen, directory, cutoff.strftime("%Y-%m"), cutoff)
    monthly_delivery.write_json(directory / "pending_visual_review.json", {
        "status": "AWAITING_ONE_PAGE_VISUAL_REVIEW", "receipt": receipt})
    print("ONE_TIME_RENDER", directory / "report.pdf", flush=True)
    return directory


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", required=True)
    args = parser.parse_args()
    produce(args.validation)
