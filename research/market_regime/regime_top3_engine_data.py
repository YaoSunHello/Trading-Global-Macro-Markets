"""Inputs for the quarterly regime Top-3 study run through src/signal_backtest (read-only on MacroDB and the sealed regime run).

    from research.market_regime import regime_top3_engine_data as ed ; ed.build()

Produces, for the 33 tradable ETFs with a complete bar history on the common London calendar:
  * GBP, back-adjusted OHLCV bars in the engine's MarketData format (open_ts/close_ts clocks in UTC),
  * the regime label per session (sealed run historical_labels; label of session d is stamped 13:30 UTC on d, i.e. known before the close),
  * the GBP cash accrual (SONIA, ACT/365, fixing lagged two sessions) used only for risk-free excess returns,
  * the point-in-time input versions (adj_close) the engine requires.
Cleaning rules (all disclosed in RESULTS.md): high/low widened to the open/close envelope (Yahoo LSE bars often print high < open/close);
sessions missing for any tradable ETF are removed for every ETF (calendar intersection, no interpolation); 2026-12-02 (partial session) dropped.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from macrodb import MacroDB  # noqa: E402

RUN = ROOT / "research/market_regime/actual_runs/20261125T231059Z-6fbd7372"
LAST_SESSION = pd.Timestamp("2026-12-01")
MIN_COVERAGE = 0.995          # share of common-window sessions an ETF must have to be tradable
WINDOW_START = pd.Timestamp("2016-01-04")   # coverage is judged from here (before the first possible evaluation start)
FIELDS = ("open", "high", "low", "close", "volume", "adj_close")
KNOWN_BAD_RETURNS = [("ETF03", "2014-11-03")]
REGIMES = ["GOLDILOCKS", "OVERHEATING", "STAGFLATION", "EARLY_RECESSION", "LATE_RECESSION"]


def ids_in_sealed_run():
    iv = pd.read_parquet(RUN / "intervals.parquet", columns=["instrument_id"])
    return sorted(iv.instrument_id.unique())


def build():
    ident = pd.read_csv(RUN / "identities.csv").set_index("instrument_id")
    ids = ids_in_sealed_run()
    db = MacroDB(read_only=True)
    raw, versions = {}, []
    for i in ids:
        s = i.replace("ETF", "UCITS_ETF")
        frame = {f: db.get(f"{s}.{f}", provider="yahoo", quality="usable", include_estimates=False).set_index("observation_date").value for f in FIELDS}
        raw[i] = pd.DataFrame(frame)
        v = db.get(f"{s}.adj_close", provider="yahoo", vintage="all", quality="all", include_estimates=False)
        versions.append(v)
    q = lambda sid: db.get(sid).set_index("observation_date").value  # noqa: E731
    eurusd, eurgbp, sonia = q("FX.EURUSD.ECB_REF"), q("FX.EURGBP.ECB_REF"), q("GBP.CASH.SONIA")
    db.close()
    for d in (eurusd, eurgbp, sonia):
        d.index = pd.to_datetime(d.index)
    junk_log = {}
    for i in raw:
        d = raw[i]
        d.index = pd.to_datetime(d.index)
        d = d[d.index <= LAST_SESSION]
        # Yahoo emits stale zero-volume bars with a wrong level (e.g. SWDA 2025-10-24 +34% then -24%): drop such bars entirely
        c, v = d.close.to_numpy(), d.volume.to_numpy()
        bad = np.zeros(len(d), bool)
        last = 0
        for k in range(1, len(d)):
            jump = c[k] / c[last] - 1
            if v[k] == 0 and abs(jump) > 0.08:
                ahead = c[k + 1:k + 31]
                if len(ahead) and (np.abs(ahead / c[last] - 1) < 0.5 * abs(jump)).any():   # the level reverts: a bad print, not a real move
                    bad[k] = True
                    continue
            last = k
        bad = pd.Series(bad, index=d.index)
        junk_log[i] = [str(x.date()) for x in d.index[bad]]
        d = d[~bad]
        if i == "ETF10":     # USDV changed its London quote currency (USD -> GBP) on 2011-10-20; keep only the GBP-quoted history
            d = d[d.index >= pd.Timestamp("2011-10-20")]
        raw[i] = d

    # tradable set: London lines with near-complete coverage of the union calendar since WINDOW_START
    london = [i for i in ids if ident.loc[i, "ticker"].endswith(".L")]
    union = sorted(set().union(*[set(raw[i].index[raw[i].index >= WINDOW_START]) for i in london]))
    union = pd.DatetimeIndex(union)
    tradable, dropped = [], {}
    for i in london:
        have = raw[i].index.intersection(union)
        listed_before = raw[i].index.min() <= WINDOW_START + pd.Timedelta(days=60) or raw[i].index.min() <= pd.Timestamp("2015-12-31")
        if len(have) / len(union) >= MIN_COVERAGE and listed_before:
            tradable.append(i)
        else:
            dropped[i] = f"coverage {len(have)/len(union):.3f}, first bar {raw[i].index.min().date()}"
    for i in ids:
        if i not in london:
            dropped[i] = "not on the London calendar"
    calendar = union
    for i in tradable:
        calendar = calendar.intersection(raw[i].index)
    # bars from the first session on, GBP
    gbpusd = (eurusd / eurgbp).dropna()
    fx_gbp_per_usd = (1 / gbpusd).reindex(gbpusd.index.union(calendar)).ffill().reindex(calendar)
    fx_gbp_per_eur = eurgbp.reindex(eurgbp.index.union(calendar)).ffill().reindex(calendar)
    london_tz = "Europe/London"
    close_ts = (calendar.tz_localize(london_tz) + pd.Timedelta(hours=16, minutes=30)).tz_convert("UTC")
    open_ts = (calendar.tz_localize(london_tz) + pd.Timedelta(hours=8)).tz_convert("UTC")
    bars, adj_gbp = {}, {}
    for i in tradable:
        d = raw[i].reindex(calendar)
        factor = d.adj_close / d.close
        cur = ident.loc[i, "currency"]
        fx = fx_gbp_per_usd if cur == "USD" else fx_gbp_per_eur if cur == "EUR" else 0.01 if i in ("ETF03", "ETF06", "ETF24", "ETF08") else 1.0
        o, h, l, c = (d[f] * factor * fx for f in ("open", "high", "low", "close"))
        # Yahoo gives some days with zero/negative open; treat as invalid (calendar is not changed, so stop rather than invent)
        hi = pd.concat([o, h, l, c], axis=1).max(axis=1)
        lo = pd.concat([o, h, l, c], axis=1).min(axis=1)
        b = pd.DataFrame({"open_ts": open_ts, "open": o.to_numpy(), "high": hi.to_numpy(), "low": lo.to_numpy(), "close": c.to_numpy(),
                          "volume": (d.volume / factor).to_numpy()}, index=close_ts)
        if not np.isfinite(b[["open", "high", "low", "close", "volume"]].to_numpy()).all() or (b[["open", "close"]] <= 0).any().any():
            dropped[i] = "invalid prices on the common calendar"
            continue
        bars[i] = b
        adj_gbp[i] = pd.Series((d.adj_close * fx).to_numpy(), index=calendar)
    prices = pd.DataFrame(adj_gbp)
    ret = prices.pct_change(fill_method=None)
    rate = sonia.reindex(sonia.index.union(calendar)).ffill().reindex(calendar).shift(2) / 100
    gap = pd.Series(calendar, index=calendar).diff().dt.days
    cash = (rate * gap / 365).fillna(0.0)
    # regime label per session (label known at 13:30 UTC on its own date, before the close)
    lab = pd.read_parquet(RUN / "inputs/historical_labels.parquet", columns=["regime", "valid", "decision_ts"])
    lab.index = pd.to_datetime(lab.index)
    reg = lab.regime.where(lab.regime.isin(REGIMES)).reindex(calendar)
    reg_known = reg.copy()
    # PIT versions for the engine (same reconstruction convention as signal_backtest.example.local_fixture)
    ver = pd.concat(versions, ignore_index=True)
    od = pd.to_datetime(ver.observation_date)
    ver = ver[(od >= calendar[0]) & (od <= LAST_SESSION)]
    keep = {i.replace("ETF", "UCITS_ETF") + ".adj_close" for i in bars}
    ver = ver[ver.series_id.isin(keep)].copy()
    ver["original_available_at"] = ver.availability_ts
    obs = pd.to_datetime(ver.observation_date).dt.tz_localize(london_tz) + pd.Timedelta(hours=16, minutes=30)
    ver["observation_date"] = obs.dt.tz_convert("UTC")
    ver["availability_ts"] = ver.observation_date
    ver["availability_basis"] = "reconstructed_market_close"
    ver["assumption"] = "Restated Yahoo adjusted prices assumed known at their original session closes"
    ver["pit_reliable"] = False
    # longer history for walk-forward ranking only (not for execution): all tradable ETFs, own sessions, from the first label
    hcal = pd.DatetimeIndex(sorted(set().union(*[set(raw[i].index[raw[i].index >= pd.Timestamp("2011-04-01")]) for i in bars])))
    fx_u = (1 / gbpusd).reindex(gbpusd.index.union(hcal)).ffill().reindex(hcal)
    fx_e = eurgbp.reindex(eurgbp.index.union(hcal)).ffill().reindex(hcal)
    hp = {}
    for i in bars:
        cur = ident.loc[i, "currency"]
        fx = fx_u if cur == "USD" else fx_e if cur == "EUR" else 1.0
        hp[i] = (raw[i].adj_close.reindex(hcal) * fx)
    hist_prices = pd.DataFrame(hp)
    hist_prices = hist_prices.where(hist_prices.index >= hist_prices.apply(lambda s: s.first_valid_index()), axis=1) if False else hist_prices
    hist_ret = hist_prices.pct_change(fill_method=None)       # NaN where an ETF has no bar that day or the day before
    for asset, day in KNOWN_BAD_RETURNS:                     # one unreverted bad print left after the junk-bar rule (before 2016)
        hist_ret.loc[pd.Timestamp(day), asset] = np.nan
    hrate = sonia.reindex(sonia.index.union(hcal)).ffill().reindex(hcal).shift(2) / 100
    hgap = pd.Series(hcal, index=hcal).diff().dt.days
    hist_cash = (hrate * hgap / 365).fillna(0.0)
    hist_reg = lab.regime.where(lab.regime.isin(REGIMES)).reindex(hcal)
    return {"hist_returns": hist_ret, "hist_cash": hist_cash, "hist_regime": hist_reg, "bars": bars, "prices_gbp": prices, "returns": ret, "cash": cash, "regime": reg_known, "versions": ver, "calendar": calendar,
            "tradable": list(bars), "dropped": dropped, "junk_bars": junk_log, "ident": ident, "close_ts": close_ts, "gbpusd": gbpusd}


if __name__ == "__main__":
    out = build()
    print(len(out["tradable"]), "tradable;", len(out["calendar"]), "sessions;", out["calendar"][0].date(), out["calendar"][-1].date())
    print("dropped:", out["dropped"])
    print(out["regime"].value_counts(dropna=False))
