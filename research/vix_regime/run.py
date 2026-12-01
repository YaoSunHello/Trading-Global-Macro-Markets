"""Six independent VIX-regime ETF/SPY rotation backtests using the existing reusable pipeline."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
from pathlib import Path
import uuid

import pandas as pd

from signal_backtest.evaluation import EvaluationSpec
from signal_backtest.execution import ExecutionSpec
from signal_backtest.market import MarketData
from signal_backtest.pipeline import run_pipeline
from signal_backtest.provenance import FrozenRun
from signal_backtest.reporting import ReportingSpec, _metrics
from signal_backtest.signals import SignalDefinition
from signal_backtest.sizing import SizingSpec
from .data import CANDIDATES, load_data, pair_inputs
from .rule import VixRegimeRule
from research_reporting import COLORS, SERIES, chart_style, export_chart, style_identity


def study(out, *, start=None, end=None, reconstruct=False, signal_mode="precomputed"):
    versions, all_markets, session_dates = load_data(start, end, reconstruct=reconstruct)
    decisions = all_markets.synchronized_calendar()
    sizing = SizingSpec(allocation=.98, per_asset_limit=.98, gross_limit=.98, net_max=.98,
                        cash_reserve=.02, cost_buffer=.001, invalid_response="exit",
                        repeated_entry="ignore", rebalance="on_change")
    execution = ExecutionSpec(initial_cash=100_000, commission_fraction=.0005, slippage_fraction=.0005,
                              signal_mode=signal_mode)
    reporting = ReportingSpec()
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob("*.py"))}
    theme_path = Path(__file__).resolve().parents[2] / "yao-secret-theme.md"
    presentation = style_identity(theme_path)
    spec = {"study": "VIX maturity-slope ETF/SPY rotation", "candidates": CANDIDATES,
            "fallback": "SPY", "signal": "previous-session VIX >= VIX3M selects candidate; otherwise SPY",
            "equality": "candidate", "invalid": "cash", "eVRP": "not tested",
            "allocation": sizing, "execution": execution, "reporting": reporting,
            "horizons": (1, 5, 21, 63), "primary_horizon": 21,
            "start": decisions[0], "end": decisions[-1], "sessions": len(decisions),
            "inference": "descriptive only; no p-values, ranking validation or reserved-period claim",
            "source_hashes": sources, "exchange_calendars": importlib.metadata.version("exchange-calendars"),
            "reporting_style": presentation}
    bundle = FrozenRun.create(out, spec, all_markets.identities())
    bundle.write_frame("index_data", versions)
    bundle.write_frame("market_data", pd.concat([all_markets.bars(a).reset_index().assign(asset=a) for a in (*CANDIDATES, "SPY")], ignore_index=True))
    rows, conditional, curves, signal_rows = [], [], [], []
    try:
        for candidate in CANDIDATES:
            print(f"Running {candidate}/SPY: {len(decisions)} common sessions", flush=True)
            reporting = ReportingSpec(benchmark="SPY")
            inputs = pair_inputs(versions, candidate)
            markets = MarketData({a: all_markets.bars(a) for a in (candidate, "SPY")},
                                 all_markets.convention, all_markets.identities())
            definition = SignalDefinition("vix_regime_rotation", "4", {candidate: "VIX.close", "SPY": "VIX.close"},
                                          ("score", "long_conditions"), "fractional_maturity_slope",
                                          "VIX3M/VIX - 1; nonpositive selects candidate, positive selects SPY")
            rule = VixRegimeRule(definition, candidate, session_dates)
            evaluation = EvaluationSpec(targets=(candidate,), horizons_sessions=(1, 5, 21, 63),
                                        benchmark=None, continuous=True, dependence="descriptive_only")
            result = run_pipeline(bundle.path / candidate, rule, inputs, markets, decisions,
                                  evaluation, sizing, execution, reporting, mode="both")
            m = result["performance"]
            signal = result["outputs"]["signals"]
            selected = signal[signal.asset_id.eq(candidate)]
            row = {"asset": candidate, "start": decisions[0], "end": decisions[-1],
                   "valid_decisions": int(selected.valid.sum()), "invalid_decisions": int((~selected.valid).sum()),
                   "candidate_decisions": int(selected.entry_long.eq(True).sum()),
                   "spy_decisions": int(selected.exit_long.eq(True).sum()),
                   **{k: m[k] for k in ("total_return", "cagr", "annualized_volatility", "sharpe", "maximum_drawdown",
                                        "commission_cost", "slippage_cost", "one_way_turnover", "fill_count", "order_failures",
                                        "mean_gross_exposure", "pending_at_end")},
                   "asset_buy_hold_total_return": m["benchmark"]["total_return"],
                   "asset_buy_hold_cagr": m["benchmark"]["cagr"]}
            bh = 100_000 * markets.bars(candidate).close / markets.bars(candidate).close.iloc[0]
            bh_metrics, _ = _metrics(bh, 100_000, decisions[0], reporting)
            row.update(asset_buy_hold_total_return=bh_metrics["total_return"], asset_buy_hold_cagr=bh_metrics["cagr"])
            row.update({f"asset_buy_hold_{k}": v for k, v in bh_metrics.items()})
            row["total_return_difference"] = row["total_return"] - bh_metrics["total_return"]
            row["cagr_difference"] = None if row["cagr"] is None else row["cagr"] - bh_metrics["cagr"]
            spy_metrics = m["benchmark"]
            row.update({f"spy_buy_hold_{k}": spy_metrics[k] for k in
                        ("total_return", "cagr", "annualized_volatility", "sharpe", "maximum_drawdown")})
            row["spy_total_return_difference"] = row["total_return"] - spy_metrics["total_return"]
            row["spy_cagr_difference"] = None if row["cagr"] is None else row["cagr"] - spy_metrics["cagr"]
            rows.append(row)
            conditional.append(result["outputs"]["signal_evaluation"])
            table = result["outputs"]["signal_evaluation"]
            primary = table[(table["sample"] == "all") & (table.horizon_sessions == 21)]
            def estimate(outcome, analysis):
                cell = primary[(primary.outcome == outcome) & (primary.analysis == analysis)].iloc[0]
                return float(cell.descriptive_estimate), int(cell.observations)
            contango, n_contango = estimate("forward_return", "entry_long=false")
            other, n_other = estimate("forward_return", "entry_long=true")
            unconditional, _ = estimate("forward_return", "unconditional")
            signal_rows.append(dict(asset=candidate, contango_mean_21=contango, other_mean_21=other,
                                    contango_minus_other=contango-other, unconditional_mean_21=unconditional,
                                    contango_labels=n_contango,
                                    backwardation_or_equal_labels=n_other))
            curves.append(result["outputs"]["equity_curve"][["timestamp", "equity"]].assign(strategy=candidate))
        comparison = pd.DataFrame(rows)
        bundle.write_frame("comparison", comparison)
        bundle.write_frame("signal_comparison", pd.concat(conditional, ignore_index=True))
        bundle.write_frame("primary_signal_summary", pd.DataFrame(signal_rows))
        bundle.write_frame("strategy_curves", pd.concat(curves, ignore_index=True))
        # Human-readable audit and summary use existing, already-frozen run outputs only.
        lines = ["# VIX maturity-slope ETF/SPY rotation comparison", "",
                 f"Common sample: {decisions[0].date()}–{decisions[-1].date()}, {len(decisions)} completed sessions.", "",
                 "**Descriptive in-sample research with reconstructed availability; not validated predictive evidence.**", "",
                 "Previous-session VIX < VIX3M selects SPY; VIX >= VIX3M selects the candidate. "
                 "Missing/unpaired/stale inputs select cash. No eVRP, VIX ETN, short or VIX-dependent sizing is used.", "",
                 "Each ETF has an independent $100,000 portfolio, 98% fixed allocation with 2% cash reserve. "
                 "Commission and slippage are each 5bp per side (illustrative, not calibrated to Trading 212). "
                 "Sizing is on intent changes, with portfolio constraint overrides. Reductions complete before additions; "
                 "switches can include an extra cash session. Cash earns zero.", "",
                 "| Candidate | Net total return | CAGR | Sharpe | Max drawdown | Asset buy-and-hold CAGR* | SPY buy-and-hold CAGR* | CAGR minus SPY |",
                 "|---|---:|---:|---:|---:|---:|---:|---:|"]
        def pct(value):
            return "unavailable" if value is None or pd.isna(value) else f"{value:.2%}"
        for r in rows:
            sharpe = "unavailable" if r["sharpe"] is None else f"{r['sharpe']:.2f}"
            lines.append(f"| {r['asset']} | {pct(r['total_return'])} | {pct(r['cagr'])} | {sharpe} | "
                         f"{pct(r['maximum_drawdown'])} | {pct(r['asset_buy_hold_cagr'])} | "
                         f"{pct(r['spy_buy_hold_cagr'])} | {pct(r['spy_cagr_difference'])} |")
        lines += ["", "*Buy-and-hold comparators are frictionless, fully invested from the first close; "
                  "they are context, not cost- or exposure-matched control portfolios.", "",
                  "## Signal information", "",
                  "21 sessions is the declared primary forward horizon; 1, 5 and 63 are exploratory. "
                  "Labels start at the next open. `entry_long=false` on the candidate denotes contango; "
                  "`entry_long=true` denotes backwardation or equality. "
                  "Labels describe asset outcomes even if the signal changes during the horizon; they are not portfolio trades.", "",
                  "See `signal_comparison.csv` for conditional and unconditional means and continuous slopes. "
                  "Overlapping labels and six candidate comparisons do not constitute independent tests. "
                  "No confidence intervals or winner-selection claim are made.", "",
                  "## Data and reproducibility", "",
                  "XOP is oil/gas exploration and production equities, not crude oil; XAR includes aerospace and defense; "
                  "IEF is a 7–10-year Treasury ETF, not an exact constant 10-year bond index.", "",
                  "Yahoo latest restated histories are stored centrally in MacroDB. All OHLC use one adj_close/close "
                  "factor; volume uses its inverse. This embeds dividends in adjusted units and cannot recreate "
                  "historical raw-share fills. VIX/VIX3M uses implied-volatility index maturities, not traded futures roll yield.", "",
                  "Index values are reconstructed as available at the following midnight ET. The rule requires "
                  "the exact preceding XNYS session for both indices; no silent forward-filling is allowed. "
                  "Original ingestion timestamps and lineage are retained. The exchange calendar includes early closes.", "",
                  "The user supplied the regime direction and asset list. This 21-session horizon, sizing, costs and timing "
                  "were chosen as explicit implementation assumptions before this run, not optimized on outcomes. "
                  "This run has no untouched holdout and does not establish profitability out of sample.", "",
                  "Per-asset directories contain frozen specifications, signals, labels, orders, fills, positions and performance. "
                  "Existing research outputs were not overwritten."]
        pos = lines.index("## Data and reproducibility")
        primary_lines = ["| Candidate | Contango mean 21-session return | Backwardation/equality mean | Contango labels | Other labels |",
                         "|---|---:|---:|---:|---:|"]
        for r in signal_rows:
            primary_lines.append(f"| {r['asset']} | {pct(r['contango_mean_21'])} | {pct(r['other_mean_21'])} | "
                                 f"{r['contango_labels']} | "
                                 f"{r['backwardation_or_equal_labels']} |")
        lines[pos:pos] = primary_lines + ["", "These are overlapping gross forward outcomes, not compoundable portfolio returns.", ""]
        (bundle.path / "SUMMARY.md").write_text("\n".join(lines) + "\n")
        plot_comparison(bundle.path, curves, all_markets)
        current_sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob("*.py"))}
        if current_sources != sources:
            raise RuntimeError("Study source changed during the frozen run")
        if style_identity(theme_path) != presentation:
            raise RuntimeError("Report style changed during the frozen run")
        bundle.verify(spec, all_markets.identities())
        bundle.write_json("run_metadata", {"status": "complete", "frozen_sha256": bundle.sha256,
                                           "completed_at": datetime.now(timezone.utc).isoformat()})
        return comparison
    except Exception as exc:
        bundle.write_json("failure", {"status": "failed", "error_type": type(exc).__name__, "message": str(exc)})
        raise


def plot_comparison(out, curves, markets, *, drawdown=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    with chart_style():
        fig, axes = plt.subplots(3, 2, figsize=(13, 12))
        try:
            for ax, frame in zip(axes.flat, curves):
                asset = frame.strategy.iloc[0]
                equity = pd.Series(frame.equity.to_numpy(), index=pd.to_datetime(frame.timestamp, utc=True))
                prices = markets.bars(asset).close
                spy = markets.bars("SPY").close
                if drawdown:
                    prices, spy = prices.reindex(equity.index), spy.reindex(equity.index)
                    strategy = equity / equity.cummax().clip(lower=100_000) - 1
                    prices, spy = prices / prices.cummax() - 1, spy / spy.cummax() - 1
                    ax.yaxis.set_major_formatter(PercentFormatter(1))
                else:
                    strategy = equity / 100_000
                    prices, spy = prices / prices.iloc[0], spy / spy.iloc[0]
                    ax.set_yscale("log")
                ax.plot(strategy.index, strategy, color=SERIES[0], label="Strategy (net)")
                ax.plot(prices.index, prices, color=COLORS["slate"], linestyle="--",
                        label=f"{asset} buy-and-hold")
                ax.plot(spy.index, spy, color=COLORS["slate"], linestyle=":",
                        label="SPY buy-and-hold")
                ax.set(ylabel="Drawdown" if drawdown else "Wealth / initial capital",
                       title=f"{asset}: strategy and benchmarks")
                ax.legend(fontsize=8)
            fig.suptitle("VIX regime rotation: historical " + ("drawdowns" if drawdown else "wealth"))
            as_of = max(pd.to_datetime(frame.timestamp, utc=True).max() for frame in curves).date()
            return export_chart(
                fig, Path(out) / ("drawdowns.png" if drawdown else "comparison.png"),
                source="Yahoo via MacroDB; reconstructed adjusted history; frictionless buy-and-hold",
                as_of=f"{as_of} (last plotted session, not a historical vintage cutoff)",
            )
        finally:
            plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--reconstruct-market-availability", action="store_true")
    parser.add_argument("--signal-mode", choices=("precomputed", "incremental"), default="precomputed")
    args = parser.parse_args()
    out = args.out or Path("data/backtests") / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-vix-regime-" + uuid.uuid4().hex[:8])
    result = study(out, start=args.start, end=args.end, reconstruct=args.reconstruct_market_availability,
                   signal_mode=args.signal_mode)
    print(result.to_string(index=False))
    print("Report:", out / "SUMMARY.md")


if __name__ == "__main__":
    main()
