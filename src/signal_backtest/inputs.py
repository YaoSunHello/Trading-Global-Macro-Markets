"""Timestamp-bounded views over MacroDB versions; never a future-outcome interface."""
from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy

import numpy as np
import pandas as pd

from .provenance import frame_hash, utc


@dataclass(frozen=True)
class InputRequirement:
    series_id: str
    max_age: str
    provider: str | None = None
    freshness_basis: str = "observation"

    def __post_init__(self):
        if pd.Timedelta(self.max_age) < pd.Timedelta(0):
            raise ValueError("Freshness limit must be nonnegative")
        if self.freshness_basis not in ("observation", "availability"):
            raise ValueError("Unknown freshness basis")


@dataclass(frozen=True)
class InputPolicy:
    allow_ingestion_only: bool = False
    allow_estimates: bool = False
    allow_reconstructed: bool = False
    vintage_timezone: str = "America/New_York"


class Universe:
    """Declared fixed assets, a current snapshot, or genuine historical membership intervals."""

    def __init__(self, assets=(), *, membership=None, kind="fixed", note="Declared fixed universe"):
        if kind not in ("fixed", "current_snapshot", "historical"):
            raise ValueError("Unknown universe kind")
        self.kind, self.note = kind, note
        self.assets = tuple(sorted(set(assets)))
        self._membership = pd.DataFrame() if membership is None else membership.copy(deep=True)
        if kind != "fixed":
            required = {"asset_id", "effective_from", "available_at"}
            if not required <= set(self._membership):
                raise ValueError("Membership requires effective_from and available_at")
            if kind == "historical" and "effective_to" not in self._membership:
                raise ValueError("Historical membership requires effective_to intervals")
            for column in ("effective_from", "available_at"):
                self._membership[column] = self._membership[column].map(utc)
            if kind == "current_snapshot" and (
                    self._membership.effective_from.nunique() != 1 or
                    self._membership.available_at.nunique() != 1):
                raise ValueError("A current universe must be one snapshot, not fabricated membership history")
            if "effective_to" in self._membership:
                self._membership["effective_to"] = self._membership.effective_to.map(
                    lambda v: pd.NaT if pd.isna(v) else utc(v))
                bad = self._membership.effective_to.notna() & (
                    self._membership.effective_to <= self._membership.effective_from)
                if bad.any():
                    raise ValueError("Empty or reversed membership interval")

    def members(self, decision_ts):
        when = utc(decision_ts)
        if self.kind == "fixed":
            return self.assets
        rows = self._membership
        rows = rows[(rows.available_at <= when) & (rows.effective_from <= when)]
        rows = rows.sort_values("available_at").drop_duplicates(["asset_id", "effective_from"], keep="last")
        if self.kind == "historical":
            rows = rows[rows.effective_to.isna() | (when < rows.effective_to)]
        return tuple(sorted(rows.asset_id.unique()))

    def identity(self):
        return {"kind": self.kind, "note": self.note, "assets": self.assets,
                "membership_sha256": frame_hash(self._membership)}


class Snapshot:
    """Only selected, currently known revisions. Copies prevent rule mutation of the source."""

    def __init__(self, when, frames, reasons):
        self.decision_ts = utc(when)
        self._frames = frames
        self._reasons = reasons

    def history(self, series_id, *, limit: int | None = None) -> pd.DataFrame:
        if limit is not None and (type(limit) is not int or limit < 1):
            raise ValueError("History limit must be a positive integer")
        source = self._frames[series_id]
        # Subset an already bounded snapshot before copying potentially long object histories.
        frame = (source if limit is None else source.tail(limit)).copy(deep=True)
        for column in frame.select_dtypes(include="object"):
            frame[column] = frame[column].map(deepcopy)
        return frame

    def invalid_reason(self, series_id) -> str:
        return self._reasons[series_id]


class PointInTimeInputs:
    def __init__(self, versions: pd.DataFrame, requirements, policy=InputPolicy(), universe=None):
        self.requirements = tuple(requirements)
        if len({r.series_id for r in self.requirements}) != len(self.requirements):
            raise ValueError("One explicit provider/freshness requirement per series")
        self.policy = policy
        self.universe = universe or Universe()
        self._versions = versions.copy(deep=True)
        for column in self._versions.select_dtypes(include="object"):
            self._versions[column] = self._versions[column].map(deepcopy)
        required = {"series_id", "observation_date", "value", "availability_ts", "availability_basis",
                    "pit_reliable", "bronze_id", "dq_status"}
        if not required <= set(self._versions):
            raise ValueError(f"Missing input columns: {sorted(required - set(self._versions))}")
        d = self._versions
        if not d.pit_reliable.map(lambda v: isinstance(v, (bool, np.bool_))).all():
            raise ValueError("Input reliability flags must be Boolean")
        known_basis = d.availability_basis.isin(["vintage", "publication_ts", "ingestion_only"]) | (
            d.availability_basis.str.startswith("reconstructed_"))
        if not known_basis.all():
            raise ValueError("Unknown input availability basis")
        if (d.availability_basis.isin(["vintage", "publication_ts"]) & ~d.pit_reliable).any():
            raise ValueError("Unreliable rows must retain ingestion-only or explicit reconstructed availability")
        # MacroDB TIMESTAMP columns are stored as naive UTC; only this storage boundary localizes them.
        for column in ("availability_ts", "ingested_at", "published_at", "original_available_at"):
            if column in d:
                d[column] = pd.to_datetime(d[column], utc=True)
        d["observation_date"] = pd.to_datetime(d.observation_date, utc=True)
        d["effective_available_at"] = d.availability_ts
        ingestion_only = d.availability_basis.eq("ingestion_only")
        if ingestion_only.any():
            if "ingested_at" not in d or d.loc[ingestion_only, "ingested_at"].isna().any():
                raise ValueError("Ingestion-only rows require actual ingestion timestamps")
            for index in d.index[ingestion_only]:
                d.loc[index, "effective_available_at"] = max(
                    d.loc[index, "availability_ts"], d.loc[index, "ingested_at"])
        d["reconstructed"] = d.availability_basis.str.startswith("reconstructed_")
        if d.reconstructed.any() and "assumption" not in d:
            raise ValueError("Reconstructed rows require an explicit assumption")
        if d.reconstructed.any() and (
                d.loc[d.reconstructed, "assumption"].isna().any() or
                d.loc[d.reconstructed, "assumption"].eq("").any()):
            raise ValueError("Reconstructed rows require a nonempty assumption")
        d.loc[d.reconstructed, "pit_reliable"] = False
        vintage = d.availability_basis.eq("vintage")
        if vintage.any():
            dates = d.loc[vintage, "availability_ts"].dt.tz_localize(None).dt.normalize()
            next_midnight = (dates + pd.Timedelta(days=1)).dt.tz_localize(policy.vintage_timezone)
            d.loc[vintage, "effective_available_at"] = next_midnight.dt.tz_convert("UTC")
            d.loc[vintage, "reconstructed"] = True
        d["estimated"] = d.get("dq_flags", pd.Series([[] for _ in range(len(d))], index=d.index)).map(
            lambda flags: "ESTIMATED" in flags)
        if d.estimated.any():
            if "ingested_at" not in d or d.loc[d.estimated, "ingested_at"].isna().any():
                raise ValueError("Estimates require their actual creation/ingestion timestamp")
            for index in d.index[d.estimated]:
                d.loc[index, "effective_available_at"] = max(
                    d.loc[index, "effective_available_at"], d.loc[index, "ingested_at"])
        if d[["observation_date", "effective_available_at", "bronze_id"]].isna().any().any():
            raise ValueError("Inputs require observation, availability and lineage identities")
        if "provider_id" not in d:
            d["provider_id"] = "fixture"

    @classmethod
    def from_macrodb(cls, db, requirements, policy=InputPolicy(), universe=None):
        frames, resolved = [], []
        for requirement in requirements:
            provider = requirement.provider
            if provider is None:
                mappings = db.metadata(requirement.series_id)["sources"]
                if not mappings:
                    raise ValueError(f"No provider mapping: {requirement.series_id}")
                provider = sorted(mappings, key=lambda m: (m["priority"], m["provider_id"]))[0]["provider_id"]
            from dataclasses import replace
            resolved.append(replace(requirement, provider=provider))
            frames.append(db.get(requirement.series_id, provider=provider, vintage="all",
                                 quality="all", include_estimates=policy.allow_estimates))
        return cls(pd.concat(frames, ignore_index=True), resolved, policy, universe)

    def identities(self):
        return {"decision_inputs": frame_hash(self._versions)}

    def configuration(self):
        return {"requirements": self.requirements, "policy": self.policy, "universe": self.universe.identity()}

    def snapshot(self, decision_ts) -> Snapshot:
        when = utc(decision_ts)
        frames, reasons = {}, {}
        for requirement in self.requirements:
            d = self._versions
            d = d[(d.series_id == requirement.series_id) & (d.effective_available_at <= when) &
                  (d.observation_date <= when)]
            if requirement.provider is not None:
                d = d[d.provider_id == requirement.provider]
            if not self.policy.allow_ingestion_only:
                d = d[~d.availability_basis.eq("ingestion_only")]
            if not self.policy.allow_estimates:
                d = d[~d.estimated]
            if not self.policy.allow_reconstructed:
                d = d[~d.reconstructed]
            d = d.sort_values(["observation_date", "effective_available_at", "bronze_id"])
            if d.provider_id.nunique() > 1:
                raise ValueError(f"Explicit provider required for {requirement.series_id}")
            d = d.drop_duplicates("observation_date", keep="last")
            if not d.empty:
                # A latest missing restatement must not expose an older valid value for that period.
                d["usable"] = d.dq_status.isin(["ok", "suspect"]) & np.isfinite(d.value)
            reason = ""
            if d.empty:
                reason = "missing_or_unavailable"
            elif not d.usable.iloc[-1]:
                reason = "latest_observation_missing_or_invalid"
            else:
                clock = "observation_date" if requirement.freshness_basis == "observation" else "effective_available_at"
                if when - d[clock].iloc[-1] > pd.Timedelta(requirement.max_age):
                    reason = "stale"
            frames[requirement.series_id] = d.reset_index(drop=True)
            reasons[requirement.series_id] = reason
        return Snapshot(when, frames, reasons)
