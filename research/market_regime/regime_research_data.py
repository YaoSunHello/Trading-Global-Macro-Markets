"""Data layer for the regime research report: per-segment and per-asset-class statistics in each regime.

Universe: config/etf_screening/etfs.yaml (collected, primary funds) and segments.yaml, joined by ISIN to the sealed market-regime
run. Read-only on the sealed run (research/market_regime/actual_runs/20261125T231059Z-6fbd7372). Reuses research.market_regime.
regime_forward_study for the forward windows. Returns are USD excess and total returns from Yahoo adjusted prices (GBP/EUR lines
use own-currency excess, as the sealed run does).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import yaml

from research.market_regime import regime_forward_study as fs

ROOT = fs.ROOT
RUN = fs.RUN
REGIMES = fs.REGIMES
ANN = 252
MIN_EPISODES = 8        # reporting rule: fewer episodes in a regime and the exposure is shown but not ranked or averaged into its class
CLASS_LABEL = {"equity": "Regional and broad equity", "equity_sector": "Equity sectors", "equity_factor": "Equity factors",
               "government_bond": "Government bonds", "corporate_credit": "Corporate credit",
               "inflation_linked": "Inflation-linked bonds", "money_market": "Money market"}
REGIME_LABEL = {"GOLDILOCKS": "Goldilocks", "OVERHEATING": "Overheating", "STAGFLATION": "Stagflation",
                "EARLY_RECESSION": "Early recession", "LATE_RECESSION": "Late recession"}


def universe():
    """One row per segment with a collected primary fund: availability, ticker, regime-run instrument."""
    etfs = pd.DataFrame(yaml.safe_load((ROOT / "config/etf_screening/etfs.yaml").read_text(encoding="utf-8"))["etfs"])
    etfs["status"] = etfs["status"].fillna("collected") if "status" in etfs else "collected"
    seg = pd.DataFrame(yaml.safe_load((ROOT / "config/etf_screening/segments.yaml").read_text(encoding="utf-8"))["segments"])
    prim = etfs[(etfs["status"] == "collected") & (etfs["role"] == "primary")]
    ident = pd.read_csv(RUN / "identities.csv", usecols=["instrument_id", "isin", "display_label", "unavailable_reason", "measured_first_observed", "currency"])
    metrics = set(pd.read_csv(RUN / "metrics.csv", usecols=["instrument_id"]).instrument_id)
    u = prim.merge(seg[["segment_id", "asset_class", "exposure_name"]], on="segment_id", how="left").merge(ident, on="isin", how="left")
    u["available"] = u["instrument_id"].isin(metrics)
    u["reason"] = np.where(u["available"], "", np.where(u["unavailable_reason"].notna(), u["unavailable_reason"], "No price history in the regime study or MacroDB"))
    u["class_label"] = u["asset_class"].map(CLASS_LABEL)
    return u[["segment_id", "exposure_name", "ticker", "name", "isin", "asset_class", "class_label", "instrument_id", "available", "reason", "currency", "display_label"]].reset_index(drop=True)


def _runs(regime):
    """Episode id: consecutive sessions with the same regime."""
    return (regime != np.roll(regime, 1)).cumsum() if len(regime) else regime


def _stats(raw, exc, regime_arr, mask):
    """Statistics for the sessions where mask is True (concatenated), with episodes taken as contiguous runs in the full series."""
    n = int(mask.sum())
    if n < 20:
        return None
    r, e = raw[mask], exc[mask]
    ep = _runs(regime_arr)[mask]
    ann_ret = float(np.exp(np.log1p(r).mean() * ANN) - 1)
    ann_exc = float(np.exp(np.log1p(e).mean() * ANN) - 1)
    vol = float(np.std(r, ddof=1) * np.sqrt(ANN))
    sd_e = float(np.std(e, ddof=1))
    sharpe = float(e.mean() / sd_e * np.sqrt(ANN)) if sd_e > 0 else np.nan
    downside = float(np.sqrt(np.mean(np.minimum(e, 0.0) ** 2)) * np.sqrt(ANN))
    ep_ret, ep_exc, ep_dd, ep_len = [], [], [], []
    for k in np.unique(ep):
        x, y = r[ep == k], e[ep == k]
        path = np.cumprod(1 + x)
        path = np.concatenate([[1.0], path])
        ep_dd.append(float((path / np.maximum.accumulate(path) - 1).min()))
        ep_ret.append(float(path[-1] - 1))
        ep_exc.append(float(np.prod(1 + y) - 1))
        ep_len.append(len(x))
    ep_ret, ep_exc, ep_dd = np.array(ep_ret), np.array(ep_exc), np.array(ep_dd)
    return {"sessions": n, "episodes": len(ep_ret), "ann_return": ann_ret, "ann_excess": ann_exc, "vol": vol, "sharpe": sharpe, "downside_dev": downside,
            "worst_episode_dd": float(ep_dd.min()), "median_episode_dd": float(np.median(ep_dd)), "pos_day_freq": float((r > 0).mean()),
            "pos_episode_share": float((ep_ret > 0).mean()), "pos_excess_episode_share": float((ep_exc > 0).mean()),
            "mean_episode_return": float(ep_ret.mean()), "median_episode_return": float(np.median(ep_ret)),
            "mean_episode_excess": float(ep_exc.mean()), "median_episode_excess": float(np.median(ep_exc)), "median_episode_sessions": float(np.median(ep_len))}


def segment_stats(iv, uni, window=None):
    """Per segment and regime statistics, plus the unconditional (all five regimes) baseline. window=(start, end) restricts sessions."""
    rows = []
    avail = uni[uni["available"]].set_index("instrument_id")
    for ins, g in iv.groupby("instrument_id"):
        if ins not in avail.index:
            continue
        g = g[(g["label_valid"] == True) & g["raw_return"].notna() & g["excess_return"].notna() & g["regime"].isin(REGIMES)]    # noqa: E712
        if window:
            g = g[(g["end_date"] >= window[0]) & (g["end_date"] <= window[1])]
        g = g.sort_values("end_ts")
        raw, exc = g["raw_return"].to_numpy(float), g["excess_return"].to_numpy(float)
        reg, stressed = g["regime"].to_numpy(), g["stressed"].fillna(False).to_numpy(bool)
        if len(g) < 60:
            continue
        base = _stats(raw, exc, reg, np.ones(len(g), bool))
        info = {"segment_id": avail.loc[ins, "segment_id"], "ticker": avail.loc[ins, "ticker"], "asset_class": avail.loc[ins, "asset_class"],
                "instrument_id": ins, "first_date": g["end_date"].min(), "last_date": g["end_date"].max()}
        rows.append({**info, "regime": "ALL", "overlay": "all", **base})
        for r in REGIMES:
            for overlay, extra in (("all", np.ones(len(g), bool)), ("stressed", stressed), ("calm", ~stressed)):
                s = _stats(raw, exc, reg, (reg == r) & extra)
                if s:
                    s = dict(s)
                    s.update({"thin": bool(s["episodes"] < MIN_EPISODES and overlay == "all"), "uplift_excess": s["ann_excess"] - base["ann_excess"], "uplift_return": s["ann_return"] - base["ann_return"],
                              "uplift_sharpe": s["sharpe"] - base["sharpe"], "vol_ratio": s["vol"] / base["vol"]})
                    rows.append({**info, "regime": r, "overlay": overlay, **s})
    return pd.DataFrame(rows)


def mask_thin(seg):
    """Blank the performance columns of thin cells (fewer than MIN_EPISODES episodes in the regime); keep sessions/episodes/thin."""
    seg = seg.copy()
    keep = {"sessions", "episodes", "first_date", "last_date"}
    cols = [c for c in seg.columns if seg[c].dtype.kind == "f" and c not in keep]
    thin = seg["thin"].fillna(False).astype(bool)
    seg.loc[thin, cols] = np.nan
    return seg


def class_stats(seg):
    """Equal-weight average of segment statistics within each segments.yaml asset class."""
    num = [c for c in seg.columns if seg[c].dtype.kind == "f" and c not in ()]
    num = [c for c in num if c not in ("sessions", "episodes")]
    g = seg.groupby(["asset_class", "regime", "overlay"])
    out = g[num].mean()
    out["segments"] = g["ann_excess"].count()
    out["median_sessions"] = g["sessions"].median()
    out["median_episodes"] = g["episodes"].median()
    return out.reset_index()


def class_daily(iv, uni):
    """Equal-weight daily excess and total return per asset class, with the governing regime (modal label that day)."""
    avail = uni[uni["available"]].set_index("instrument_id")
    d = iv[(iv["label_valid"] == True) & iv["regime"].isin(REGIMES)]                  # noqa: E712
    d = d[d["instrument_id"].isin(avail.index)].copy()
    d["asset_class"] = d["instrument_id"].map(avail["asset_class"])
    exc = d.pivot_table(index="end_date", columns="instrument_id", values="excess_return")
    raw = d.pivot_table(index="end_date", columns="instrument_id", values="raw_return")
    reg = d.groupby("end_date")["regime"].agg(lambda s: s.mode().iat[0])
    stress = d.groupby("end_date")["stressed"].agg(lambda s: bool(s.fillna(False).mean() >= .5))
    cls = avail["asset_class"]
    ce = pd.DataFrame({k: exc[[c for c in exc.columns if cls[c] == k]].mean(axis=1) for k in sorted(cls.unique())})
    cr = pd.DataFrame({k: raw[[c for c in raw.columns if cls[c] == k]].mean(axis=1) for k in sorted(cls.unique())})
    return ce, cr, reg, stress, exc


def common_period(seg_all, share=0.9):
    """Start date at which `share` of the available segments have history (the strict all-fund window is also reported)."""
    firsts = seg_all[seg_all["regime"] == "ALL"].set_index("segment_id")["first_date"].sort_values()
    k = int(np.ceil(share * len(firsts)))
    return firsts.iloc[k - 1], firsts.index[k:].tolist()


def rank_regime(seg, regime):
    """Composite rank within a regime: mean rank of annualised excess return, Sharpe and uplift versus the unconditional excess return."""
    x = seg[(seg["regime"] == regime) & (seg["overlay"] == "all")].dropna(subset=["ann_excess", "sharpe", "uplift_excess"]).copy()
    for c in ("ann_excess", "sharpe", "uplift_excess"):
        x[f"rk_{c}"] = x[c].rank(ascending=False)
    x["composite_rank"] = x[["rk_ann_excess", "rk_sharpe", "rk_uplift_excess"]].mean(axis=1)
    x["rank"] = x["composite_rank"].rank(method="min")
    return x.sort_values("composite_rank")


def forward_by_segment(iv, uni):
    ident = fs.identities()
    f = fs.forward_stats(iv, ident)
    f = f.merge(uni[["instrument_id", "segment_id", "asset_class"]].rename(columns={"asset_class": "seg_class"}), on="instrument_id", how="inner")
    base = f[f["regime"] == "ALL"].set_index(["instrument_id", "horizon"])["mean_excess"]
    f["uplift_excess"] = f["mean_excess"] - f.set_index(["instrument_id", "horizon"]).index.map(base).to_numpy()
    return f
