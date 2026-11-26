"""Observed instrument bars used only by execution and the separate outcome-label stage."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .provenance import frame_hash, utc


@dataclass(frozen=True)
class PriceConvention:
    basis: str = "raw_ohlc"
    corporate_actions: str = "none_in_sample"
    dividends: str = "excluded_price_returns"
    availability_note: str = "Fixture bars published at their session close"
    reconstructed: bool = False
    instrument_kind: str = "observed_tradable"

    def __post_init__(self):
        if self.basis not in ("raw_ohlc", "uniformly_adjusted_ohlc"):
            raise ValueError("Do not mix raw OHLC and adjusted closes")
        if self.instrument_kind != "observed_tradable":
            raise ValueError("Synthetic Treasury models are not portfolio execution instruments")
        if self.basis == "raw_ohlc" and (self.corporate_actions != "none_in_sample" or
                                       self.dividends != "excluded_price_returns"):
            raise ValueError("Raw execution currently requires no splits and excludes dividend cash flows")
        if self.basis == "uniformly_adjusted_ohlc" and (
                self.corporate_actions != "uniform_back_adjustment" or
                self.dividends != "embedded_in_all_adjusted_prices"):
            raise ValueError("Adjusted OHLC requires one consistent corporate-action/dividend basis")


class MarketData:
    def __init__(self, bars: dict[str, pd.DataFrame], convention=PriceConvention(), source_hashes=None):
        if not bars:
            raise ValueError("At least one observed instrument is required")
        self.convention = convention
        self._source_hashes = dict(source_hashes or {})
        self._bars = {}
        for asset, frame in sorted(bars.items()):
            d = frame.copy(deep=True)
            if not {"open_ts", "open", "high", "low", "close", "volume"} <= set(d):
                raise ValueError(f"Incomplete OHLCV/session clocks: {asset}")
            d.index = pd.DatetimeIndex([utc(t) for t in d.index], name="close_ts")
            d["open_ts"] = d.open_ts.map(utc)
            if d.empty or not d.index.is_monotonic_increasing or not d.index.is_unique:
                raise ValueError("Bars must be nonempty, unique and sorted")
            numeric = d[["open", "high", "low", "close", "volume"]]
            if not np.isfinite(numeric.to_numpy()).all() or (numeric.volume < 0).any():
                raise ValueError("Missing/invalid prices or volume; no automatic filling")
            if (numeric[["open", "high", "low", "close"]] <= 0).any().any():
                raise ValueError("Execution prices must be positive")
            if (d.high < d[["open", "close", "low"]].max(axis=1)).any() or (
                    d.low > d[["open", "close", "high"]].min(axis=1)).any():
                raise ValueError("Inconsistent OHLC")
            if (d.open_ts >= d.index).any() or (d.open_ts.iloc[1:].to_numpy() <= d.index[:-1].to_numpy()).any():
                raise ValueError("Session opens must follow the preceding close and precede their own close")
            self._bars[asset] = d

    @property
    def assets(self):
        return tuple(self._bars)

    def bars(self, asset):
        return self._bars[asset].copy(deep=True)

    def identities(self):
        return {**{f"market:{asset}": frame_hash(frame) for asset, frame in self._bars.items()},
                **{f"market_source:{name}": sha for name, sha in self._source_hashes.items()}}

    def synchronized_calendar(self):
        first = self._bars[self.assets[0]]
        for asset in self.assets[1:]:
            other = self._bars[asset]
            if not first.index.equals(other.index) or not first.open_ts.equals(other.open_ts):
                raise ValueError("Portfolio mode requires synchronized sessions; no calendar interpolation")
        return first.index
