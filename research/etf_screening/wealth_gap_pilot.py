"""Pilot: realised wealth gap between two ETFs tracking the same benchmark, from NAV total-return series.

    PYTHONPATH=src:. python3 -m research.etf_screening.wealth_gap_pilot

EXPLORATORY, NOT A VALIDATED STUDY. Reads the latest issuer reader outputs in data/etf_screening/processed (never MacroDB).
Pairs are those whose NAV total-return history we already hold; everything else is listed as missing, not estimated.

Total-return series: accumulating classes use NAV (iShares, Xtrackers 1C); Vanguard uses fund_tr (distributions reinvested
by the reader). Both funds in a pair are in USD, so the relative gap does not depend on the investor's currency.
Answers four questions: realised annualised difference, wealth per 100,000, persistence, and what was knowable in advance.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data/etf_screening/processed"
YEAR = 252
# group, fund A, fund B (ISIN, ticker, series source, column, share class, fee % a year). Fees are CURRENT figures.
PAIRS = [
    ("MSCI World", ("IE00B4L5Y983", "SWDA", "ishares", "nav", "Acc", 0.20), ("IE00BJ0KDQ92", "XDWD", "dws", "nav", "Acc", 0.12)),
    ("S&P 500", ("IE00B5BMR087", "CSPX", "ishares", "nav", "Acc", 0.07), ("IE00B3XXRP09", "VUSA", "vanguard", "fund_tr", "Dist, reinvested", 0.07)),
]


def load(isin, source, column):
    run = sorted(PROCESSED.glob(f"{source}_*"))[-1]
    series = pd.read_parquet(run / "series" / f"{isin}.parquet")[column].dropna()
    series.index = pd.to_datetime(series.index)
    return series[~series.index.duplicated()].sort_index(), run.name


def fault_days(series, limit=0.05):
    return series[series.pct_change().abs() > limit].index.strftime("%Y-%m-%d").tolist()


def holiday_pairs(rel, limit=0.002):
    """Days where the gap moves by more than 20bp and reverses next day: valuation-timing artefacts, not returns."""
    flagged = set()
    r = rel.dropna()
    for i in range(len(r) - 1):
        if abs(r.iloc[i]) > limit and abs(r.iloc[i] + r.iloc[i + 1]) < 0.25 * abs(r.iloc[i]):
            flagged.update([r.index[i], r.index[i + 1]])
    return sorted(flagged)


def inference(rel, years, seed=7, reps=3000, block=63):
    """Annualised mean of daily relative log returns with Newey-West (21 lags) and moving-block-bootstrap intervals."""
    import statsmodels.api as sm
    x = rel.dropna().to_numpy()
    n = len(x)
    ann = 252
    fit = sm.OLS(x, np.ones(n)).fit(cov_type="HAC", cov_kwds={"maxlags": 21})
    est, se = float(fit.params[0]) * ann * 1e4, float(fit.bse[0]) * ann * 1e4
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n - block, size=(reps, int(np.ceil(n / block))))
    boot = np.array([np.concatenate([x[s:s + block] for s in row])[:n].mean() for row in starts]) * ann * 1e4
    return {"ann_bp": round(est, 2), "nw_se_bp": round(se, 2), "nw_t": round(est / se, 2),
            "nw_95ci_bp": [round(est - 1.96 * se, 1), round(est + 1.96 * se, 1)],
            "boot_95ci_bp": [round(float(np.percentile(boot, 2.5)), 1), round(float(np.percentile(boot, 97.5)), 1)],
            "boot_p_two_sided": round(float(min(1.0, 2 * min((boot <= 0).mean(), (boot >= 0).mean()))), 3)}   # share of resamples on each side of zero


def hit_rate_ci(ex, flag, seed=11, reps=3000, block=12):
    """Hit rate with a circular block bootstrap over monthly windows (forward windows overlap by 11 months)."""
    rng = np.random.default_rng(seed)
    hit = flag.to_numpy().astype(float)
    n = len(hit)
    idx = np.arange(n)
    draws = []
    for _ in range(reps):
        picks = np.concatenate([(idx + 0)[(np.arange(block) + st) % n] for st in rng.integers(0, n, size=int(np.ceil(n / block)))])[:n]
        draws.append(hit[picks].mean())
    return [round(float(np.percentile(draws, 2.5)), 3), round(float(np.percentile(draws, 97.5)), 3)]


def analyse(group, a, b):
    sa, run_a = load(a[0], a[2], a[3])
    sb, run_b = load(b[0], b[2], b[3])
    both = pd.concat([sa.rename("a"), sb.rename("b")], axis=1).dropna()       # common dealing days only
    years = (both.index[-1] - both.index[0]).days / 365.25
    log = np.log(both)
    gap = log["a"] - log["b"]                                                  # cumulative log relative return
    ann = float(gap.iloc[-1] - gap.iloc[0]) / years
    wa, wb = 100_000 * both["a"].iloc[-1] / both["a"].iloc[0], 100_000 * both["b"].iloc[-1] / both["b"].iloc[0]
    out = {"group": group, "fund_a": a[1], "fund_b": b[1], "start": str(both.index[0].date()), "end": str(both.index[-1].date()),
           "years": round(years, 2), "common_days": len(both),
           "ann_return_a_pct": round((np.exp(np.log(both["a"].iloc[-1] / both["a"].iloc[0]) / years) - 1) * 100, 3),
           "ann_return_b_pct": round((np.exp(np.log(both["b"].iloc[-1] / both["b"].iloc[0]) / years) - 1) * 100, 3),
           "ann_diff_bp": round(ann * 1e4, 1), "wealth_a_per_100k": round(wa), "wealth_b_per_100k": round(wb), "wealth_gap": round(wa - wb),
           "faults_a": fault_days(sa), "faults_b": fault_days(sb), "runs": [run_a, run_b]}
    rel = gap.diff()
    arte = holiday_pairs(rel)
    out["timing_artefact_days"] = [str(t.date()) for t in arte]
    out["inference_all_days"] = inference(rel, years)
    out["inference_excl_artefacts"] = inference(rel.drop(arte), years)
    # Q3 persistence: rolling relative return over 1y and 3y windows, calendar years, two halves
    for label, n in (("1y", YEAR), ("3y", 3 * YEAR)):
        roll = (gap - gap.shift(n)).dropna()
        out[f"roll_{label}_share_a_ahead"] = round(float((roll > 0).mean()), 3) if len(roll) else None
        out[f"roll_{label}_mean_bp"] = round(float(roll.mean()) * 1e4, 1) if len(roll) else None
        out[f"roll_{label}_min_max_bp"] = [round(float(roll.min()) * 1e4), round(float(roll.max()) * 1e4)] if len(roll) else None
    cal = gap.groupby(gap.index.year).agg(lambda s: s.iloc[-1] - s.iloc[0]) * 1e4
    out["calendar_years_bp"] = {int(y): round(float(v), 1) for y, v in cal.items()}
    out["calendar_years_a_ahead"] = f"{int((cal > 0).sum())} of {len(cal)}"
    mid = len(gap) // 2
    out["first_half_bp_a_yr"] = round(float(gap.iloc[mid] - gap.iloc[0]) / ((both.index[mid] - both.index[0]).days / 365.25) * 1e4, 1)
    out["second_half_bp_a_yr"] = round(float(gap.iloc[-1] - gap.iloc[mid]) / ((both.index[-1] - both.index[mid]).days / 365.25) * 1e4, 1)
    # Q4 ex-ante: could the better fund have been named at the start of each 12-month window?
    month_ends = both.resample("ME").last().index
    ends = [both.index[both.index.get_indexer([d], method="pad")[0]] for d in month_ends if d >= both.index[0]]
    rows = []
    for t in ends:
        i = both.index.get_loc(t)
        if i + YEAR >= len(both) or i < 3 * YEAR:
            continue
        fwd = float(gap.iloc[i + YEAR] - gap.iloc[i])
        trail = float(gap.iloc[i] - gap.iloc[i - 3 * YEAR])
        rows.append({"date": t, "fwd_bp": fwd * 1e4, "trail_bp": trail * 1e4})
    ex = pd.DataFrame(rows)
    cheaper_a = a[5] < b[5]
    out["fee_diff_bp_a_minus_b"] = round((a[5] - b[5]) * 100, 1)
    if len(ex):
        out["ex_ante_windows"] = len(ex)
        out["trailing_3y_rule_hit_rate"] = round(float(((ex["trail_bp"] > 0) == (ex["fwd_bp"] > 0)).mean()), 3)
        out["trailing_3y_rule_hit_ci"] = hit_rate_ci(ex, (ex["trail_bp"] > 0) == (ex["fwd_bp"] > 0))
        out["trailing_3y_rule_mean_fwd_bp_following_leader"] = round(float(np.where(ex["trail_bp"] > 0, ex["fwd_bp"], -ex["fwd_bp"]).mean()), 1)
        out["fee_rule_hit_rate"] = None if a[5] == b[5] else round(float(((ex["fwd_bp"] > 0) == cheaper_a).mean()), 3)
        out["fee_rule_hit_ci"] = None if a[5] == b[5] else hit_rate_ci(ex, (ex["fwd_bp"] > 0) == cheaper_a)
        out["fee_rule_mean_fwd_bp_following_cheaper"] = None if a[5] == b[5] else round(float(np.where(cheaper_a, ex["fwd_bp"], -ex["fwd_bp"]).mean()), 1)
    return out


def main():
    results = [analyse(*p) for p in PAIRS]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = PROCESSED / f"wealth_gap_pilot_{stamp}"
    out.mkdir(parents=True, exist_ok=False)
    (out / "results.json").write_text(json.dumps(results, indent=2, default=str))
    for r in results:
        print(json.dumps(r, indent=1, default=str))
    print(out)


if __name__ == "__main__":
    main()
