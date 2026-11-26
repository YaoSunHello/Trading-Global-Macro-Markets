"""Serial monthly refresh and delivery orchestration; never substitutes old/fixture reports."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

from .spec import INPUTS, REGIMES

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "config/market_regime_monthly.json"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve(path):
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def write_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    os.replace(temporary, path)


def report_period(month=None, *, now=None, allow_partial=False):
    now = now or datetime.now(timezone.utc)
    if month is None:
        year, number = (now.year - 1, 12) if now.month == 1 else (now.year, now.month - 1)
        month = f"{year:04d}-{number:02d}"
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("Month must be YYYY-MM")
    if month > now.strftime("%Y-%m"):
        raise ValueError("Future report month is not allowed")
    if month == now.strftime("%Y-%m") and not allow_partial:
        raise ValueError("Current month is incomplete; use --allow-partial-month for a dated preview")
    return month


def readiness(config):
    """No network, database access or output writes during setup checks."""
    issues = []
    for key in ("universe", "approvals"):
        if not config.get(key) or not resolve(config[key]).is_file():
            issues.append(f"{key}: supply the final approved {key} JSON path")
    if config.get("universe") and resolve(config["universe"]).is_file():
        try:
            from .performance_spec import load_universe
            load_universe(resolve(config["universe"]), empirical=True)
        except (ValueError, TypeError, KeyError) as error:
            issues.append(f"universe: {error}")
    if all(config.get(k) and resolve(config[k]).is_file() for k in ("universe", "approvals")):
        try:
            from .performance_run import validate_approvals
            validate_approvals(resolve(config["approvals"]), resolve(config["universe"]),
                               resolve(config["accepted_diagnostic"]))
        except (ValueError, TypeError, KeyError, FileNotFoundError) as error:
            issues.append(f"approval evidence: {error}")
    for key in ("snapshot_command", "report_command"):
        command = config.get(key)
        if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
            issues.append(f"{key}: engineer must connect the live snapshot / final one-page exporter")
    if importlib.util.find_spec("pypdf") is None:
        issues.append("PDF validation dependency: install pypdf (see .[monthly-report])")
    return issues


def required_series(universe):
    series = {i.series_id for i in INPUTS}
    for row in [*universe["instruments"], universe["benchmark"]]:
        for key in ("price_series_id", "distribution_series_id", "fx_series_id"):
            if row.get(key):
                series.add(row[key])
    return sorted(series)


@contextmanager
def run_lock(path):
    with Path(path).open("a+") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("A monthly run is already active; no second refresh started") from error
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def run_command(argv, log, *, values=None):
    argv = [arg.format_map(values or {}) for arg in argv]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + str(ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    with Path(log).open("w") as stream:
        # Deliberately no shell: workspace paths/spaces remain single arguments.
        result = subprocess.run(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f"Stage failed (exit {result.returncode}); inspect {Path(log).name}")


def validate_snapshot(directory, as_of):
    import pandas as pd
    directory = Path(directory)
    path = directory / "live_snapshot.json"
    receipt = json.loads(path.read_text())
    if pd.Timestamp(receipt["as_of"]) != pd.Timestamp(as_of):
        raise ValueError("Live snapshot as-of differs from the actual monthly-run cutoff")
    if receipt.get("synthetic") is not False:
        raise ValueError("Live snapshot must explicitly exclude synthetic data")
    if receipt.get("status") != "available" or receipt.get("regime") not in REGIMES[1:]:
        raise ValueError("Fresh current regime unavailable; no final allocation report published")
    if receipt.get("stale") is not False:
        raise ValueError("Current regime is stale or freshness was not verified")
    if receipt.get("detector_version") != "1.2" or receipt.get("semantics") != "1.2-S1":
        raise ValueError("Monthly automation needs a reviewed migration for a detector change")
    proof = directory / "live_consumed_inputs.parquet"
    if receipt.get("consumed_inputs_sha256") != digest(proof):
        raise ValueError("Live consumed-input snapshot hash mismatch")
    f = pd.read_parquet(proof)
    if f.empty or not {"known_at", "usable_ts", "series_id"}.issubset(f.columns):
        raise ValueError("Live snapshot needs consumed inputs with known_at and usable_ts provenance")
    cutoff = pd.Timestamp(as_of)
    for col in ("known_at", "usable_ts"):
        times = pd.to_datetime(f[col], utc=True)
        if times.isna().any() or (times > cutoff).any():
            raise ValueError(f"Look-ahead or missing {col} in the live input snapshot")
    return receipt


def validate_delivery(directory, *, month, as_of):
    from pypdf import PdfReader
    directory = Path(directory)
    receipt = json.loads((directory / "delivery.json").read_text())
    if receipt.get("status") != "empirical" or receipt.get("synthetic") is not False:
        raise ValueError("Exporter did not produce an actual-data report")
    if receipt.get("report_month") != month or receipt.get("as_of") != as_of:
        raise ValueError("Report period/as-of does not match this monthly run")
    for name in ("report.pdf", "metrics.csv", "rankings.json", "identities.csv"):
        path = directory / name
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing delivery artifact: {name}")
    if len(PdfReader(directory / "report.pdf").pages) != 1:
        raise ValueError("Primary report must be exactly one page")
    ranks = json.loads((directory / "rankings.json").read_text())
    top, bottom = ranks.get("top", []), ranks.get("bottom", [])
    ids = [r["instrument_id"] for r in [*top, *bottom]]
    if len(top) > 5 or len(bottom) > 5 or len(set(ids)) != len(ids):
        raise ValueError("Top/bottom lists must be disjoint and contain at most five assets each")
    if (len(top) < 5 or len(bottom) < 5) and not ranks.get("shortfall_reason"):
        raise ValueError("A short ranking list needs an explicit evidence/coverage explanation")
    return receipt


def run_monthly(config, *, month, offline=False, rerun=False):
    issues = readiness(config)
    if issues:
        raise ValueError("Setup incomplete:\n- " + "\n- ".join(issues))
    out = resolve(config.get("output", "research/market_regime/monthly_runs"))
    out.mkdir(parents=True, exist_ok=True)
    with run_lock(out / ".monthly.lock"):
        if not rerun:
            for path in out.glob(f"{month}/*/status.json"):
                if json.loads(path.read_text()).get("status") == "complete":
                    raise ValueError("This month already has a complete report; use --rerun for a new immutable revision")
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        directory = out / month / run_id
        directory.mkdir(parents=True)
        status = {"status": "running", "report_month": month, "run_id": run_id,
                  "refresh": "skipped_explicit_offline" if offline else "requested",
                  "started_at": datetime.now(timezone.utc).isoformat()}
        write_json(directory / "status.json", status)
        try:
            write_json(directory / "config.json", config)
            for key in ("universe", "approvals"):
                shutil.copyfile(resolve(config[key]), directory / f"{key}.json")
            # Stages use frozen copies, not a mutable universe changed mid-run.
            universe = json.loads((directory / "universe.json").read_text())
            if not offline:
                series = required_series(universe)
                prefix = [sys.executable, "-m", "macrodb.cli"]
                run_command([*prefix, "ingest", "--include-disabled", "--series", *series], directory / "01-refresh.log")
                run_command([*prefix, "build-silver", "--series", *series], directory / "02-silver.log")
                run_command([*prefix, "report", "--series", *series], directory / "03-quality.log")
            # Refreshes happen BEFORE this cutoff. Never backdate this to month-end.
            as_of = datetime.now(timezone.utc).isoformat()
            values = {"python": sys.executable, "month": month, "as_of": as_of,
                      "run_dir": str(directory), "universe": str(directory / "universe.json"),
                      "approvals": str(directory / "approvals.json"),
                      "accepted_diagnostic": str(resolve(config["accepted_diagnostic"]))}
            write_json(directory / "cutoff.json", {"as_of": as_of, "report_month": month})
            run_command(config["snapshot_command"], directory / "04-live-snapshot.log", values=values)
            snapshot = validate_snapshot(directory, as_of)
            run_command(config["report_command"], directory / "05-report.log", values=values)
            validate_delivery(directory, month=month, as_of=as_of)
            status.update(status="complete", as_of=as_of, regime=snapshot["regime"],
                          completed_at=datetime.now(timezone.utc).isoformat())
            write_json(directory / "status.json", status)
            write_json(directory / "manifest.json", {"artifacts": {
                str(p.relative_to(directory)): digest(p) for p in sorted(directory.rglob("*")) if p.is_file()}})
            for p in directory.rglob("*"):
                if p.is_file():
                    p.chmod(0o444)
            latest = out / "latest.pdf.tmp"
            shutil.copyfile(directory / "report.pdf", latest)
            os.replace(latest, out / "latest.pdf")
            write_json(out / "latest.json", {**status, "report": str(directory / "report.pdf")})
            return directory
        except Exception as error:
            status.update(status="failed", error=str(error), failed_at=datetime.now(timezone.utc).isoformat())
            write_json(directory / "status.json", status)
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description="Monthly actual-data market-regime reporting; no synthetic fallback")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--month", help="YYYY-MM; configured actual research defaults to current month-to-date (UTC)")
    parser.add_argument("--allow-partial-month", action="store_true")
    parser.add_argument("--check", action="store_true", help="Read-only setup check; no downloads or writes")
    parser.add_argument("--offline", action="store_true", help="Explicitly skip refresh; live freshness checks still apply")
    parser.add_argument("--rerun", action="store_true", help="New revision for an already completed month; never overwrite")
    args = parser.parse_args(argv)
    try:
        config = json.loads(resolve(args.config).read_text())
        if config.get("backend") == "actual-research":
            from .monthly_delivery import run, setup_issues
            # A plain invocation is today's current month-to-date report. Every
            # invocation creates a dated revision; tomorrow needs no extra flags.
            month = report_period(args.month or datetime.now(timezone.utc).strftime("%Y-%m"),
                                  allow_partial=args.allow_partial_month or args.month is None)
            if args.check:
                issues = setup_issues(config)
                print(json.dumps({"report_month": month, "ready": not issues,
                                  "scope": "actual partial research, not investment approval", "issues": issues}, indent=2))
                return 2 if issues else 0
            print(run(config, month=month, offline=args.offline))
            return 0
        month = report_period(args.month, allow_partial=args.allow_partial_month)
        if args.check:
            issues = readiness(config)
            print(json.dumps({"report_month": month, "ready": not issues, "issues": issues}, indent=2))
            return 2 if issues else 0
        print(run_monthly(config, month=month, offline=args.offline, rerun=args.rerun))
        return 0
    except (ValueError, RuntimeError, FileNotFoundError, KeyError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
