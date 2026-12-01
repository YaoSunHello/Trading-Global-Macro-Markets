"""Read-only inventory and conservative, pre-study data coverage screening."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shlex

import pandas as pd

from .reports import coverage_report, policy_report


def data_catalog(con, settings, registry):
    coverage = coverage_report(con).drop(columns="frequency_id")
    mappings = con.execute("""
        SELECT d.dataset_id, d.name AS dataset_name, d.url AS source_url,
               d.provider_id, d.licence_note AS dataset_licence_note,
               p.is_enabled, p.licence_note, p.limitations,
               s.series_id, s.name AS series_name, s.field_id, s.frequency_id,
               s.unit_id, ps.source_series_id, ps.native_unit_id,
               ps.native_frequency_id, ps.pit_support, ps.selection_notes
        FROM ref_dataset d JOIN ref_provider p USING (provider_id)
        LEFT JOIN ref_provider_series ps USING (dataset_id, provider_id)
        LEFT JOIN ref_series s USING (series_id)
        ORDER BY d.dataset_id, s.series_id, ps.source_series_id
    """).fetchdf()
    result = mappings.merge(coverage, on=["series_id", "provider_id", "field_id"], how="left")
    result = result.astype({"first_date": object, "last_date": object})
    result["storage_location"] = str(settings.db_path.resolve()) + "::silver_observation"
    result["raw_archive"] = str(settings.raw_dir.resolve())
    result["parquet_root"] = str(settings.parquet_dir.resolve())
    result["transformation"] = "macrodb.silver.SilverBuilder; native/canonical units and mapping notes retained"
    result["current_transformation_sha256"] = hashlib.sha256(
        Path(__file__).with_name("silver.py").read_bytes()
    ).hexdigest()
    result["update_mode"] = result.provider_id.map(
        lambda provider: registry.get(provider).incremental
    )
    result["overlap_days"] = result.provider_id.map(
        lambda provider: registry.get(provider).overlap_days
    )
    result["update_command"] = [
        shlex.join([
            "python", "-m", "macrodb.cli", "--home", str(settings.home),
            "--config", str(settings.config_dir), "ingest", "--provider", row.provider_id,
            *(["--series", row.series_id] if pd.notna(row.series_id) else []),
        ])
        for row in result.itertuples()
    ]
    policy = result.provider_id.eq("fomc") & result.series_id.isna()
    if policy.any():
        events = policy_report(con).iloc[0]
        result.loc[policy, "field_id"] = ", ".join(
            con.execute("DESCRIBE bronze_policy_event").fetchdf().column_name
        )
        result.loc[policy, "frequency_id"] = "event"
        result.loc[policy, "first_date"] = events.first_announcement
        result.loc[policy, "last_date"] = events.last_announcement
        result.loc[policy, "n_obs"] = events.events
        result.loc[policy, "storage_location"] = (
            str(settings.db_path.resolve()) + "::bronze_policy_event"
        )
        result.loc[policy, "transformation"] = "macrodb.policy.PolicyIngester; policy source/target lineage tables"
        result.loc[policy, "current_transformation_sha256"] = hashlib.sha256(
            Path(__file__).with_name("policy.py").read_bytes()
        ).hexdigest()
        result.loc[policy, "update_mode"] = "policy_document_incremental"
        result.loc[policy, "overlap_days"] = None
    for name in ("catalog", "providers", "reference"):
        result[f"{name}_config_sha256"] = hashlib.sha256(
            (settings.config_dir / f"{name}.yaml").read_bytes()
        ).hexdigest()
    result["generated_at"] = datetime.now(timezone.utc).isoformat()
    return result


def assess_gaps(catalog, requirements):
    """Screen latest stored endpoints/quality, not exchange calendars or historical availability."""
    if (not isinstance(requirements, dict) or not requirements.get("study_id") or
            not isinstance(requirements.get("data"), list) or not requirements["data"]):
        raise ValueError("A study_id and nonempty data requirements are required")
    items = []
    for requirement in requirements["data"]:
        if not isinstance(requirement, dict):
            raise ValueError("Each data requirement must be a mapping")
        for field in ("series_id", "provider", "field", "start", "end", "require_pit"):
            if field not in requirement:
                raise ValueError(f"Data requirement is missing {field}")
        if not isinstance(requirement["require_pit"], bool):
            raise ValueError("require_pit must be an explicit Boolean")
        start, end = pd.Timestamp(requirement["start"]), pd.Timestamp(requirement["end"])
        if pd.isna(start) or pd.isna(end):
            raise ValueError("Data requirements need valid dates")
        if (start.tzinfo is not None or end.tzinfo is not None or
                start != start.normalize() or end != end.normalize()):
            raise ValueError("start/end must be timezone-free calendar dates, not timestamps")
        if start > end:
            raise ValueError("Data requirements need start <= end dates")
        tolerance = requirement.get("end_tolerance_days", 0)
        if isinstance(tolerance, bool) or not isinstance(tolerance, int) or tolerance < 0:
            raise ValueError("end_tolerance_days must be a nonnegative integer")
        selected = catalog[
            catalog.series_id.eq(requirement["series_id"]) &
            catalog.provider_id.eq(requirement["provider"]) &
            catalog.field_id.eq(requirement["field"])
        ]
        issues = []
        if selected.empty:
            issues.append("unregistered_mapping")
        elif len(selected) != 1:
            issues.append("ambiguous_source_mapping")
        else:
            row = selected.iloc[0]
            if pd.isna(row.n_obs) or row.n_obs == 0:
                issues.append("missing_data")
            else:
                if pd.Timestamp(row.first_date) > start:
                    issues.append("needs_history")
                if pd.Timestamp(row.last_date) < end - pd.Timedelta(days=tolerance):
                    issues.append("needs_update")
                if any(pd.notna(row[field]) and row[field] > 0
                       for field in ("n_missing", "n_invalid", "n_suspect", "n_gaps")):
                    issues.append("quality_or_gap_review")
                if requirement["require_pit"] and (
                    pd.isna(row.pit_reliable) or not bool(row.pit_reliable)
                ):
                    issues.append("historical_availability_review")
        detail = {
            "requirement": {**requirement, "start": str(start.date()), "end": str(end.date())},
            "status": "needs_attention" if issues else "reuse_candidate",
            "issues": issues,
        }
        if len(selected) == 1:
            row = selected.iloc[0]
            detail["existing"] = {
                key: None if pd.isna(row[key]) else str(row[key])
                for key in ("first_date", "last_date", "storage_location", "update_mode", "update_command")
            }
        items.append(detail)
    return {
        "study_id": requirements["study_id"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope": "latest stored coverage screen only; not calendar completeness, PIT replay, or research approval",
        "quality_scope": "quality/gap flags cover all stored history and require study-window review",
        "requirements_sha256": hashlib.sha256(
            json.dumps(requirements, sort_keys=True, default=str).encode()
        ).hexdigest(),
        "items": items,
    }
