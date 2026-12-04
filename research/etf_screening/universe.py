"""Load and validate the three taxonomy files: asset classes, sub-asset classes (segments) and ETFs.

    from research.etf_screening.universe import load_universe
    etfs = load_universe()          # DataFrame, one row per fund, with asset class and peer group attached

Validation fails loudly so a new fund cannot enter scoring with a bad segment, duplicate ISIN or second primary.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config/etf_screening"
INBOX = ROOT / "data/etf_screening/inbox"
ROLES = {"primary", "comparison"}
STATUSES = {"collected", "candidate"}      # collected (default): files in the inbox, read and scored; candidate: identity verified, files pending
ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")


def _read(name, config=CONFIG):
    return yaml.safe_load((Path(config) / name).read_text(encoding="utf-8"))


def load_universe(config=CONFIG, inbox=INBOX, check_inbox=True) -> pd.DataFrame:
    classes = {a["asset_class"]: a for a in _read("asset_classes.yaml", config)["asset_classes"]}
    segments = {s["segment_id"]: s for s in _read("segments.yaml", config)["segments"]}
    rows = _read("etfs.yaml", config)["etfs"]
    problems = []
    for seg_id, seg in segments.items():
        if seg["asset_class"] not in classes:
            problems.append(f"segment {seg_id}: unknown asset_class {seg['asset_class']}")
    for key in ("isin", "ticker"):
        seen = [r[key] for r in rows]
        problems += [f"duplicate {key} {v}" for v in sorted({v for v in seen if seen.count(v) > 1})]
    primaries = {}
    for r in rows:
        tag = f"{r.get('ticker')} ({r.get('isin')})"
        if not ISIN.fullmatch(str(r.get("isin"))):
            problems.append(f"{tag}: malformed ISIN")
        if r.get("segment_id") not in segments:
            problems.append(f"{tag}: unknown segment_id {r.get('segment_id')}")
        if r.get("role") not in ROLES:
            problems.append(f"{tag}: role must be one of {sorted(ROLES)}")
        r.setdefault("status", "collected")
        if r["status"] not in STATUSES:
            problems.append(f"{tag}: status must be one of {sorted(STATUSES)}")
        if r["status"] == "candidate" and r.get("role") == "primary":
            problems.append(f"{tag}: a candidate cannot be primary")
        if r.get("role") == "primary":
            primaries.setdefault(r.get("segment_id"), []).append(r["ticker"])
        if check_inbox and r["status"] == "collected" and not (Path(inbox) / f"{r['isin']}_{r['ticker']}").is_dir():
            problems.append(f"{tag}: no inbox folder {r['isin']}_{r['ticker']}")
    problems += [f"segment {s}: more than one primary {t}" for s, t in primaries.items() if len(t) > 1]
    if problems:
        raise ValueError("Invalid ETF universe:\n  " + "\n  ".join(problems))
    table = pd.DataFrame(rows)
    table["status"] = table["status"].fillna("collected")
    seg = pd.DataFrame(segments.values())[["segment_id", "peer_group", "asset_class", "exposure_name"]]
    table = table.merge(seg, on="segment_id", how="left")
    table["family"] = table["asset_class"].map(lambda a: classes[a]["family"])
    table["inbox_folder"] = table["isin"] + "_" + table["ticker"]
    table["funds_in_segment"] = table.groupby("segment_id")["isin"].transform("count")
    return table
