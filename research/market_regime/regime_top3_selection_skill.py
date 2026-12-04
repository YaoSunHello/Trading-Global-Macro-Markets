"""Does the walk-forward regime ranking predict the next quarter? (diagnostic on the schedule already used; no new strategy)

    PYTHONPATH=src:. python3 -m research.market_regime.regime_top3_selection_skill <run folder>

For every quarterly decision: rank correlation (Spearman) between each eligible ETF's in-regime statistic (Sharpe and excess return, computed with
data up to the decision) and its GBP total return from the decision close to the next decision close; and the average cross-sectional percentile
of the three selected ETFs' realised return (50 = no skill). Also each portfolio's quarter-by-quarter result against the S&P 500 portfolio.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from research.market_regime import regime_top3_engine_data as ed  # noqa: E402
from research.market_regime import regime_top3_selection as sel  # noqa: E402


def main(folder):
    folder = Path(folder)
    d = ed.build()
    hr, hc, hg = d["hist_returns"], d["hist_cash"], d["hist_regime"]
    px = (1 + hr.fillna(0)).cumprod()
    sched = pd.read_csv(folder / "target_schedule.csv", parse_dates=["decision"])
    dates = sorted(sched.decision.unique())
    rows = []
    for i, dt in enumerate(dates[:-1]):
        nxt = dates[i + 1]
        reg = hg.loc[dt]
        t = sel.stats_at(dt, hr, hc, hg, reg)
        fwd = (px.loc[nxt] / px.loc[dt] - 1).reindex(t.index)
        pct = fwd.rank(pct=True) * 100
        row = {"decision": dt, "regime": reg, "eligible": len(t)}
        for m in ("sharpe", "ann_excess"):
            row[f"ic_{m}"] = t[m].corr(fwd, method="spearman")
        for key, m in (("B", "ann_excess"), ("C", "sharpe")):
            chosen = sel.pick(t, m)
            row[f"{key}_selected_mean_pctile"] = pct.loc[chosen].mean()
            row[f"{key}_selected_fwd_return"] = fwd.loc[chosen].mean()
        row["universe_median_fwd"] = fwd.median()
        row["spx_fwd"] = fwd.get("ETF01", np.nan)
        rows.append(row)
    R = pd.DataFrame(rows)
    R.to_csv(folder / "8_selection_skill_by_quarter.csv", index=False)
    s = {"quarters": len(R)}
    for c in ("ic_sharpe", "ic_ann_excess", "B_selected_mean_pctile", "C_selected_mean_pctile"):
        null = 50.0 if "pctile" in c else 0.0          # no-skill value
        s[c + "_mean"] = R[c].mean()
        s[c + "_tstat_vs_no_skill"] = (R[c].mean() - null) / (R[c].std(ddof=1) / np.sqrt(len(R)))
    s["B_selected_beats_spx_share"] = float((R.B_selected_fwd_return > R.spx_fwd).mean())
    s["C_selected_beats_spx_share"] = float((R.C_selected_fwd_return > R.spx_fwd).mean())
    s["B_selected_beats_median_share"] = float((R.B_selected_fwd_return > R.universe_median_fwd).mean())
    s["C_selected_beats_median_share"] = float((R.C_selected_fwd_return > R.universe_median_fwd).mean())
    by = R.groupby("regime").agg(quarters=("decision", "size"), ic_sharpe=("ic_sharpe", "mean"), B_pctile=("B_selected_mean_pctile", "mean"), C_pctile=("C_selected_mean_pctile", "mean"))
    by.to_csv(folder / "8_selection_skill_by_regime.csv")
    pd.Series(s).to_csv(folder / "8_selection_skill_summary.csv", header=["value"])
    print(pd.Series(s).round(3).to_string()); print(by.round(2))
    # quarter-by-quarter engine NAV vs S&P 500 portfolio
    nav = pd.read_csv(folder / "2_nav_net.csv", index_col=0, parse_dates=True)
    q = nav.reindex([pd.Timestamp(x) for x in dates] + [nav.index[-1]], method="ffill").pct_change().dropna()
    q["regime_at_start"] = [hg.loc[x] for x in dates]
    q.to_csv(folder / "8_quarterly_returns_net.csv")
    print({k: float((q[k] > q["A"]).mean()) for k in ("B", "C", "D")}, "share of quarters beating A")
    print(q.groupby("regime_at_start")[["A", "B", "C", "D"]].mean().round(4))


if __name__ == "__main__":
    main(sys.argv[1])
