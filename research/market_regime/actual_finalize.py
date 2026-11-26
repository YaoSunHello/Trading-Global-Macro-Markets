"""Replay saved actual inputs and finalise the one-page report before visual sealing."""
import argparse
from dataclasses import asdict, replace
import hashlib
import html
import json
from pathlib import Path
import shutil
import subprocess
import uuid

import pandas as pd

from .actual_run import research_instruments
from .analysis import analyze
from .live_snapshot import continue_state
from .marketregime import detect
from .one_page import PAGE_INCHES, write_one_page
from .performance_run import DIAGNOSTIC
from .performance_spec import Instrument, PerformanceSpec
from .ranking import rank_candidates
from .run import PACKAGE, ROOT, _json_bytes, _write, sha256, verify_run


def finalize(stage, validation, out):
    stage = Path(stage)
    if (stage / "SEALED.json").exists():
        raise ValueError("Sealed runs cannot be finalisation staging inputs")
    directory = Path(out) / (pd.Timestamp.now(tz="UTC").strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
    directory.mkdir(parents=True, exist_ok=False)
    print("FINAL_ACTUAL_RUN", directory, flush=True)
    for path in stage.iterdir():
        if path.is_file() and path.suffix != ".csv" and path.name not in {
                "report.pdf", "pending_visual_review.json", "started.json"}:
            shutil.copy2(path, directory / path.name)
    shutil.copytree(stage / "live_snapshot", directory / "live_snapshot")
    shutil.copytree(stage / "central_reports", directory / "central_reports")
    shutil.copytree(stage / "central_configuration", directory / "central_configuration")
    shutil.copytree(stage / "inputs", directory / "inputs")
    shutil.copy2(stage / "unavailable_indices.csv", directory / "unavailable_indices.csv")
    _write(directory / "acceptance_tests.txt", Path(validation).read_bytes())
    _write(directory / "circularity_record.json", (ROOT / "docs/PERFORMANCE_CIRCULARITY_RECORD.json").read_bytes())
    for path in sorted(PACKAGE.glob("*.py")):
        _write(directory / "code" / path.name, path.read_bytes())
    for name in ("test_market_actual_report.py", "test_market_performance.py", "test_market_regime.py",
                 "test_reference_and_bronze.py", "test_adapters.py", "test_silver.py"):
        _write(directory / "code/tests" / name, (ROOT / "tests" / name).read_bytes())
    instruments, identities = research_instruments(
        json.loads((directory / "inventory.json").read_text()),
        json.loads((directory / "source_metadata.json").read_text()),
        json.loads((directory / "identity_review.json").read_text()),
        display_labels=directory / "display_labels.md")
    identities.to_csv(directory / "identities.csv", index=False)
    (directory / "performance_spec.json").write_bytes(_json_bytes(PerformanceSpec().configuration()))
    (directory / "research_universe.json").write_bytes(_json_bytes({
        "status": "owner_authorised_proposed_research_NOT_investment_approval",
        "synthetic": False, "instruments": [asdict(i) for i in instruments],
        "scope_authorization": "Use the current 38 main ETF candidates as the proposed research scope; keep SSAC optional.",
    }))
    inputs = directory / "inputs"
    labels = pd.read_parquet(inputs / "accepted_labels.parquet")
    schedule = pd.read_parquet(inputs / "accepted_schedule.parquet")
    age = pd.DatetimeIndex(pd.read_parquet(inputs / "age_calendar.parquet").date)
    benchmark = Instrument(**json.loads((inputs / "benchmark_identity.json").read_text()))
    prices = {i.instrument_id: pd.read_parquet(inputs / (i.instrument_id + "_prices.parquet"))
              for i in (*instruments, benchmark)}
    fx = {i.instrument_id: pd.read_parquet(inputs / (i.instrument_id + "_fx.parquet"))
          for i in instruments if (inputs / (i.instrument_id + "_fx.parquet")).exists()}
    rf = pd.read_parquet(inputs / "risk_free.parquet")
    exclusions = json.loads((inputs / "exclusions.json").read_text())
    required = {tuple(sorted(i.excluded_inputs)) for i in instruments if i.excluded_inputs}
    selected = [r for r in exclusions if tuple(sorted(r["excluded_inputs"])) in required]
    if {tuple(sorted(r["excluded_inputs"])) for r in selected} != required:
        raise ValueError("Frozen detector exclusion labels missing; no substitute")
    for row in exclusions:
        if row not in selected:
            (inputs / row["labels_file"]).unlink()
    (inputs / "exclusions.json").write_bytes(_json_bytes(selected))
    cache = {tuple(sorted(row["excluded_inputs"])): pd.read_parquet(inputs / row["labels_file"])
             for row in selected}
    evidence, results = {}, {}
    for lag in (0, 1):
        print("REPLAY_ACTUAL_INPUTS_EXTRA_SESSION", lag, flush=True)
        tables = analyze(instruments, prices, fx, labels, schedule, rf, age, benchmark,
                         prices[benchmark.instrument_id], relabel=lambda excluded: cache[tuple(sorted(excluded))],
                         spec=replace(PerformanceSpec(), extra_execution_sessions=lag))
        suffix = "_lag1" if lag else ""
        old = pd.read_csv(stage / ("metrics" + suffix + ".csv"), float_precision="round_trip")
        old_base = old[old.variant.eq("base")].reset_index(drop=True).to_csv(index=False).encode()
        new_base = tables["metrics"][tables["metrics"].variant.eq("base")].reset_index(drop=True).to_csv(index=False).encode()
        if old_base != new_base:
            raise AssertionError("Primary actual metrics changed during finalisation")
        evidence[str(lag)] = {"base_metrics_byte_identical": True,
                             "base_metrics_sha256": hashlib.sha256(new_base).hexdigest()}
        for name, table in tables.items():
            table.to_csv(directory / (name + suffix + ".csv"), index=False)
        results[lag] = tables
    _write(directory / "primary_replay_verification.json", _json_bytes(evidence))
    current = json.loads((directory / "live_snapshot/summary.json").read_text())
    assessment = pd.read_parquet(directory / "live_snapshot/assessment.parquet")
    current["G_mean63"] = float(assessment.G_mean63.iloc[0])
    (directory / "live_snapshot/summary.json").write_bytes(_json_bytes(current))
    top, bottom, ranked = rank_candidates(results[0]["metrics"], identities, current["regime"])
    for name, table in (("rankings", ranked), ("top_candidates", top), ("bottom_candidates", bottom)):
        table.to_csv(directory / (name + ".csv"), index=False)
    sensitivities = {}
    for sample, overlay in (("common_window", "all"), ("own_life", "stressed" if current["stressed"] else "calm")):
        _, _, ranked_sensitivity = rank_candidates(results[0]["metrics"], identities, current["regime"],
                                                   sample=sample, overlay=overlay)
        ranked_sensitivity.to_csv(directory / ("ranking_" + sample + "_" + overlay + ".csv"), index=False)
        sensitivities[sample + "_" + overlay] = len(ranked_sensitivity)
    write_one_page(directory / "report.pdf", labels, results[0]["metrics"], identities, current, top, bottom)
    _write(directory / "report_configuration.json", _json_bytes({
        "primary_pdf_pages": 1, "page_inches": PAGE_INCHES, "page": "A2 landscape",
        "sharpe_color_limit": [-2, 2], "bubble_area_points_squared_at_10pct_excess_volatility": 45,
        "size_mapping": "area, not radius; page-layout rescaling only",
        "primary_panel": "own_life/all/base/funded_total_return",
    }))
    _write(directory / "remaining_decisions.json", _json_bytes({
        "blocking_15_non_usd_lines": "Approve FX fixing and maximum quote age. Recommended: same-date ECB reference "
                                    "published about 16:00 Europe/Berlin, GBP cross at the same clock; no future quote/fill. "
                                    "Recommend a 2-hour maximum age at each native close; proposal only, not approved.",
        "not_blocking_this_report": "Commodity/currency index identities and return conventions; eToro/investment "
                                    "eligibility and owner investment selection remain unverified, not fabricated.",
    }))
    pivot = results[0]["metrics"].query("sample == 'own_life' and overlay == 'all' and variant == 'base'").pivot(
        index="instrument_id", columns="regime", values="sharpe")
    table = identities[["instrument_id", "display_label", "ticker"]].merge(pivot, on="instrument_id", how="left")
    _write(directory / "index.html", (
        '<!doctype html><html><head><meta charset="utf-8"><title>Actual macro ETF research</title>'
        '<style>body{font:16px system-ui;margin:2rem;color:#17324d}table{border-collapse:collapse}'
        'td,th{padding:.5rem;border:1px solid #ddd}object{width:100%;height:85vh}</style></head><body>'
        f'<h1>{html.escape(current["regime"].replace("_"," ").title())} / '
        f'{"Stressed" if current["stressed"] else "Calm"}</h1>'
        f'<p>As of {html.escape(current["as_of_utc"])}. Actual proposed research only, not investment approval.</p>'
        '<p><a href="report.pdf">Primary ONE-PAGE A2 landscape PDF</a> | '
        '<a href="metrics.csv">Metrics</a> | <a href="identities.csv">Identities</a> | '
        '<a href="coverage.csv">Coverage</a></p><object data="report.pdf" type="application/pdf">'
        '<a href="report.pdf">Open the rendered PDF</a></object>'
        '<h2>Actual own-life conditional Sharpe</h2><p>Missing = unavailable; sample flags in metrics.csv.</p>'
        + table.to_html(index=False, na_rep="Unavailable", float_format=lambda value: f"{value:.2f}")
        + '</body></html>\n').encode())
    _write(directory / "pending_visual_review.json", _json_bytes({
        "status": "ACTUAL_REPORT_REPLAYED_AWAITING_VISUAL_SEAL", "synthetic": False,
        "as_of_utc": current["as_of_utc"], "eligible_current_regime": len(ranked),
        "top_ids": list(top.instrument_id), "bottom_ids": list(bottom.instrument_id),
        "sensitivity_eligible_counts": sensitivities,
        "diagnostic_manifest_sha256": sha256(DIAGNOSTIC / "manifest.json"),
    }))
    print("FINAL_PDF", directory / "report.pdf", flush=True)
    return directory


def seal_actual(directory):
    directory = Path(directory)
    if (directory / "SEALED.json").exists():
        return verify_run(directory)
    visual = json.loads((directory / "visual_review.json").read_text())
    if visual.get("all_pages_and_charts_checked") is not True or visual.get("pages") != 1:
        raise ValueError("Genuine one-page visual review is required")
    original = verify_run(DIAGNOSTIC)
    for name in ("spec.py", "data.py", "marketregime.py", "run.py"):
        if sha256(PACKAGE / name) != sha256(DIAGNOSTIC / "code/research/market_regime" / name):
            raise ValueError("Accepted detector changed")
    summary = json.loads((directory / "live_snapshot/summary.json").read_text())
    versions = pd.read_parquet(directory / "live_snapshot/inputs.parquet")
    cutoff = pd.Timestamp(summary["as_of_utc"])
    if not versions.live_available_ts.lt(cutoff).all() or not versions.first_seen_at.lt(cutoff).all():
        raise ValueError("An as-of input was first seen or available after cutoff")
    genuine = versions.original_pit_reliable.eq(True)
    if (versions.loc[genuine, "usable_ts"] < versions.loc[genuine, "original_availability_ts"]).any():
        raise ValueError("A genuine PIT release was moved earlier")
    schedule = pd.read_parquet(directory / "live_snapshot/schedule.parquet")
    schedule.attrs["age_calendar"] = pd.DatetimeIndex(pd.read_parquet(directory / "inputs/age_calendar.parquet").date)
    prior = pd.read_parquet(directory / "live_snapshot/prior_scores.parquet")
    replay = continue_state(prior, detect(versions, schedule)["labels"])
    stored = pd.read_parquet(directory / "live_snapshot/assessment.parquet")
    columns = ["G", "I", "S", "G_mean63", "regime_raw", "regime", "stressed", "valid",
               "active_input_identities", "live_inputs", "input_cutoff", "input_usable_cutoff"]
    pd.testing.assert_frame_equal(replay[columns], stored[columns], check_exact=True)
    _write(directory / "current_replay_verification.json", _json_bytes({
        "saved_input_current_state_byte_values_identical": True,
        "first_seen_and_live_availability_strictly_before_cutoff": True,
        "genuine_pit_releases_never_earlier": True,
        "historical_initialization_non_pit": True,
    }))
    (directory / "pending_visual_review.json").unlink()
    files = sorted(path for path in directory.rglob("*") if path.is_file())
    artifacts = {str(path.relative_to(directory)): sha256(path) for path in files}
    identities = pd.read_csv(directory / "identities.csv")
    measured = int(identities.source_verified.sum()) if (directory / "methodology.json").exists() else int(
        identities.currency.eq("USD").sum())
    provenance = {
        "status": "ACTUAL_ONE_PAGE_RESEARCH_COMPLETE_WITH_LIMITATIONS",
        "synthetic": False, "as_of_utc": summary["as_of_utc"], "page": "A2 landscape", "pages": 1,
        "scope": f"38 main proposed research candidates; {measured} measured; {38-measured} unavailable; no investment approval",
        "methodology_version": PerformanceSpec().methodology_version,
        "spec_version": "1.2", "semantics": "1.2-S1", "performance_version": PerformanceSpec().version,
        "diagnostic_manifest_sha256": sha256(DIAGNOSTIC / "manifest.json"),
        "detector_spec_sha256": sha256(PACKAGE / "spec.py"),
        "accepted_labels_sha256": sha256(DIAGNOSTIC / "labels.parquet"),
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "git_branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip(),
        "source_inputs": {name: digest for name, digest in artifacts.items()
                          if name.startswith(("inputs/", "live_snapshot/"))},
        "code_sha256": {name: digest for name, digest in artifacts.items() if name.startswith("code/")},
        "artifacts": artifacts,
    }
    _write(directory / "manifest.json", _json_bytes(provenance))
    _write(directory / "SEALED.json", _json_bytes({
        "status": provenance["status"], "manifest_sha256": sha256(directory / "manifest.json")}))
    verify_run(directory)
    for path in directory.rglob("*"):
        if path.is_file():
            path.chmod(0o444)
    for path in sorted((p for p in directory.rglob("*") if p.is_dir()), reverse=True):
        path.chmod(0o555)
    directory.chmod(0o555)
    print("SEALED_ACTUAL_REPORT", directory, sha256(directory / "manifest.json"), flush=True)
    return provenance


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage")
    parser.add_argument("--validation")
    parser.add_argument("--seal")
    parser.add_argument("--out", default=str(PACKAGE / "actual_runs"))
    args = parser.parse_args()
    if args.seal:
        seal_actual(args.seal)
    elif args.stage and args.validation:
        print(finalize(args.stage, args.validation, args.out))
    else:
        parser.error("--stage and --validation, or --seal, required")
