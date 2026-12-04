"""Regime -> subsequent asset-class returns: forward windows, conditional performance, rankings and reliability.

    PYTHONPATH=src:. python3 -m research.market_regime.regime_forward_study

READ-ONLY on the sealed run (research/market_regime/actual_runs/20261125T231059Z-6fbd7372); writes a new folder under
research/market_regime/regime_forward_study/. Does not change the detector, the labels or any pinned file.

Reuses from the sealed run: historical_labels.parquet (regime per session), intervals.parquet (daily excess/raw returns with
the regime that governed each interval, already timing-mapped), metrics*.csv (conditional Sharpe, volatility, drawdown,
bootstrap intervals), rankings.csv, identities.csv. Computes only what the run does not contain: forward 1/3/6/12-month
windows conditional on the regime at the start, and the reliability checks.

Windows are 21/63/126/252 sessions. Windows overlap, so effective sample size is the number of distinct regime episodes.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "research/market_regime/actual_runs/20261125T231059Z-6fbd7372"
BRIEF = ROOT / "research/market_regime/regime_briefs/2026-12-01-v1/displayed-evidence.json"
REGIMES = ["GOLDILOCKS", "OVERHEATING", "STAGFLATION", "EARLY_RECESSION", "LATE_RECESSION"]
HORIZONS = {"1m": 21, "3m": 63, "6m": 126, "12m": 252}
ANN = 252
LATEST = "EARLY_RECESSION"
BUCKET = {"Regional equity": "Equity", "Equity styles": "Equity", "Sectors / industries": "Equity",
          "Government bonds": "Government bonds", "Corporate bonds": "Corporate bonds"}


def identities():
    ident = pd.read_csv(RUN / "identities.csv", usecols=["instrument_id", "asset_class", "sub_asset_class", "display_label", "ticker", "currency", "return_basis"])
    ident["bucket"] = ident["asset_class"].map(BUCKET)
    return ident.set_index("instrument_id")


def load_intervals():
    cols = ["instrument_id", "variant", "end_date", "end_ts", "raw_return", "excess_return", "regime", "stressed", "label_valid",
            "regime_episode", "return_status"]
    iv = pd.read_parquet(RUN / "intervals.parquet", columns=cols)
    iv = iv[iv["variant"] == "base"].copy()
    iv["end_date"] = pd.to_datetime(iv["end_date"])
    return iv.sort_values(["instrument_id", "end_ts"]).reset_index(drop=True)


# 1. historical classifications -------------------------------------------------------------------------------------
def classifications():
    lab = pd.read_parquet(RUN / "inputs/historical_labels.parquet", columns=["regime", "stressed", "valid", "G", "I", "S"])
    lab.index = pd.to_datetime(lab.index)
    v = lab[lab["regime"].isin(REGIMES)].copy()
    run_id = (v["regime"] != v["regime"].shift()).cumsum().rename("run")
    episodes = v.groupby(run_id).agg(regime=("regime", "first"), start=("regime", lambda s: s.index[0]), end=("regime", lambda s: s.index[-1]), sessions=("regime", "size"))
    summary = episodes.groupby("regime").agg(episodes=("sessions", "size"), sessions=("sessions", "sum"), mean_len=("sessions", "mean"), median_len=("sessions", "median"), max_len=("sessions", "max"))
    summary["share_pct"] = (summary["sessions"] / summary["sessions"].sum() * 100).round(1)
    summary["stressed_share_pct"] = (v.groupby("regime")["stressed"].apply(lambda s: s.astype(float).mean()) * 100).round(1)
    summary = summary.reindex(REGIMES).round(1)
    changes = pd.crosstab(episodes["regime"].iloc[:-1].values, episodes["regime"].iloc[1:].values, rownames=["from"], colnames=["to"])
    return lab, episodes, summary, changes


# 3. forward windows -------------------------------------------------------------------------------------------------
def forward_stats(iv, ident):
    rows = []
    for ins, g in iv.groupby("instrument_id"):
        g = g.reset_index(drop=True)
        ok = (g["return_status"] == "live") & g["raw_return"].notna() & g["excess_return"].notna()
        lr = np.log1p(g["raw_return"].where(ok, 0.0).to_numpy())
        le = np.log1p(g["excess_return"].where(ok, 0.0).to_numpy())
        good = ok.to_numpy().astype(float)
        regime, stressed, valid, episode = g["regime"].to_numpy(), g["stressed"].to_numpy(), g["label_valid"].to_numpy(), g["regime_episode"].to_numpy()
        cr, ce, cg = np.concatenate([[0.0], np.cumsum(lr)]), np.concatenate([[0.0], np.cumsum(le)]), np.concatenate([[0.0], np.cumsum(good)])
        n = len(g)
        for label, h in HORIZONS.items():
            if n <= h + 1:
                continue
            starts = np.arange(0, n - h + 1)
            fwd_total = np.expm1(cr[starts + h] - cr[starts])
            fwd_excess = np.expm1(ce[starts + h] - ce[starts])
            complete = (cg[starts + h] - cg[starts]) == h
            win = sliding_window_view(le, h)[: len(starts)]                    # excess log returns inside each window
            vol = win.std(axis=1, ddof=1) * np.sqrt(ANN)
            path = np.concatenate([np.zeros((len(starts), 1)), np.cumsum(sliding_window_view(lr, h)[: len(starts)], axis=1)], axis=1)
            dd = (np.exp(path) / np.exp(np.maximum.accumulate(path, axis=1)) - 1).min(axis=1)
            frame = pd.DataFrame({"regime": regime[starts], "stressed": stressed[starts], "valid": valid[starts], "episode": episode[starts],
                                  "fwd_total": fwd_total, "fwd_excess": fwd_excess, "vol": vol, "mdd": dd})[complete]
            frame = frame[frame["valid"] == True]                              # noqa: E712
            groups = [("ALL", frame), *[(r, frame[frame["regime"] == r]) for r in REGIMES],
                      (f"{LATEST}+STRESSED", frame[(frame["regime"] == LATEST) & (frame["stressed"] == True)])]   # noqa: E712
            for name, part in groups:
                if len(part) == 0:
                    continue
                rows.append({"instrument_id": ins, "regime": name, "horizon": label, "sessions": h, "windows": len(part), "episodes": part["episode"].nunique(),
                             "mean_total": part["fwd_total"].mean(), "median_total": part["fwd_total"].median(),
                             "mean_excess": part["fwd_excess"].mean(), "median_excess": part["fwd_excess"].median(),
                             "hit_rate_excess": (part["fwd_excess"] > 0).mean(), "p10_excess": part["fwd_excess"].quantile(0.10),
                             "mean_window_vol": part["vol"].mean(), "mean_window_maxdd": part["mdd"].mean(), "worst_window_maxdd": part["mdd"].min()})
    out = pd.DataFrame(rows)
    return out.join(ident[["asset_class", "bucket", "sub_asset_class", "display_label", "ticker"]], on="instrument_id")


def class_forward(fwd, by):
    agg = fwd.groupby([by, "regime", "horizon"]).agg(funds=("instrument_id", "nunique"), windows=("windows", "mean"), episodes=("episodes", "mean"),
                                                   mean_total=("mean_total", "mean"), mean_excess=("mean_excess", "mean"), median_excess=("median_excess", "mean"),
                                                   hit_rate=("hit_rate_excess", "mean"), p10_excess=("p10_excess", "mean"), window_vol=("mean_window_vol", "mean"),
                                                   window_maxdd=("mean_window_maxdd", "mean")).reset_index()
    return agg


# 2/4. in-regime performance -----------------------------------------------------------------------------------------
def in_regime(ident):
    m = pd.read_csv(RUN / "metrics.csv")
    m = m[(m["variant"] == "base") & (m["sample"] == "own_life")]
    keep = ["instrument_id", "regime", "overlay", "n_days", "n_episodes", "mean_excess", "annualized_volatility", "sharpe", "sharpe_ci_low", "sharpe_ci_high",
            "worst_episode_drawdown", "median_episode_drawdown", "eligible_for_ranking"]
    m = m[keep].copy()
    m["mean_excess_annual"] = m["mean_excess"] * ANN
    return m.join(ident[["asset_class", "bucket", "sub_asset_class", "display_label", "ticker"]], on="instrument_id")


def class_in_regime(m, by):
    g = m.groupby([by, "overlay", "regime"]).agg(funds=("instrument_id", "nunique"), mean_excess_annual=("mean_excess_annual", "mean"),
                                                 volatility=("annualized_volatility", "mean"), sharpe=("sharpe", "mean"),
                                                 median_episode_drawdown=("median_episode_drawdown", "mean"), worst_episode_drawdown=("worst_episode_drawdown", "min"),
                                                 sharpe_ci_excludes_zero=("sharpe_ci_low", lambda s: np.nan)).reset_index()
    ex = m.assign(ex0=((m["sharpe_ci_low"] > 0) | (m["sharpe_ci_high"] < 0))).groupby([by, "overlay", "regime"])["ex0"].mean().reset_index(name="share_ci_excludes_zero")
    return g.drop(columns="sharpe_ci_excludes_zero").merge(ex, on=[by, "overlay", "regime"])


def unconditional(iv, ident):
    d = iv[iv["label_valid"] == True].dropna(subset=["excess_return"])                # noqa: E712
    g = d.groupby("instrument_id")["excess_return"].agg(mean="mean", std="std")
    g["mean_excess_annual"], g["volatility"] = g["mean"] * ANN, g["std"] * np.sqrt(ANN)
    g["sharpe"] = g["mean_excess_annual"] / g["volatility"]
    return g.join(ident[["asset_class", "bucket", "sub_asset_class", "display_label", "ticker"]])


# 6. reliability -----------------------------------------------------------------------------------------------------
def rank_stability():
    out = {}
    r = {}
    for tag, f in (("own_life", "metrics.csv"), ("own_life_lag1", "metrics_lag1.csv")):
        m = pd.read_csv(RUN / f)
        r[tag] = m[(m["variant"] == "base") & (m["sample"] == "own_life") & (m["overlay"] == "all") & (m["regime"] == LATEST)].set_index("instrument_id")["sharpe"]
    m = pd.read_csv(RUN / "metrics.csv")
    for s in ("common_window",):
        r[s] = m[(m["variant"] == "base") & (m["sample"] == s) & (m["overlay"] == "all") & (m["regime"] == LATEST)].set_index("instrument_id")["sharpe"]
    r["stressed_overlay"] = m[(m["variant"] == "base") & (m["sample"] == "own_life") & (m["overlay"] == "stressed") & (m["regime"] == LATEST)].set_index("instrument_id")["sharpe"]
    r["ex_own_inputs"] = m[(m["variant"] == "ex_own") & (m["sample"] == "own_life") & (m["overlay"] == "all") & (m["regime"] == LATEST)].set_index("instrument_id")["sharpe"]
    base = r["own_life"]
    for tag, s in r.items():
        if tag == "own_life":
            continue
        j = pd.concat([base.rename("a"), s.rename("b")], axis=1).dropna()
        top = lambda x: set(x.nlargest(5).index)                                  # noqa: E731
        out[tag] = {"n": len(j), "spearman": round(float(j["a"].corr(j["b"], method="spearman")), 3) if len(j) > 3 else None,
                    "top5_overlap": len(top(j["a"]) & top(j["b"])), "bottom5_overlap": len(set(j["a"].nsmallest(5).index) & set(j["b"].nsmallest(5).index))}
    return out


def permutation_test(iv, ident, reps=2000, seed=5):
    """Circular-shift the regime labels against returns (preserves persistence and regime shares); statistic is the regime premium,
    the mean daily excess in the regime minus the all-session mean, annualised, averaged over the funds of each asset class."""
    d = iv[iv["label_valid"] == True]                                              # noqa: E712
    ret = d.pivot(index="end_date", columns="instrument_id", values="excess_return").sort_index()
    lab = d.pivot(index="end_date", columns="instrument_id", values="regime").reindex(ret.index)
    R = ret.to_numpy()
    L = lab.to_numpy(dtype=object)
    cols = list(ret.columns)
    cls = ident.loc[cols, "bucket"].to_numpy()
    cls_fine = ident.loc[cols, "asset_class"].to_numpy()
    T = len(R)
    rng = np.random.default_rng(seed)
    codes = {r: (L == r) for r in REGIMES}
    valid = ~np.isnan(R)

    def premium(shift):
        out = {}
        for r in REGIMES:
            m = np.roll(codes[r], shift, axis=0) & valid
            n = m.sum(axis=0)
            with np.errstate(invalid="ignore", divide="ignore"):
                mu_r = np.where(n > 20, np.nansum(np.where(m, R, 0), axis=0) / n, np.nan)
                mu_all = np.nansum(np.where(valid, R, 0), axis=0) / valid.sum(axis=0)
            out[r] = (mu_r - mu_all) * ANN
        return out

    actual = premium(0)
    null = {r: [] for r in REGIMES}
    for _ in range(reps):
        p = premium(int(rng.integers(ANN, T - ANN)))
        for r in REGIMES:
            null[r].append(p[r])
    rows = []
    for name, labels in (("bucket", cls), ("asset_class", cls_fine)):
        for grp in sorted(set(labels)):
            sel = labels == grp
            for r in REGIMES:
                a = float(np.nanmean(actual[r][sel]))
                nulls = np.array([np.nanmean(x[sel]) for x in null[r]])
                rows.append({"level": name, "group": grp, "regime": r, "premium_annual": a, "null_sd": float(np.nanstd(nulls)),
                             "p_two_sided": float((np.abs(nulls) >= abs(a)).mean()), "z": a / float(np.nanstd(nulls))})
    return pd.DataFrame(rows)


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "research/market_regime/regime_forward_study" / stamp
    out.mkdir(parents=True, exist_ok=False)
    ident = identities()
    iv = load_intervals()
    lab, episodes, summary, changes = classifications()
    summary.to_csv(out / "1_regime_summary.csv")
    episodes.to_csv(out / "1_regime_episodes.csv")
    changes.to_csv(out / "1_regime_episode_transitions.csv")
    lab[lab["regime"].isin(REGIMES)][["regime", "stressed", "G", "I", "S"]].to_csv(out / "1_daily_regime_labels.csv")
    m = in_regime(ident)
    m.to_csv(out / "2_in_regime_by_fund.csv", index=False)
    class_in_regime(m, "asset_class").to_csv(out / "2_in_regime_by_asset_class.csv", index=False)
    class_in_regime(m, "bucket").to_csv(out / "2_in_regime_by_bucket.csv", index=False)
    unc = unconditional(iv, ident)
    unc.to_csv(out / "2_unconditional_by_fund.csv")
    fwd = forward_stats(iv, ident)
    fwd.to_csv(out / "3_forward_by_fund.csv", index=False)
    class_forward(fwd, "asset_class").to_csv(out / "3_forward_by_asset_class.csv", index=False)
    class_forward(fwd, "bucket").to_csv(out / "3_forward_by_bucket.csv", index=False)
    rank = pd.read_csv(RUN / "rankings.csv", usecols=["instrument_id", "regime", "overlay", "sample", "sharpe", "rank", "sharpe_ci_low", "sharpe_ci_high"])
    rank = rank.join(ident[["asset_class", "sub_asset_class", "display_label", "ticker"]], on="instrument_id")
    rank.to_csv(out / "5_rankings_existing.csv", index=False)
    stab = rank_stability()
    perm = permutation_test(iv, ident)
    perm.to_csv(out / "6_permutation_regime_premium.csv", index=False)
    brief = json.loads(BRIEF.read_text())["summary"]
    (out / "6_rank_stability.json").write_text(json.dumps({"rank_stability_vs_own_life_primary": stab, "latest_assessment": {k: brief[k] for k in ("assessment_session", "regime", "stressed", "G", "I", "S", "persisted_state_start")}}, indent=2, default=str))
    print(out)
    print(summary.to_string())
    print(json.dumps(stab, indent=1))


if __name__ == "__main__":
    main()
