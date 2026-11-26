"""Synthetic pipeline now; empirical computation requires explicit, hash-bound approvals."""
import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
import html
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

import numpy as np
import pandas as pd

from .analysis import analyze
from .performance_data import load_central_inputs, risk_free_events
from .performance_plot import write_heatmaps
from .performance_spec import Instrument, PerformanceSpec, load_universe
from .run import ROOT, PACKAGE, _json_bytes, _write, sha256, verify_run
from .spec import REGIMES

DIAGNOSTIC = PACKAGE / "runs/20261125T165047Z-d6d97513"
ADDENDUM = ROOT / "docs/MARKET_REGIME_PERFORMANCE_ADDENDUM.md"


def validate_approvals(path, universe_path, diagnostic, spec=PerformanceSpec()):
    record = json.loads(Path(path).read_text())
    m5, universe, method = (record.get(name, {}) for name in ("m5", "universe", "methodology"))
    if m5.get("verdict") not in {"Accepted", "Accepted with limitations"}:
        raise ValueError("M5 researcher acceptance is pending")
    if universe.get("approved") is not True:
        raise ValueError("Owner universe approval is pending")
    if method.get("status") != "approved" or method.get("version") != spec.methodology_version:
        raise ValueError("Mixed-market methodology approval is pending")
    for item in (m5, universe, method):
        if not item.get("approved_by") or not item.get("approved_at"):
            raise ValueError("Named and dated approval evidence required")
    if universe.get("universe_sha256") != sha256(universe_path):
        raise ValueError("Approval does not match this exact universe")
    if m5.get("diagnostic_manifest_sha256") != sha256(Path(diagnostic) / "manifest.json"):
        raise ValueError("M5 acceptance refers to a different diagnostic")
    for item in (m5, method):
        evidence = Path(item.get("evidence_path", ""))
        if not evidence.is_absolute():
            evidence = ROOT / evidence
        if not evidence.is_file() or sha256(evidence) != item.get("evidence_sha256"):
            raise ValueError("Approval evidence hash mismatch")
        text = evidence.read_text()
        if item is m5:
            verdict = re.search(r"^\|\s*\*\*Verdict\*\*\s*\|\s*\*\*(Accepted(?: with limitations)?)\*\*",
                                text, re.M | re.I)
            if not verdict or verdict.group(1).lower() != m5["verdict"].lower():
                raise ValueError("Researcher evidence has no matching M5 acceptance verdict")
        elif "DRAFT" in text.splitlines()[0].upper():
            raise ValueError("Performance methodology remains draft")
    if method.get("performance_spec_sha256") != sha256(PACKAGE / "performance_spec.py"):
        raise ValueError("Methodology approval does not bind this performance specification")
    manifest = verify_run(diagnostic)
    if manifest.get("spec_version") != spec.detector_version or manifest.get("semantics") != spec.detector_semantics:
        raise ValueError("Unexpected detector version; no substitution")
    return record


def synthetic_inputs(n=2000):
    """Internally generated numbers only; never reads candidate or market observations."""
    import exchange_calendars as xcals
    spec = PerformanceSpec()
    full = xcals.get_calendar("XNYS", start="2017-01-01", end="2030-01-01").schedule
    schedule = full.loc["2018-01-01":].iloc[:n].copy()
    x = np.arange(n)
    labels = pd.DataFrame({
        "regime": np.array(REGIMES[1:])[(x // 40) % 5],
        "stressed": (x // 17) % 3 == 0, "valid": True, "reduced": False,
        "live_inputs": '["SPX.close"]',
    }, index=schedule.index)
    common = dict(asset_class="Synthetic equities", sub_asset_class="Fixture",
                  inception="2000-01-01", listing_start="2018-01-01",
                  owner_decision="synthetic_only", eligibility="synthetic_only",
                  currency="USD", calendar="XNYS", mapping_rule="xnys_clock",
                  close_time_source="exchange_calendars synthetic-grid use only", circularity="none")
    us = Instrument("SYNTH_US", "Generated USD accumulating fund", return_kind="fund_total_return",
                    price_series_id="SYNTH_US.adj_close",
                    **{**common, "circularity": "direct", "excluded_inputs": ("SPX.close",)})
    gbp = Instrument("SYNTH_GBP", "Generated pence trading line", return_kind="fund_total_return",
                     price_series_id="SYNTH_GBP.adj_close", quote_scale=100,
                     fx_series_id="SYNTH_GBPUSD", fx_direction="usd_per_local", timezone="Europe/London",
                     **{**common, "currency": "GBP", "calendar": "XLON", "mapping_rule": "native_hold",
                        "listing_start": "2019-01-02", "circularity": "indirect"})
    er = Instrument("SYNTH_ER", "Generated futures excess-return index", return_kind="index_excess_return",
                    price_series_id="SYNTH_ER.level", **{**common, "asset_class": "Synthetic excess index",
                                                        "collateral": "not_included"})
    price = Instrument("SYNTH_PRICE", "Generated non-investable price index", return_kind="price_index",
                       price_series_id="SYNTH_PRICE.level",
                       **{**common, "asset_class": "Synthetic price index", "collateral": "none"})
    benchmark = Instrument("SYNTH_BENCH", "Generated analytical benchmark, NOT SPY data",
                           return_kind="fund_total_return", price_series_id="SYNTH_BENCH.adj_close",
                           **{**common, "role": "benchmark"})
    rng = np.random.default_rng(20261125)
    returns = .0003 + rng.normal(0, .009, n)
    def frame(s, r, scale=100):
        return pd.DataFrame({"observation_date": s.index, "close_ts": s["close"].to_numpy(),
                             "level": scale * np.exp(np.cumsum(r))})
    prices = {
        us.instrument_id: frame(schedule, returns + rng.normal(0, .003, n)),
        er.instrument_id: frame(schedule, rng.normal(.0001, .011, n)),
        price.instrument_id: frame(schedule, rng.normal(0, .012, n)),
    }
    native = xcals.get_calendar("XLON", start="2019-01-01", end=schedule.index[-1]).schedule.loc[
        "2019-01-02":schedule.index[-1]]
    prices[gbp.instrument_id] = frame(native, rng.normal(.0002, .008, len(native)), 10000)
    fx = {gbp.instrument_id: pd.DataFrame({
        "quote_ts": native["close"].to_numpy(), "value": 1.25 * np.exp(np.cumsum(rng.normal(0, .001, len(native))))})}
    rf = pd.DataFrame({"usable_ts": schedule.open - pd.Timedelta(minutes=1),
                       "discount_decimal": .03 + .005 * np.sin(x / 50)})
    benchmark_prices = frame(schedule, returns)
    def relabel(excluded):
        if tuple(excluded) != ("SPX.close",):
            raise ValueError("Unexpected synthetic exclusion")
        alternative = labels.copy()
        alternative["regime"] = np.array(REGIMES[1:])[((x // 40) + 1) % 5]
        alternative["live_inputs"] = "[]"
        return alternative
    instruments = (us, gbp, er, price)
    universe = {"status": "SYNTHETIC_ONLY_NOT_APPROVED", "version": "generated-fixtures-1",
                "instruments": [asdict(i) for i in instruments], "benchmark": asdict(benchmark)}
    return universe, instruments, benchmark, prices, fx, labels, schedule, rf.reset_index(drop=True), \
        full.index, benchmark_prices, relabel, spec


def _parquet(path, frame, *, index=False):
    f = frame.copy(deep=False)
    f.attrs = {}
    f.to_parquet(path, index=index, compression="zstd")


def save_performance_run(out, universe, instruments, benchmark, prices, fx, labels, schedule,
                         rf, age_calendar, benchmark_prices, relabel, *, spec=PerformanceSpec(),
                         synthetic, approvals=None, source_provenance=None, diagnostic=DIAGNOSTIC,
                         run_id=None, render_plots=True, universe_path=None, approvals_path=None,
                         test_evidence=None):
    if not synthetic:
        if spec != PerformanceSpec():
            raise ValueError("Empirical parameters must match the approved, versioned performance defaults")
        if not universe_path or not approvals_path:
            raise ValueError("Empirical saves require the original universe and approval evidence paths")
        approvals = validate_approvals(approvals_path, universe_path, diagnostic, spec)
        approved_doc, approved_instruments, approved_benchmark = load_universe(universe_path)
        if (universe != approved_doc or tuple(instruments) != approved_instruments or
                benchmark != approved_benchmark):
            raise ValueError("Empirical inputs differ from the approved universe")
    for instrument in (*instruments, benchmark):
        instrument.validate()
    run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    if Path(run_id).name != run_id or run_id in (".", ".."):
        raise ValueError("Invalid run id")
    directory = Path(out) / run_id
    directory.mkdir(parents=True, exist_ok=False)
    _write(directory / "started.json", _json_bytes({"synthetic": synthetic, "run_id": run_id}))
    try:
        _write(directory / "universe.json", _json_bytes(universe))
        _write(directory / "performance_spec.json", _json_bytes(spec.configuration()))
        if test_evidence:
            _write(directory / "acceptance_tests.txt", Path(test_evidence).read_bytes())
        if approvals:
            _write(directory / "approvals.json", _json_bytes(approvals))
            for name in ("m5", "methodology"):
                evidence = Path(approvals[name]["evidence_path"])
                if not evidence.is_absolute():
                    evidence = ROOT / evidence
                _write(directory / f"{name}_approval_evidence.txt", evidence.read_bytes())
        inputs = directory / "inputs"
        inputs.mkdir()
        for instrument in instruments:
            _parquet(inputs / f"{instrument.instrument_id}_prices.parquet", prices[instrument.instrument_id])
            if instrument.instrument_id in fx:
                _parquet(inputs / f"{instrument.instrument_id}_fx.parquet", fx[instrument.instrument_id])
            if source_provenance and instrument.instrument_id in source_provenance:
                _parquet(inputs / f"{instrument.instrument_id}_central_provenance.parquet",
                         source_provenance[instrument.instrument_id])
        _parquet(inputs / "benchmark.parquet", benchmark_prices)
        if source_provenance and benchmark.instrument_id in source_provenance:
            _parquet(inputs / "benchmark_central_provenance.parquet", source_provenance[benchmark.instrument_id])
        _parquet(inputs / "labels.parquet", labels, index=True)
        _parquet(inputs / "schedule.parquet", schedule, index=True)
        _parquet(inputs / "risk_free.parquet", rf)
        _parquet(inputs / "age_calendar.parquet", pd.DataFrame({"date": age_calendar}))
        exclusions = sorted({tuple(sorted(i.excluded_inputs)) for i in instruments
                             if i.circularity in {"direct", "proxy_direct"}})
        alternate_labels, exclusion_files = {}, []
        if exclusions and relabel is None:
            raise ValueError("Direct circularity requires an actual exclusion/relabel callback")
        for number, excluded in enumerate(exclusions):
            alternate_labels[excluded] = relabel(excluded)
            filename = f"labels_ex_own_{number:02d}.parquet"
            _parquet(inputs / filename, alternate_labels[excluded], index=True)
            exclusion_files.append({"excluded_inputs": excluded, "labels_file": filename})
        _write(inputs / "exclusions.json", _json_bytes(exclusion_files))
        def frozen_relabel(excluded):
            return alternate_labels[tuple(sorted(excluded))]
        code = directory / "code"
        code.mkdir()
        paths = [*sorted(PACKAGE.glob("*.py")),
                 ROOT / "tests/test_market_performance.py"]
        for path in paths:
            _write(code / path.name, path.read_bytes())
        if ADDENDUM.exists():
            _write(directory / "methodology_addendum.md", ADDENDUM.read_bytes())
        tables = {}
        for lag in (0, 1):
            print(f"{run_id}: {'SYNTHETIC' if synthetic else 'approved empirical'} lag={lag}", flush=True)
            result = analyze(instruments, prices, fx, labels, schedule, rf, age_calendar,
                             benchmark, benchmark_prices, relabel=frozen_relabel,
                             spec=replace(spec, extra_execution_sessions=lag))
            for name, frame in result.items():
                tables.setdefault(name, []).append(frame.assign(execution_lag=lag))
        table_dir = directory / "tables"
        table_dir.mkdir()
        combined = {name: pd.concat(frames, ignore_index=True) for name, frames in tables.items()}
        for name, frame in combined.items():
            _parquet(table_dir / (name + ".parquet"), frame)
            if name != "intervals":
                _write(table_dir / (name + ".csv"), frame.to_csv(index=False, float_format="%.17g",
                                                               lineterminator="\n").encode())
        chart_files = write_heatmaps(directory / "plots",
                                     combined["metrics"][combined["metrics"].execution_lag.eq(0)],
                                     instruments, run_id=run_id, synthetic=synthetic, spec=spec) if render_plots else []
        if not synthetic:
            from .performance_report import write_performance_pdf
            write_performance_pdf(directory, labels, instruments, combined, chart_files)
        metrics_bytes = combined["metrics"].to_csv(index=False, float_format="%.17g", lineterminator="\n").encode()
        _write(directory / "metrics.csv", metrics_bytes)
        summary = {
            "status": "SYNTHETIC_ONLY_NOT_EMPIRICAL" if synthetic else "APPROVED_EMPIRICAL_PERFORMANCE",
            "run_id": run_id, "synthetic": synthetic, "performance_spec_version": spec.version,
            "detector_version_unchanged": spec.detector_version, "detector_semantics": spec.detector_semantics,
            "real_instruments_analyzed": 0 if synthetic else len(instruments),
            "label_source": "internally generated synthetic labels, NOT detector output" if synthetic else str(diagnostic),
            "circularity_variants": sorted(combined["metrics"].variant.unique()),
            "execution_lags_reported_not_selected": [0, 1],
            "common_windows": json.loads(combined["windows"].to_json(orient="records", date_format="iso")),
            "chart_skill": "dataviz unavailable; standard matplotlib fallback",
            "limitations": [
                "Descriptive conditional buy-and-hold returns, not a trading strategy or forecast.",
                "252 native intervals/year assumption; non-US labels can repeat.",
                "250 unique governing labels and three independent persisted episodes minimum.",
                "Non-US alpha is unavailable without exact UTC SPY endpoint prices.",
                "Stationary bootstrap concatenates cell days: approximate dependence interval.",
                "Spot/price index changes and futures ER panels are not funded ETF returns.",
                "Reconstructed detector market history is NOT PIT; adjusted prices can be restated.",
                "Regime names describe relative market impulses, not CPI levels or official recessions.",
                "Detector threshold sensitivities change 8-16% of sessions; none was selected from performance.",
                "Equity ex-own relabels reduce but cannot remove own-trend circularity.",
                "No 2008 empirical labels or measured 2008 regime performance.",
            ],
        }
        _write(directory / "summary.json", _json_bytes(summary))
        title = "SYNTHETIC FIXTURE - NOT EMPIRICAL RESULTS" if synthetic else "Approved conditional-performance run"
        body = (f"<!doctype html><html><head><meta charset='utf-8'><title>{title}</title>"
                "<style>body{font:16px system-ui;margin:2rem;max-width:1400px}table{border-collapse:collapse}"
                "td,th{padding:.4rem;border:1px solid #ccc}img{max-width:100%}</style></head><body><h1>{title}</h1>"
                f"<p>{html.escape(run_id)}; performance {spec.version}; detector v1.2 unchanged.</p>"
                "<p>Use tables/metrics.csv for counts, dates, insufficient-cell and benchmark-matching flags. "
                "No cross-definition rankings. Base and ex-own panels are retained. "
                "One extra execution session is a reported robustness run, not selected.</p>"
                + ("<p><a href='report.pdf'>Primary rendered PDF report</a> | "
                   "<a href='identities.csv'>Supporting instrument identities</a></p>" if not synthetic else "")
                + "".join(f"<p>{html.escape(x)}</p>" for x in summary["limitations"])
                + combined["coverage"].to_html(index=False, escape=True)
                + "".join(f"<h2>{html.escape(name)}</h2><img style='max-width:100%' src='plots/{name}'>"
                          for name in chart_files) + "</body></html>")
        _write(directory / "report.html", body.encode())
        packages = {name: importlib.metadata.version(name) for name in (
            "numpy", "pandas", "pyarrow", "matplotlib", "exchange-calendars")}
        provenance = {
            "run_id": run_id, "synthetic": synthetic, "status": summary["status"],
            "performance_spec_version": spec.version, "detector_version": "1.2",
            "python": sys.version, "packages": packages,
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "code_is_uncommitted": True, "approved_universe": not synthetic,
            "diagnostic_manifest_sha256": sha256(Path(diagnostic) / "manifest.json"),
            "input_hashes": {p.name: sha256(p) for p in sorted(inputs.iterdir()) if p.is_file()},
            "spec_sha256": sha256(directory / "performance_spec.json"),
            "universe_sha256": sha256(directory / "universe.json"),
            "code_hashes": {p.name: sha256(p) for p in sorted(code.glob("*"))},
            "artifacts": {str(p.relative_to(directory)): sha256(p) for p in sorted(directory.rglob("*")) if p.is_file()},
        }
        _write(directory / "manifest.json", _json_bytes(provenance))
        _write(directory / "SEALED.json", _json_bytes({
            "status": summary["status"], "manifest_sha256": sha256(directory / "manifest.json")}))
        for p in directory.rglob("*"):
            if p.is_file():
                p.chmod(0o444)
        for p in sorted((p for p in directory.rglob("*") if p.is_dir()), reverse=True):
            p.chmod(0o555)
        directory.chmod(0o555)
        verify_run(directory)
        print(f"SEALED {directory} {sha256(directory / 'manifest.json')}", flush=True)
        return directory
    except Exception as error:
        if not (directory / "SEALED.json").exists():
            _write(directory / "failure.json", _json_bytes({"status": "FAILED_UNSEALED", "error": repr(error)}))
        raise


def run_empirical(universe_path, approvals_path, out, *, diagnostic=DIAGNOSTIC, run_id=None):
    spec = PerformanceSpec()
    universe, instruments, benchmark = load_universe(universe_path, empirical=True)
    approvals = validate_approvals(approvals_path, universe_path, diagnostic, spec)
    # No central prices or actual returns are read until every gate above passes.
    for name in ("spec.py", "marketregime.py", "data.py", "run.py"):
        if sha256(PACKAGE / name) != sha256(Path(diagnostic) / "code/research/market_regime" / name):
            raise ValueError("Detector code changed; refuse to re-label against a different implementation")
    labels = pd.read_parquet(Path(diagnostic) / "labels.parquet")
    schedule = pd.read_parquet(Path(diagnostic) / "xnys_schedule.parquet")
    age = pd.DatetimeIndex(pd.read_parquet(Path(diagnostic) / "xnys_age_dates.parquet").date)
    schedule.attrs["age_calendar"] = age
    versions = pd.read_parquet(Path(diagnostic) / "inputs.parquet")
    from .marketregime import detect
    from .spec import DetectorSpec
    rf = risk_free_events(versions)
    prices, fx, provenance = load_central_inputs(instruments, benchmark, end=str(schedule.index[-1].date()))
    def relabel(excluded):
        return detect(versions, schedule, DetectorSpec(), exclude=excluded)["labels"]
    return save_performance_run(
        out, universe, instruments, benchmark, prices, fx, labels, schedule, rf, age,
        prices[benchmark.instrument_id], relabel, synthetic=False, approvals=approvals,
        source_provenance=provenance, diagnostic=diagnostic, run_id=run_id,
        universe_path=universe_path, approvals_path=approvals_path)


def main():
    parser = argparse.ArgumentParser(description="Gated market-regime performance; synthetic fixtures allowed now")
    parser.add_argument("--synthetic", action="store_true", help="Generate internal fake data only; never reads market prices")
    parser.add_argument("--universe")
    parser.add_argument("--approvals")
    parser.add_argument("--out", default=str(PACKAGE / "performance_runs"))
    parser.add_argument("--verify")
    parser.add_argument("--run-id")
    parser.add_argument("--test-evidence", help="Saved acceptance-test output to snapshot in a synthetic run")
    args = parser.parse_args()
    if args.verify:
        verify_run(args.verify)
        print("Performance manifest and all artifact hashes match")
    elif args.synthetic:
        fixture = synthetic_inputs()
        universe, instruments, benchmark, prices, fx, labels, schedule, rf, age, bench, relabel, spec = fixture
        save_performance_run(args.out, universe, instruments, benchmark, prices, fx, labels, schedule,
                             rf, age, bench, relabel, spec=spec, synthetic=True, run_id=args.run_id,
                             test_evidence=args.test_evidence)
    else:
        if not args.universe or not args.approvals:
            parser.error("Empirical runs require --universe and --approvals; no approved defaults")
        run_empirical(args.universe, args.approvals, args.out, run_id=args.run_id)


if __name__ == "__main__":
    main()
