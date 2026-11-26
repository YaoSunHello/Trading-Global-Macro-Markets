"""Immutable M5 diagnostics only: no ETF returns, performance or parameter selection."""
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

import numpy as np
import pandas as pd

from .data import frame_digest, load_data
from .marketregime import classify, context_panel, detect
from .spec import DetectorSpec, FEATURES, REGIMES

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
COLORS = dict(zip(REGIMES, ["#aaaaaa", "#2a9d8f", "#e9c46a", "#e76f51", "#6a4c93", "#457b9d"]))
LIMITATIONS = (
    "Reconstructed market prices/rates are NOT point-in-time reliable; original clocks are preserved.",
    "Genuine PIT is never backdated. Brent's first archived backfilled curve is released 2011-04-07; "
    "its known native history initializes rolling features then, not earlier.",
    "2008 has no five-state labels under this archive. Report actual dates, not the expected 2005 start.",
    "Yahoo close is not dividend-adjusted, but historical split restatement remains possible.",
    "Continuous copper/gold futures have roll gaps. Rates/oil realized volatility proxy MOVE/OVX.",
    "Source gaps and explicit nulls remain visible. Missing context never changes labels.",
    "NBER recession shading is retrospective context only. No ETF performance has been computed.",
)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, default=str) + "\n").encode()


def _write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)


def label_bytes(labels):
    return labels.to_csv(index_label="date", float_format="%.17g", lineterminator="\n").encode()


def freeze_spec(directory, spec):
    directory = Path(directory)
    source = (PACKAGE / "spec.py").read_bytes()
    artifact = {
        "configuration": spec.configuration(),
        "spec_py_sha256": hashlib.sha256(source).hexdigest(),
        "guide_sha256": sha256(ROOT / "docs/MARKET_REGIME_IMPLEMENTATION_GUIDE.md"),
        "research_rules_sha256": sha256(ROOT / "docs/WILLER_RULE_CATALOG.md"),
        "research_semantics_sha256": sha256(PACKAGE / "research_semantics.json"),
        "limitations": LIMITATIONS,
    }
    for name, content in {"spec.py": source, "spec.json": _json_bytes(artifact),
                          "research_semantics.json": (PACKAGE / "research_semantics.json").read_bytes()}.items():
        target = directory / name
        if target.exists():
            if target.read_bytes() != content:
                raise FileExistsError(f"Frozen specification differs: {target}; do not overwrite")
        else:
            _write(target, content)
            target.chmod(0o444)
    return directory / "spec.json"


def _frame(path, frame, *, index=False):
    clean = frame.copy(deep=False)
    clean.attrs = {}
    clean.to_parquet(path, index=index, compression="zstd")


def episodes(labels, column="regime"):
    values = labels[column].astype("string").fillna("UNDEFINED")
    group = values.ne(values.shift()).fillna(True).cumsum()
    table = pd.DataFrame({"date": labels.index, "state": values.to_numpy(), "group": group.to_numpy()})
    return table.groupby("group", sort=False).agg(
        state=("state", "first"), start=("date", "first"), end=("date", "last"),
        sessions=("date", "size")).reset_index(drop=True)


def diagnostic_tables(labels, aligned, context):
    periods = episodes(labels)
    durations = periods.groupby("state").sessions.agg(["count", "min", "median", "mean", "max"])
    occupancy = labels.groupby(["regime", "stressed"], dropna=False).size().rename("sessions").reset_index()
    occupancy["fraction_all_sessions"] = occupancy.sessions / len(labels)
    rows = []
    for name in list(FEATURES) + ["g_equity", "g_cycdef_block", "g_cugold_block", "G", "I", "S"]:
        valid = labels[name].dropna()
        rows.append({"feature_or_axis": name, "first_valid": valid.index.min(),
                     "last_valid": valid.index.max(), "live_sessions": len(valid)})
    valid = labels[labels.valid]
    rows.append({"feature_or_axis": "label", "first_valid": valid.index.min(),
                 "last_valid": valid.index.max(), "live_sessions": len(valid)})
    reasons = pd.DataFrame(index=labels.index)
    reasons["growth_minimum"] = labels.growth_live_blocks.lt(2)
    reasons["inflation_minimum"] = labels.inflation_live_blocks.lt(2)
    reasons["stress_minimum"] = labels.stress_live_members.lt(3)
    reasons["G63_warmup"] = (~labels.valid & ~reasons.any(axis=1) & labels.G_mean63.isna())
    reasons["reason"] = reasons.apply(lambda r: ",".join(r.index[r]), axis=1)
    reasons = reasons.loc[~labels.valid]
    undefined = periods[periods.state.eq("UNDEFINED")].copy()
    undefined["reasons"] = [
        json.dumps(sorted(set(reasons.loc[r.start:r.end, "reason"]))) for r in undefined.itertuples()]
    undefined["missing_features"] = [
        json.dumps(sorted(aligned.loc[aligned.date.between(r.start, r.end) &
                                      aligned.input_status.ne("live"), "feature"].unique()))
        for r in undefined.itertuples()]
    tables = {"occupancy": occupancy, "episodes": periods, "durations": durations,
              "first_valid": pd.DataFrame(rows), "undefined_periods": undefined,
              "undefined_reasons": reasons, "feature_status_counts": aligned.groupby(
                  ["feature", "input_status"], dropna=False).size().rename("sessions").reset_index()}
    for column in ("regime_raw", "regime"):
        tables["transitions_" + column] = pd.crosstab(
            labels[column].shift().rename("from"), labels[column].rename("to")).reindex(
                index=REGIMES, columns=REGIMES, fill_value=0)
    tables["old_vix_crosstab"] = pd.crosstab(labels.regime, context.old_vix_regime, dropna=False)
    joint = labels.assign(joint=labels.regime + ":" + labels.stressed.astype("string").fillna("undefined"))
    tables["regime_stress_episodes"] = episodes(joint, "joint")
    tables["case_review"] = pd.concat([
        labels.join(context).loc[f"{year}-01-01":f"{year}-12-31"].assign(case_year=year)
        for year in (2008, 2020, 2022)])
    agreement = []
    for name in ("cpi_core_high", "cpi_headline_high"):
        available = context[name].notna() & labels.valid
        agree = context.loc[available, name].eq(labels.loc[available, "inflation_state"].eq("high"))
        agreement.append({"diagnostic": name, "sessions": int(available.sum()),
                          "agreement_fraction": agree.mean() if len(agree) else np.nan})
    tables["cpi_agreement"] = pd.DataFrame(agreement)
    return tables


def _plots(directory, labels, context, recession, tables, run_id):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    directory.mkdir()
    fig, axes = plt.subplots(4, 1, figsize=(16, 11), sharex=True)
    periods = tables["episodes"]
    for r in periods.itertuples():
        axes[0].axvspan(r.start, r.end + pd.Timedelta(days=1), color=COLORS[r.state], alpha=.3, lw=0)
    axes[0].plot(context.index, context.spx, color="black", lw=.65)
    axes[0].set(yscale="log", ylabel="SPX usable prior close")
    axes[0].legend(handles=[Patch(color=c, label=n) for n, c in COLORS.items()], ncol=3, fontsize=8)
    for ax, name in zip(axes[1:], ("G", "I", "S")):
        ax.plot(labels.index, labels[name], lw=.65)
        for threshold in ((2.,) if name == "S" else (-.25, .25)):
            ax.axhline(threshold, color="red", ls="--", lw=.65)
        ax.set_ylabel(name)
    if not recession.empty:
        for r in recession[recession.value.eq(1)].itertuples():
            start = pd.Timestamp(r.observation_date)
            end = start + pd.DateOffset(months=1)
            if end >= labels.index.min() and start <= labels.index.max():
                for ax in axes:
                    ax.axvspan(start, end, color="grey", alpha=.13, lw=0)
    fig.suptitle(f"v1.2 | {run_id} | reconstructed market history, NOT PIT | NBER retrospective shading")
    fig.tight_layout()
    fig.savefig(directory / "labels_axes.png", dpi=130)
    plt.close(fig)
    fig, axes = plt.subplots(3, 1, figsize=(16, 8), sharex=True)
    for ax, names in zip(axes, (["yield_2y", "yield_10y"], ["slope_2s10s"], ["usd"])):
        context[names].plot(ax=ax, lw=.7)
        ax.legend(loc="upper left")
    axes[1].axhline(0, color="grey", ls="--")
    fig.suptitle("Context only: original yields, derived 2s10s, selected USD (real vintage floor retained)")
    fig.tight_layout()
    fig.savefig(directory / "context.png", dpi=130)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    labels.loc[labels.valid, "regime"].value_counts().reindex(REGIMES[1:], fill_value=0).plot.bar(
        ax=axes[0], color=[COLORS[s] for s in REGIMES[1:]], title="Persisted-state occupancy")
    tables["durations"]["median"].reindex(REGIMES[1:]).plot.bar(
        ax=axes[1], title="Median contiguous episode (sessions)")
    fig.tight_layout()
    fig.savefig(directory / "occupancy_duration.png", dpi=130)
    plt.close(fig)


def seal(directory, provenance):
    directory = Path(directory)
    files = sorted(p for p in directory.rglob("*") if p.is_file())
    artifact_hashes = {str(p.relative_to(directory)): sha256(p) for p in files}
    _write(directory / "manifest.json", _json_bytes({**provenance, "artifacts": artifact_hashes}))
    _write(directory / "SEALED.json", _json_bytes({
        "status": "M5_AWAITING_RESEARCHER_LABEL_REVIEW",
        "manifest_sha256": sha256(directory / "manifest.json")}))
    for p in directory.rglob("*"):
        if p.is_file():
            p.chmod(0o444)
    for p in sorted((p for p in directory.rglob("*") if p.is_dir()), reverse=True):
        p.chmod(0o555)
    directory.chmod(0o555)
    return artifact_hashes


def verify_run(directory):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text())
    sealed = json.loads((directory / "SEALED.json").read_text())
    if sha256(directory / "manifest.json") != sealed["manifest_sha256"]:
        raise ValueError("Manifest seal mismatch")
    actual = {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file()}
    if actual != set(manifest["artifacts"]) | {"manifest.json", "SEALED.json"}:
        raise ValueError("Run file inventory changed")
    for name, digest in manifest["artifacts"].items():
        if sha256(directory / name) != digest:
            raise ValueError(f"Run artifact changed: {name}")
    return manifest


def study(out=None, *, acquisition, tests, start="2000-01-01", end=None, run_id=None):
    spec = DetectorSpec()
    acquisition = Path(acquisition)
    usd_selection = json.loads((acquisition / "usd_selection.json").read_text())
    frozen = freeze_spec(PACKAGE / "specifications" / spec.semantics, spec)
    run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    if Path(run_id).name != run_id or run_id in (".", ".."):
        raise ValueError("run_id must be one directory name")
    directory = Path(out or PACKAGE / "runs") / run_id
    directory.mkdir(parents=True, exist_ok=False)
    _write(directory / "started.json", _json_bytes({"run_id": run_id, "spec_version": spec.version}))
    try:
        print(f"RUN {directory}: loading central snapshots", flush=True)
        bundle = load_data(spec, start=start, end=end)
        if bundle.identities["source_calendars"] != usd_selection["source_calendar_sha256"]:
            raise ValueError("Source calendars changed after input verification")
        _frame(directory / "inputs.parquet", bundle.versions)
        _frame(directory / "xnys_schedule.parquet", bundle.schedule, index=True)
        _frame(directory / "xnys_age_dates.parquet", pd.DataFrame({
            "date": bundle.schedule.attrs["age_calendar"]}))
        _frame(directory / "source_calendars.parquet", bundle.calendar)
        _frame(directory / "input_exclusions.parquet", bundle.exclusions)
        _frame(directory / "bar_finality.parquet", bundle.finality)
        _frame(directory / "retrospective_recessions.parquet", bundle.recession)
        shutil.copytree(frozen.parent, directory / "specification")
        shutil.copytree(acquisition, directory / "acquisition")
        shutil.copyfile(tests, directory / "acceptance_tests.txt")
        source_files = [
            "research/market_regime/spec.py", "research/market_regime/data.py",
            "research/market_regime/marketregime.py", "research/market_regime/run.py",
            "research/market_regime/__main__.py", "research/market_regime/research_semantics.json",
            "src/macrodb/providers/yahoo.py", "src/macrodb/silver.py", "src/macrodb/refdata.py",
            "config/catalog.yaml", "tests/test_market_regime.py",
            "docs/MARKET_REGIME_IMPLEMENTATION_GUIDE.md", "docs/LABEL_REVIEW.md",
            "docs/WILLER_RULE_CATALOG.md",
        ]
        for name in source_files:
            target = directory / "code" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        print("Computing causal native features and context", flush=True)
        result = detect(bundle.versions, bundle.schedule, spec)
        labels = result["labels"]
        if not labels.valid.any():
            raise ValueError("No valid labels; preserve failed run for diagnosis")
        context, context_details = context_panel(bundle.versions, bundle.schedule,
                                                  usd_source=usd_selection["selected"], spec=spec)
        aligned = result["aligned_features"]
        live = aligned[aligned.input_status.eq("live")]
        if not (live.usable_ts < live.decision_ts).all():
            raise AssertionError("Detector used a release at/after decision open")
        context_live = context_details[context_details.input_status.eq("live")]
        if not (context_live.usable_ts < context_live.decision_ts).all():
            raise AssertionError("Context used a release at/after decision open")
        genuine = bundle.versions[bundle.versions.original_pit_reliable]
        if (genuine.usable_ts < genuine.original_availability_ts).any():
            raise AssertionError("Genuine PIT release moved earlier")
        first_bytes = label_bytes(labels)
        print("Checking independently recomputed label serialization", flush=True)
        second = detect(bundle.versions, bundle.schedule, spec)["labels"]
        if first_bytes != label_bytes(second):
            raise AssertionError("Repeated detector output is not byte-identical")
        _write(directory / "labels.csv", first_bytes)
        _frame(directory / "labels.parquet", labels, index=True)
        _frame(directory / "features.parquet", result["features"])
        _frame(directory / "aligned_features.parquet", aligned)
        _frame(directory / "context_details.parquet", context_details)
        _frame(directory / "context.parquet", context, index=True)
        daily = labels.join(context).assign(undefined=~labels.valid, spec_version=spec.version,
                                            availability_warning="reconstructed_market_history_NOT_PIT")
        _write(directory / "daily_panel.csv", label_bytes(daily))
        tables = diagnostic_tables(labels, aligned, context)
        tables_dir = directory / "tables"
        tables_dir.mkdir()
        for name, table in tables.items():
            _write(tables_dir / (name + ".csv"), table.to_csv(index=True, lineterminator="\n").encode())
        timing = pd.DataFrame({"decision_open": bundle.schedule.open,
                               "execution_close": bundle.schedule.close,
                               "paired_return_start_close": bundle.schedule.close,
                               "paired_return_end_close": bundle.schedule.close.shift(-1)})
        _write(directory / "label_timing.csv", label_bytes(timing))
        sensitivity_rows = []
        for field, values in (("dead_band", (.15, .35)), ("stress_threshold", (1.5, 3.))):
            for value in values:
                alternative = classify(labels, replace(spec, **{field: value}))
                name = f"{field}_{value:g}"
                selected = alternative[["regime_raw", "regime", "stressed", "valid"]]
                _write(tables_dir / ("sensitivity_" + name + ".csv"), label_bytes(selected))
                sensitivity_rows.append({
                    "parameter": field, "value": value, "selected": False,
                    "changed_regime_sessions": int(alternative.regime.ne(labels.regime).sum()),
                    "changed_stress_sessions": int(alternative.stressed.ne(labels.stressed).fillna(False).sum())})
        _write(tables_dir / "sensitivity_summary.csv", pd.DataFrame(sensitivity_rows).to_csv(index=False).encode())
        _plots(directory / "plots", labels, context, bundle.recession, tables, run_id)
        valid = labels[labels.valid]
        summary = {
            "run_id": run_id, "status": "M5_AWAITING_RESEARCHER_LABEL_REVIEW",
            "spec_version": spec.version, "semantics": spec.semantics,
            "first_label": valid.index[0], "last_label": valid.index[-1],
            "last_completed_session": labels.index[-1], "valid_sessions": len(valid),
            "undefined_sessions": int((~labels.valid).sum()),
            "raw_changes": int(labels.regime_raw.ne(labels.regime_raw.shift()).iloc[1:].sum()),
            "persisted_changes": int(labels.regime.ne(labels.regime.shift()).iloc[1:].sum()),
            "raw_vs_persisted_disagreements": int(labels.regime_raw.ne(labels.regime).sum()),
            "prepared_input_rows": len(bundle.versions), "input_hashes": bundle.identities,
            "spec_artifact_sha256": sha256(directory / "specification/spec.json"),
            "spec_py_sha256": sha256(directory / "specification/spec.py"),
            "labels_sha256": hashlib.sha256(first_bytes).hexdigest(),
            "labels_recomputed_byte_identical": True,
            "usable_strictly_before_open": True, "genuine_PIT_not_backdated": True,
            "usd_selection": usd_selection, "limitations": LIMITATIONS,
            "performance_computed": False, "researcher_label_acceptance": False,
        }
        _write(directory / "summary.json", _json_bytes(summary))
        notes = [
            f"M5 diagnostic evidence: {run_id}; v{spec.version} ({spec.semantics}).",
            f"Valid labels: {valid.index[0].date()} to {valid.index[-1].date()}, {len(valid)} sessions.",
            f"Undefined: {(~labels.valid).sum()} of {len(labels)} exported sessions.",
            "BOUNDARY: researcher/human label review is pending. No ETF performance or returns computed.",
            *LIMITATIONS, "",
        ]
        for year in (2008, 2020, 2022):
            case = daily.loc[f"{year}-01-01":f"{year}-12-31"]
            counts = case.loc[case.valid, "regime"].value_counts().to_dict()
            stresses = int(case.stressed.fillna(False).sum())
            notes.append(f"{year}: valid {case.valid.sum()}/{len(case)}, regimes={counts}, stressed={stresses}. "
                         "See tables/case_review.csv for daily drivers; economic-coherence judgement remains researcher work.")
        _write(directory / "REVIEW_HANDOFF.txt", ("\n".join(notes) + "\n").encode())
        packages = {name: importlib.metadata.version(name) for name in (
            "pandas", "numpy", "duckdb", "pyarrow", "exchange-calendars", "matplotlib", "holidays")}
        provenance = {
            "run_id": run_id, "spec_version": spec.version, "semantics": spec.semantics,
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "git_branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip(),
            "working_code_is_uncommitted": True, "packages": packages,
            "python_version": sys.version,
            "input_hashes": bundle.identities, "input_hash_algorithm": "frame_digest/pandas-hash/SHA256",
            "prepared_input_sha256": sha256(directory / "inputs.parquet"),
            "prepared_frame_digest": frame_digest(bundle.versions),
            "spec_py_sha256": summary["spec_py_sha256"],
            "spec_artifact_sha256": summary["spec_artifact_sha256"],
            "USD_source": usd_selection["selected"], "limitations": LIMITATIONS,
            "performance_computed": False, "researcher_label_acceptance": False,
        }
        seal(directory, provenance)
        verify_run(directory)
        print(json.dumps({k: str(v) for k, v in summary.items()
                          if k in ("first_label", "last_label", "valid_sessions", "undefined_sessions")}), flush=True)
        print(f"SEALED {directory} {sha256(directory / 'manifest.json')}", flush=True)
        return directory
    except Exception as error:
        if not (directory / "SEALED.json").exists():
            _write(directory / "failure.json", _json_bytes({"status": "FAILED_UNSEALED", "error": repr(error)}))
        raise
