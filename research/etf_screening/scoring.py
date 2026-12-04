"""Efficiency component of the ETF scorecard (plan Part M2, M4, M5, M10, M13). Pure functions over the factual table.

Ratings run 1-5 (lower value = better for every input). The score is 25*(rating-1). Anchored ratings are used
unless a segment holds at least `percentile.min_peers` funds; then the within-segment percentile rule (M5) applies.
This is the EFFICIENCY component only: gates, tradability, structure and issuer are not assessed here.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCORING = ROOT / "config/etf_screening/scoring.yaml"
ELEMENTS = ("td", "te", "ocf")


def load_scoring(path=SCORING):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def anchored_rating(value, anchors):
    """Linear 5 -> 3 -> 1 between the anchors for rating 5, 3 and 1; clipped outside. NaN stays NaN."""
    if value is None or pd.isna(value):
        return np.nan
    a5, a3, a1 = anchors
    return float(np.interp(value, [a5, a3, a1], [5.0, 3.0, 1.0]))


def percentile_ratings(values, winsor, bands):
    """Within-segment percentile rating (M5/M13): winsorise, rank, lowest values get the best rating."""
    values = pd.Series(values, dtype=float)
    present = values.dropna()
    out = pd.Series(np.nan, index=values.index)
    if present.empty:
        return out
    lo, hi = np.percentile(present, winsor)
    ranked = present.clip(lo, hi).rank(method="average", pct=True)
    goodness = 1 - (ranked - 1 / len(present)) / max(1 - 1 / len(present), 1e-9) if len(present) > 1 else ranked * 0 + 1
    rating = pd.Series(1.0, index=present.index)
    for r, cut in sorted(bands.items(), key=lambda item: item[0]):   # 2, 3, 4, 5 ascending
        rating[goodness >= cut] = float(r)
    out.loc[present.index] = rating
    return out


def _inputs(table, cfg):
    td_primary, td_fallback = f"td_{cfg['td_window_years']['primary']}y_bp", f"td_{cfg['td_window_years']['fallback']}y_bp"
    td = table[td_primary].where(table[td_primary].notna(), table[td_fallback])
    window = np.where(table[td_primary].notna(), cfg["td_window_years"]["primary"],
                      np.where(table[td_fallback].notna(), cfg["td_window_years"]["fallback"], np.nan))
    return pd.DataFrame({"td_bp": td, "td_window_years": window, "te_bp": table[cfg["te_column"]], "ocf_pct": table["fee_pct"]}, index=table.index)


def action_for(rating, cfg):
    if pd.isna(rating):
        return "Not scored", "Insufficient evidence"
    for band in sorted(cfg["actions"], key=lambda b: -b["min_rating"]):
        if rating >= band["min_rating"]:
            return band["label"], band["action"]
    return cfg["actions"][-1]["label"], cfg["actions"][-1]["action"]


def anchors_for(row, cfg, element, scale=1.0):
    """Segment override if present (anchors_by_segment), else the asset-class anchors; optionally scaled for sensitivity tests."""
    chosen = cfg.get("anchors_by_segment", {}).get(row["segment"], {}).get(element) or cfg["anchors"][row["asset_class"]][element]
    return [x * scale for x in chosen]


def score_efficiency(table: pd.DataFrame, cfg: dict, anchor_scale: float = 1.0, weights: dict | None = None) -> pd.DataFrame:
    """Return the table with rating, score, action, method, confidence and flag columns added.

    anchor_scale and weights exist for the sensitivity and no-fee diagnostics; leave them at their defaults for the scorecard."""
    table = table.reset_index(drop=True)
    inp = _inputs(table, cfg)
    unknown = set(table["asset_class"]) - set(cfg["anchors"])
    if unknown:
        raise ValueError(f"no anchors in scoring.yaml for asset class(es): {sorted(unknown)}")
    shortfall = (-inp["td_bp"]).clip(lower=0)
    metric = {"td": shortfall, "te": inp["te_bp"], "ocf": inp["ocf_pct"]}
    ratings = {e: pd.Series(np.nan, index=table.index) for e in ELEMENTS}
    method = pd.Series("anchored", index=table.index)
    pct = cfg["percentile"]
    for e in ELEMENTS:
        for i, row in table.iterrows():
            ratings[e][i] = anchored_rating(metric[e][i], anchors_for(row, cfg, e, anchor_scale))
    big = table.groupby("segment")["isin"].transform("count") >= pct["min_peers"]
    for segment in table.loc[big, "segment"].unique():
        idx = table.index[table["segment"] == segment]
        method[idx] = "percentile"
        for e in ELEMENTS:
            ratings[e][idx] = percentile_ratings(metric[e][idx], pct["winsor"], pct["bands"])
    weights = pd.DataFrame({e: (weights or cfg["efficiency_weights"])[e] for e in ELEMENTS}, index=table.index)
    have = pd.DataFrame({e: ratings[e].notna() for e in ELEMENTS})
    used = weights.where(have, 0.0)
    total = used.sum(axis=1)
    weighted = sum(ratings[e].fillna(0) * used[e] for e in ELEMENTS) / total.replace(0, np.nan)
    out = table.copy()
    for e in ELEMENTS:
        out[f"{e}_rating"] = ratings[e].round(2)
    out["td_used_bp"], out["td_window_years"] = inp["td_bp"], inp["td_window_years"]
    out["efficiency_rating"] = weighted.round(2)
    out["efficiency_score"] = (25 * (weighted - 1)).round(1)
    out["rating_method"] = method
    out["elements_used"] = have.apply(lambda r: "+".join(e for e in ELEMENTS if r[e]), axis=1)
    labels = out["efficiency_rating"].map(lambda r: action_for(r, cfg))
    out["efficiency_label"] = labels.map(lambda t: t[0])
    out["efficiency_action"] = labels.map(lambda t: t[1])
    out["confidence"] = np.where(out["efficiency_rating"].isna(), "none",
                          np.where(out["td_basis"] != "calculated", "low (issuer-reported TD)",
                          np.where(have.all(axis=1), "high", "medium")))
    flags = []
    for i, row in out.iterrows():
        f = []
        if not have.loc[i].all() and not np.isnan(out.loc[i, "efficiency_rating"]):
            f.append("efficiency_incomplete:" + ",".join(e for e in ELEMENTS if not have.loc[i, e]) + "_missing")
        if row["td_window_years"] == cfg["td_window_years"]["fallback"]:
            f.append("limited_history")
        if pd.notna(row["td_used_bp"]) and pd.notna(row["fee_pct"]) and row["td_used_bp"] > row["fee_pct"] * 100:
            f.append("check_return_basis")
        if "return_basis" in out.columns and row.get("return_basis") == "unverified":
            f.append("return_basis_unverified")
        if isinstance(row["reader_flags"], str) and "disagree" in row["reader_flags"]:
            f.append("tracking_error_sampling_disagrees")
        flags.append(";".join(f))
    out["score_flags"] = flags
    out["gates_applied"] = False
    out["scope"] = "efficiency component only; gates, tradability, structure and issuer not assessed; not an approval"
    return out


def with_diagnostics(table: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Score, then add (a) borderline flags from the +/-25% anchor sensitivity and (b) the no-fee alternative specification.

    borderline: the efficiency verdict changes when every anchor is scaled by 0.75 or 1.25 (cfg sensitivity.anchor_scale).
    no_fee: the same ratings with the explicit fee element removed (cfg alternative_specs.no_fee), to quantify the plan's
    acknowledged double count of fee and tracking difference (M4)."""
    base = score_efficiency(table, cfg)
    parts = [[] for _ in range(len(base))]
    ranges = {}
    for scale, word in ((1 - cfg["sensitivity"]["anchor_scale"], "tighter"), (1 + cfg["sensitivity"]["anchor_scale"], "looser")):
        alt = score_efficiency(table, cfg, anchor_scale=scale)
        ranges[word] = alt["efficiency_rating"]
        for i in range(len(base)):
            if alt.loc[i, "efficiency_action"] != base.loc[i, "efficiency_action"]:
                parts[i].append(f"{alt.loc[i, 'efficiency_action']} if anchors {word} (rating {alt.loc[i, 'efficiency_rating']:.2f})")
    notes = pd.Series(["; ".join(p) for p in parts], index=base.index)
    rating_range = pd.DataFrame(ranges)
    base["borderline"] = notes.str.len() > 0
    base["borderline_note"] = notes
    base["rating_tighter_anchors"], base["rating_looser_anchors"] = rating_range["tighter"], rating_range["looser"]
    nofee = score_efficiency(table, cfg, weights=cfg["alternative_specs"]["no_fee"])
    base["rating_no_fee"], base["action_no_fee"] = nofee["efficiency_rating"], nofee["efficiency_action"]
    base["no_fee_changes_verdict"] = base["action_no_fee"] != base["efficiency_action"]
    return base
