"""Immutable run specifications and content identities, without exporting source secrets."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd


def utc(value) -> pd.Timestamp:
    value = pd.Timestamp(value)
    if pd.isna(value) or value.tzinfo is None:
        raise ValueError("External timestamps must be timezone-aware")
    return value.tz_convert("UTC")


def _json(value):
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, (tuple, set)):
        return list(value)
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Unsupported provenance value: {type(value)}")


def canonical(value) -> str:
    return json.dumps(value, default=_json, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def frame_hash(frame: pd.DataFrame) -> str:
    # Preserve row order: it can carry calendar or source-priority semantics.
    text = frame.reindex(sorted(frame.columns), axis=1).to_json(
        orient="table", date_format="iso", date_unit="ns", index=True, double_precision=15)
    return hashlib.sha256(text.encode()).hexdigest()


def code_identity() -> dict:
    root = Path(__file__).resolve().parents[2]
    def git(*args):
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else None
    sources = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(Path(__file__).parent.glob("*.py"))}
    versions = {}
    for package in ("macrodb", "backtrader", "numpy", "pandas", "duckdb", "pyarrow"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = "not installed"
    return {"git_head": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain")),
            "tracked_diff_sha256": hashlib.sha256((git("diff", "HEAD") or "").encode()).hexdigest(),
            "pipeline_sources": sources, "dependencies": versions}


class FrozenRun:
    """A new directory per run. Every consumer verifies config, inputs and the on-disk seal."""

    def __init__(self, path: Path, payload: dict):
        self.path = Path(path)
        self.payload = json.loads(canonical(payload))
        self.sha256 = digest(self.payload)

    @classmethod
    def create(cls, path, configuration: dict, inputs: dict[str, str]):
        path = Path(path)
        path.mkdir(parents=True, exist_ok=False)
        payload = {"configuration": configuration, "inputs": inputs, "code": code_identity(),
                   "frozen_at": datetime.now(timezone.utc).isoformat()}
        run = cls(path, payload)
        (path / "spec_frozen.json").write_text(
            json.dumps({"sha256": run.sha256, "payload": run.payload}, indent=2) + "\n")
        return run

    def verify(self, components: dict, inputs: dict[str, str]):
        stored = json.loads((self.path / "spec_frozen.json").read_text())
        if stored != {"sha256": self.sha256, "payload": self.payload}:
            raise RuntimeError("Frozen specification changed")
        for name, value in components.items():
            if canonical(value) != canonical(self.payload["configuration"].get(name)):
                raise RuntimeError(f"Frozen configuration changed: {name}")
        for name, value in inputs.items():
            if value != self.payload["inputs"].get(name):
                raise RuntimeError(f"Frozen input changed: {name}")
        if code_identity() != self.payload["code"]:
            raise RuntimeError("Code or dependency identity changed after freezing")

    def write_frame(self, name: str, frame: pd.DataFrame):
        with (self.path / f"{name}.csv").open("x") as stream:
            frame.to_csv(stream, index=False)

    def write_json(self, name: str, value):
        with (self.path / f"{name}.json").open("x") as stream:
            stream.write(json.dumps(value, default=_json, indent=2, allow_nan=False) + "\n")
