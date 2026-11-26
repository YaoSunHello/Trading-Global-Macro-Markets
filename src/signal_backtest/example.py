"""Offline hand-calculated demonstration plus an explicitly reconstructed local-data option."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

import pandas as pd

from .evaluation import EvaluationSpec
from .execution import ExecutionSpec
from .inputs import InputPolicy, InputRequirement, PointInTimeInputs, Universe
from .market import MarketData, PriceConvention
from .pipeline import run_pipeline
from .provenance import frame_hash
from .reporting import ReportingSpec
from .signals import MomentumRule, SignalDefinition
from .sizing import SizingSpec


def fixture():
    dates = pd.date_range("2024-01-08", periods=5, freq="B")
    closes = dates.tz_localize("UTC") + pd.Timedelta(hours=21)
    opens = dates.tz_localize("UTC") + pd.Timedelta(hours=14, minutes=30)
    bars, versions = {}, []
    for asset, opening, closing in (
            ("DEMO_A", [10, 10, 12, 12, 10], [10, 12, 12, 10, 10]),
            ("DEMO_B", [10] * 5, [10] * 5)):
        bars[asset] = pd.DataFrame({"open_ts": opens, "open": opening, "close": closing,
                                   "high": [max(o, c) + 1 for o, c in zip(opening, closing)],
                                   "low": [min(o, c) - 1 for o, c in zip(opening, closing)],
                                   "volume": [1000] * 5}, index=closes)
        for when, price in zip(closes, closing):
            versions.append({"series_id": f"{asset}.close", "observation_date": when,
                             "value": float(price), "availability_ts": when, "availability_basis": "publication_ts",
                             "pit_reliable": True, "bronze_id": len(versions) + 1, "dq_status": "ok",
                             "ingested_at": when, "dq_flags": []})
    requirements = [InputRequirement(f"{asset}.close", "4d") for asset in bars]
    inputs = PointInTimeInputs(pd.DataFrame(versions), requirements, universe=Universe(bars))
    convention = PriceConvention(availability_note="Handcrafted fixture prices, not real market evidence")
    return inputs, MarketData(bars, convention), closes


def local_fixture(symbol, sessions, reconstruct):
    """Reads only the local database. Restated adjusted history is not a vintage archive."""
    from macrodb import MacroDB
    if not reconstruct:
        raise ValueError("Local historical example requires --reconstruct-market-availability; "
                         "ingestion-only history must not be backdated silently")
    db = MacroDB(read_only=True)
    try:
        fields = ("open", "high", "low", "close", "volume", "adj_close")
        source_frames = {field: db.get(f"{symbol}.{field}", provider="yahoo", quality="usable",
                                      include_estimates=False) for field in fields}
        latest = {field: source.set_index("observation_date").value for field, source in source_frames.items()}
        frame = pd.DataFrame(latest).tail(sessions)
        if frame.isna().any().any():
            raise ValueError("Selected local sessions contain missing fields; enrich the database first")
        if len(frame) < 3:
            raise ValueError("Local example needs at least three complete OHLCV and adjusted-close sessions")
        raw_versions = db.get(f"{symbol}.adj_close", provider="yahoo", vintage="all",
                              quality="all", include_estimates=False)
        frame.index = pd.DatetimeIndex(frame.index).tz_localize("America/New_York") + pd.Timedelta(hours=16)
        frame.index = frame.index.tz_convert("UTC")
        frame["open_ts"] = (frame.index.tz_convert("America/New_York").normalize() +
                            pd.Timedelta(hours=9, minutes=30)).tz_convert("UTC")
        factor = frame.adj_close / frame.close
        for field in ("open", "high", "low", "close"):
            frame[field] *= factor
        frame["volume"] /= factor
        raw_versions["original_available_at"] = raw_versions.availability_ts
        raw_versions["observation_date"] = (
            pd.to_datetime(raw_versions.observation_date).dt.tz_localize("America/New_York") +
            pd.Timedelta(hours=16)).dt.tz_convert("UTC")
        raw_versions["availability_ts"] = raw_versions.observation_date
        raw_versions["availability_basis"] = "reconstructed_market_close"
        raw_versions["assumption"] = "Restated Yahoo adjusted prices assumed known at their original session closes"
        raw_versions["pit_reliable"] = False
        policy = InputPolicy(allow_reconstructed=True)
        inputs = PointInTimeInputs(raw_versions, [InputRequirement(f"{symbol}.adj_close", "7d", "yahoo")],
                                   policy, Universe([symbol], note="Fixed instrument, not historical S&P 500 membership"))
        convention = PriceConvention(
            basis="uniformly_adjusted_ohlc", corporate_actions="uniform_back_adjustment",
            dividends="embedded_in_all_adjusted_prices", reconstructed=True,
            availability_note="Yahoo restated history: original historical vintages unavailable; "
                              "all OHLC scaled by the same adj_close/raw_close factor")
        hashes = {f"{symbol}.{field}": frame_hash(source) for field, source in source_frames.items()}
        return inputs, MarketData({symbol: frame.drop(columns="adj_close")}, convention, hashes), frame.index
    finally:
        db.close()


def example_run(out, mode="both", signal_mode="precomputed", runonce=False, local_symbol=None,
                sessions=60, reconstruct=False):
    inputs, market, decisions = local_fixture(local_symbol, sessions, reconstruct) if local_symbol else fixture()
    mapping = {asset: f"{asset}.adj_close" if local_symbol else f"{asset}.close" for asset in market.assets}
    definition = SignalDefinition("fixed_momentum_demo", "1", mapping, ("score", "long_conditions"),
                                  "fractional_return", "higher means stronger trailing return")
    rule = MomentumRule(definition)
    evaluation = EvaluationSpec(targets=market.assets, horizons_sessions=(1, 2),
                                benchmark=market.assets[-1] if len(market.assets) > 1 else None)
    sizing = SizingSpec(allocation=.5, per_asset_limit=.5, gross_limit=.8, net_max=.8, cash_reserve=.2)
    execution = ExecutionSpec(initial_cash=1000, commission_fraction=.01, slippage_fraction=.01,
                              signal_mode=signal_mode, runonce=runonce)
    result = run_pipeline(out, rule, inputs, market, decisions, evaluation, sizing, execution,
                          ReportingSpec(benchmark=market.assets[-1]), mode)
    if mode == "both" and not local_symbol:
        # 41 shares: buy at 12.12 + 1% commission; sell at 9.90 - 1% commission.
        expected = 1000 - 41 * 12.12 * 1.01 + 41 * 9.9 * .99
        actual = result["outputs"]["equity_curve"].equity.iloc[-1]
        if abs(actual - expected) > 1e-8:
            raise RuntimeError(f"Hand calculation failed: {actual} != {expected}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--mode", choices=("signal", "both"), default="both")
    parser.add_argument("--signal-mode", choices=("precomputed", "incremental"), default="precomputed")
    parser.add_argument("--runonce", action="store_true", help="Backtrader indicator batch mode; same event execution")
    parser.add_argument("--local-symbol", help="Optional local Yahoo OHLCV instrument, e.g. SPY; no downloads")
    parser.add_argument("--sessions", type=int, default=60)
    parser.add_argument("--reconstruct-market-availability", action="store_true")
    args = parser.parse_args()
    out = args.out or Path("data/backtests") / (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8])
    result = example_run(out, args.mode, args.signal_mode, args.runonce, args.local_symbol,
                         args.sessions, args.reconstruct_market_availability)
    print(json.dumps({"run_directory": str(out), "frozen_sha256": result["run"].sha256,
                      "net_total_return": result["performance"]["total_return"] if result["performance"] else None},
                     indent=2))


if __name__ == "__main__":
    main()
