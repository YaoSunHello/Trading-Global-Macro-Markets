"""Quarterly regime Top-3 vs S&P 500, executed by the repo's src/signal_backtest engine (Backtrader, next-open market fills).

    PYTHONPATH=src:. python3 -m research.market_regime.regime_top3_engine [output root]

Pieces (nothing in src/ is modified):
  * ScheduledWeightRule : a SignalRule whose score is the walk-forward target weight for (decision, asset), looked up from the schedule built
                          by regime_top3_selection.py. The schedule is hashed into the rule configuration, so the frozen run records it.
  * ScoreWeightSizer    : a PositionSizer that turns each score into whole units: floor(score * INVEST * equity / decision close).
  * run_pipeline        : the engine's own pipeline (frozen run, signal analysis, order ledger, fills, equity curve).
Five portfolios (A S&P 500, B Top-3 return, C Top-3 Sharpe, D static Sharpe, D2 static return), each net (10 bp commission + 10 bp
slippage per side, the ExecutionSpec defaults) and gross (0 bp).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from signal_backtest.evaluation import EvaluationSpec  # noqa: E402
from signal_backtest.execution import ExecutionSpec  # noqa: E402
from signal_backtest.inputs import InputPolicy, InputRequirement, PointInTimeInputs, Universe  # noqa: E402
from signal_backtest.market import MarketData, PriceConvention  # noqa: E402
from signal_backtest.pipeline import run_pipeline  # noqa: E402
from signal_backtest.provenance import frame_hash, utc  # noqa: E402
from signal_backtest.reporting import ReportingSpec  # noqa: E402
from signal_backtest.signals import SignalDefinition  # noqa: E402
from signal_backtest.sizing import SizingSpec  # noqa: E402

from research.market_regime import regime_top3_engine_data as ed  # noqa: E402
from research.market_regime import regime_top3_selection as sel  # noqa: E402

CAPITAL = 100_000.0
INVEST = 0.95                 # share of equity targeted; the 5% buffer absorbs open gaps (0.98/0.99 caused Margin rejections that left an ETF unfilled for a quarter); cash earns 0 in the engine
SPX = "ETF01"
PORTFOLIOS = {"A": "S&P 500 buy & hold", "B": "Regime Top 3 (return)", "C": "Regime Top 3 (Sharpe)",
              "D": "Static Top 3 (Sharpe, training window)", "D2": "Static Top 3 (return, training window; supplementary)"}
SPEC_NET = ExecutionSpec(initial_cash=CAPITAL)       # 10 bp commission + 10 bp slippage per side (engine defaults)
SPEC_GROSS = ExecutionSpec(initial_cash=CAPITAL, commission_fraction=0.0, slippage_fraction=0.0)


@dataclass(frozen=True)
class ScheduledWeightRule:
    definition: SignalDefinition
    schedule: dict          # {utc decision timestamp: {asset: weight}}
    label: str = ""

    def configuration(self):
        flat = sorted((str(k), sorted(v.items())) for k, v in self.schedule.items())
        return {"type": "scheduled_weight", "label": self.label, "definition": self.definition,
                "schedule_sha256": frame_hash(pd.DataFrame({"x": [json.dumps(flat)]}))}

    def evaluate(self, snapshot, asset_id):
        series = self.definition.asset_series[asset_id]
        history = snapshot.history(series, limit=5)
        reason = snapshot.invalid_reason(series)
        weights = self.schedule.get(snapshot.decision_ts)
        if weights is None:
            reason = reason or "no_scheduled_decision"
        blank = {"score": None, "entry_long": None, "exit_long": None, "entry_short": None, "exit_short": None}
        values = dict(blank)
        if not reason:
            values["score"] = float(weights.get(asset_id, 0.0))
        warnings = {"reconstructed_availability"} if (not history.empty and history.reconstructed.any()) else set()
        if not history.empty and (~history.pit_reliable | history.estimated).any():
            warnings.add("unverified_or_estimated_input")
        from signal_backtest.provenance import canonical
        return {**values, "valid": not bool(reason), "invalid_reason": reason,
                "available_at": snapshot.decision_ts if history.empty else history.effective_available_at.max(),
                "input_lineage": canonical(history.bronze_id.tolist()), "input_hash": frame_hash(history),
                "availability_warnings": canonical(sorted(warnings))}


class ScoreWeightSizer:
    def __init__(self, invest=INVEST):
        self.invest = invest

    def configuration(self):
        return {"type": "score_is_target_weight", "invest_fraction": self.invest, "rounding": "floor to whole adjusted units"}

    def plan(self, signals, state):
        rows = []
        for r in signals.to_dict("records"):
            a = r["asset_id"]
            w = float(r["score"]) * self.invest if r["valid"] and r["score"] is not None and np.isfinite(r["score"]) else float(
                state.units[a] * state.prices[a] / state.equity)      # invalid signal: keep what is held
            units = int(np.floor(w * state.equity / state.prices[a])) if r["valid"] else int(state.units[a])
            rows.append({"decision_ts": state.decision_ts, "asset_id": a, "target_units": units, "target_weight": w})
        return pd.DataFrame(rows)


def make_inputs(data, assets):
    ver = data["versions"]
    keep = {a.replace("ETF", "UCITS_ETF") + ".adj_close" for a in assets}
    v = ver[ver.series_id.isin(keep)].reset_index(drop=True)
    reqs = [InputRequirement(a.replace("ETF", "UCITS_ETF") + ".adj_close", "7d", "yahoo") for a in sorted(assets)]
    return PointInTimeInputs(v, reqs, InputPolicy(allow_reconstructed=True),
                             Universe(assets, note="Fixed set of 33 verified London-listed ETFs with complete common-calendar bars"))


def run_portfolio_engine(out_dir, key, schedule_rows, data, spec, tag):
    assets = sorted({a for _, _, w in schedule_rows for a in w} | {SPX})
    held = sorted({a for _, _, w in schedule_rows for a in w})
    first_close = data["close_ts"][data["calendar"].get_loc(schedule_rows[0][0])]
    bars = {a: data["bars"][a][data["bars"][a].index >= first_close] for a in assets}      # every portfolio is evaluated from the first decision close
    convention = PriceConvention(basis="uniformly_adjusted_ohlc", corporate_actions="uniform_back_adjustment",
                                 dividends="embedded_in_all_adjusted_prices", reconstructed=True,
                                 availability_note="Yahoo restated history, GBP-converted at ECB daily reference rates; all OHLC scaled by adj_close/close; "
                                                   "high/low widened to the open/close envelope; bad zero-volume bars and sessions missing for any ETF removed")
    market = MarketData(bars, convention, {f"adj_close_versions:{a}": frame_hash(data["versions"][data["versions"].series_id == a.replace("ETF", "UCITS_ETF") + ".adj_close"]) for a in assets})
    inputs = make_inputs(data, held)
    close = data["close_ts"]
    cal = data["calendar"]
    sched = {utc(close[cal.get_loc(d)]): w for d, _, w in schedule_rows}
    definition = SignalDefinition(f"regime_top3_quarterly_{key}", "1", {a: a.replace("ETF", "UCITS_ETF") + ".adj_close" for a in held},
                                  ("score",), "target_weight_fraction", "higher means a larger target allocation")
    rule = ScheduledWeightRule(definition, sched, PORTFOLIOS[key])
    decisions = pd.DatetimeIndex(sorted(sched))
    evaluation = EvaluationSpec(targets=(held[0],), horizons_sessions=(63,), benchmark=None, conditions=())
    sizing = SizingSpec(allocation=1.0, per_asset_limit=1.0, gross_limit=1.0, net_max=1.0, cash_reserve=0.0, cost_buffer=0.0)
    res = run_pipeline(Path(out_dir) / f"{key}_{tag}", rule, inputs, market, decisions, evaluation, sizing, spec,
                       ReportingSpec(benchmark=SPX), "both", ScoreWeightSizer())
    return res


def main(root=None):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = Path(root) if root else ROOT / "research/market_regime/regime_top3_engine_runs"
    out = root / stamp
    out.mkdir(parents=True)
    data = ed.build()
    cal, hr, hc, hg = data["calendar"], data["hist_returns"], data["hist_cash"], data["hist_regime"]
    last_label = hg.last_valid_index()
    pool = sel.decision_dates(cal, cal[0], last_label)
    d0 = sel.first_eligible_decision(pool, hr, hc, hg)
    dates = [d for d in pool if d >= d0]
    schedule, audit, static = sel.build_schedule(dates, hr, hc, hg, SPX)
    leaks = sel.leakage_check(dates, hr, hc, hg)
    if leaks:
        raise RuntimeError(f"look-ahead detected at {leaks}")
    cfg = {"engine": "src/signal_backtest run_pipeline (Backtrader, market_next_open)", "decision_rule": "last London session on or before the 15th of Mar/Jun/Sep/Dec",
           "first_decision": str(d0.date()), "last_decision": str(dates[-1].date()), "n_decisions": len(dates), "end_of_data": str(cal[-1].date()),
           "min_obs": sel.MIN_OBS, "min_episodes": sel.MIN_EPISODES, "k": sel.K, "capital": CAPITAL, "invest_fraction": INVEST,
           "cost_net_one_way": SPEC_NET.commission_fraction + SPEC_NET.slippage_fraction, "static_selection": static,
           "tradable": data["tradable"], "dropped": data["dropped"], "junk_bars_removed": {k: v for k, v in data["junk_bars"].items() if v},
           "sessions": len(cal), "regime_labels": "sealed run 20261125T231059Z-6fbd7372 historical_labels (prior-session label governs a return)"}
    (out / "config.json").write_text(json.dumps(cfg, indent=2, default=str))
    audit.to_csv(out / "ranking_audit.csv", index=False)
    rows = [{"portfolio": k, "decision": d, "regime": r, "asset": a, "weight": w} for k, v in schedule.items() for d, r, ws in v for a, w in ws.items()]
    pd.DataFrame(rows).to_csv(out / "target_schedule.csv", index=False)
    summary = {}
    for key in PORTFOLIOS:
        for tag, spec in (("net", SPEC_NET), ("gross", SPEC_GROSS)):
            res = run_portfolio_engine(out, key, schedule[key], data, spec, tag)
            summary[f"{key}_{tag}"] = {"run": str(res["run"].path), "final_equity": float(res["outputs"]["equity_curve"].equity.iloc[-1])}
            print(key, tag, summary[f"{key}_{tag}"]["final_equity"], flush=True)
    (out / "engine_runs.json").write_text(json.dumps(summary, indent=2))
    print(out)
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
