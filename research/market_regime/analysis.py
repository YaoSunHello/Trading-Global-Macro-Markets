"""Pure conditional-return analysis. No ingestion, strategy optimization or label tuning."""
import hashlib

import numpy as np
import pandas as pd

from .performance_data import prepare_panel, usd_levels
from .performance_spec import PerformanceSpec
from .spec import REGIMES


def sharpe(values, annual_sessions=252):
    a = np.asarray(values, dtype=float)
    a = a[np.isfinite(a)]
    std = a.std(ddof=1) if len(a) > 1 else np.nan
    return float(a.mean() / std * np.sqrt(annual_sessions)) if std > 1e-15 else np.nan


def stationary_sharpe_interval(values, spec=PerformanceSpec(), *, key=""):
    a = np.asarray(values, dtype=float)
    a = a[np.isfinite(a)]
    if len(a) < 2 or not np.isfinite(sharpe(a, spec.annual_sessions)):
        return np.nan, np.nan
    offset = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "little")
    rng = np.random.default_rng(np.random.SeedSequence([spec.bootstrap_seed, offset]))
    indices = np.empty((spec.bootstrap_draws, len(a)), dtype=np.int32)
    indices[:, 0] = rng.integers(len(a), size=spec.bootstrap_draws)
    for column in range(1, len(a)):
        restart = rng.random(spec.bootstrap_draws) < 1 / spec.bootstrap_mean_block
        indices[:, column] = np.where(restart, rng.integers(len(a), size=spec.bootstrap_draws),
                                      (indices[:, column - 1] + 1) % len(a))
    samples = a[indices]
    std = samples.std(axis=1, ddof=1)
    estimates = np.divide(samples.mean(axis=1) * np.sqrt(spec.annual_sessions), std,
                          out=np.full(spec.bootstrap_draws, np.nan), where=std > 1e-15)
    estimates = estimates[np.isfinite(estimates)]
    if not len(estimates):
        return np.nan, np.nan
    tail = (1 - spec.confidence) / 2
    return tuple(np.quantile(estimates, [tail, 1 - tail]))


def alpha_std(excess, benchmark, annual_sessions=252):
    x, y = np.asarray(benchmark, dtype=float), np.asarray(excess, dtype=float)
    valid = np.isfinite(x) & np.isfinite(y)
    x, y = x[valid], y[valid]
    if len(y) < 3 or x.std(ddof=1) < 1e-15:
        return np.nan, np.nan, np.nan, len(y)
    alpha, beta = np.linalg.lstsq(np.column_stack([np.ones(len(x)), x]), y, rcond=None)[0]
    residual = y - alpha - beta * x
    sd = residual.std(ddof=1)
    ratio = alpha / sd * np.sqrt(annual_sessions) if sd > 1e-15 else np.nan
    return float(ratio), float(alpha), float(beta), len(y)


def episode_drawdowns(frame, episode_column, spec=PerformanceSpec()):
    """Keep initial capital in the peak and never compound across absent observations."""
    f = frame.sort_values("native_ordinal").copy()
    missing_episodes = set(f.loc[~np.isfinite(f.raw_return), episode_column])
    f = f[np.isfinite(f.raw_return)].copy()
    if f.empty:
        return pd.DataFrame(columns=["episode_id", "n_sessions", "drawdown", "coverage_complete", "qualifies"])
    split = (f[episode_column].ne(f[episode_column].shift()) |
             f.native_ordinal.diff().ne(1))
    f["_segment"] = split.cumsum()
    fragments = f.groupby(episode_column)._segment.nunique()
    rows = []
    for _, g in f.groupby("_segment", sort=False):
        r = g.raw_return.to_numpy(dtype=float)
        if not np.isfinite(r).all() or (r <= -1).any():
            raise ValueError("Drawdown needs valid raw returns, never missing/excess-return placeholders")
        wealth = np.r_[1., np.cumprod(1 + r)]
        drawdown = float(np.min(wealth / np.maximum.accumulate(wealth) - 1))
        episode = g[episode_column].iloc[0]
        complete = fragments.loc[episode] == 1 and episode not in missing_episodes
        rows.append({"episode_id": episode, "start": g.start_ts.iloc[0], "end": g.end_ts.iloc[-1],
                     "n_sessions": len(g), "drawdown": drawdown, "coverage_complete": bool(complete),
                     "qualifies": bool(complete and len(g) >= spec.drawdown_min_sessions)})
    return pd.DataFrame(rows)


def cell_metrics(frame, *, episode_column, risk_adjusted, is_benchmark, spec=PerformanceSpec(), key=""):
    raw = frame[frame.raw_return.notna() & frame.label_valid].copy()
    usable = raw[raw.excess_return.notna()] if risk_adjusted else raw
    n = len(usable)
    unique = usable.label_date.nunique()
    count_episodes = usable[episode_column].nunique()
    sufficient = unique >= spec.min_days and count_episodes >= spec.min_episodes
    excess = usable.excess_return.to_numpy(dtype=float)
    raw_values = raw.raw_return.to_numpy(dtype=float)
    mean = float(np.mean(excess)) if risk_adjusted and n else np.nan
    std = float(np.std(excess, ddof=1)) if risk_adjusted and n > 1 else np.nan
    downside = float(np.sqrt(np.mean(np.minimum(excess, 0) ** 2))) if risk_adjusted and n else np.nan
    ratio = sharpe(excess, spec.annual_sessions) if risk_adjusted else np.nan
    sortino = mean / downside * np.sqrt(spec.annual_sessions) if downside > 1e-15 else np.nan
    ci = stationary_sharpe_interval(excess, spec, key=key) if risk_adjusted else (np.nan, np.nan)
    alpha, intercept, beta, na = alpha_std(usable.excess_return, usable.benchmark_excess, spec.annual_sessions) \
        if risk_adjusted and not is_benchmark else (np.nan, np.nan, np.nan, 0)
    dd = episode_drawdowns(frame[frame.label_valid], episode_column, spec)
    qualified = dd.loc[dd.qualifies.eq(True), "drawdown"]
    reasons = []
    if unique < spec.min_days:
        reasons.append(f"fewer_than_{spec.min_days}_unique_label_sessions")
    if count_episodes < spec.min_episodes:
        reasons.append(f"fewer_than_{spec.min_episodes}_label_episodes")
    if not risk_adjusted:
        reasons.append("price_or_spot_not_funded")
    result = {
        "n_days": n, "n_native_intervals": n, "n_unique_label_sessions": unique,
        "n_episodes": count_episodes, "n_raw_days": len(raw), "duplicate_label_intervals": n - unique,
        "first_date": usable.label_date.min(), "last_date": usable.label_date.max(),
        "first_return_start": usable.start_ts.min(), "last_return_end": usable.end_ts.max(),
        "mean_excess": mean, "std_excess": std,
        "annualized_volatility": std * np.sqrt(spec.annual_sessions),
        "raw_annualized_volatility": float(np.std(raw_values, ddof=1) * np.sqrt(spec.annual_sessions))
        if len(raw) > 1 else np.nan,
        "sharpe": ratio, "sortino": sortino, "alpha_std": alpha, "alpha_daily": intercept,
        "beta": beta, "n_alpha_intervals": na,
        "alpha_status": "benchmark_self" if is_benchmark else "exact_interval" if na >= 3 else "insufficient_exact_intervals",
        "sharpe_ci_low": ci[0], "sharpe_ci_high": ci[1],
        "worst_episode_drawdown": qualified.min(), "median_episode_drawdown": qualified.median(),
        "n_drawdown_episodes": len(qualified), "sufficient": bool(sufficient),
        "n_incomplete_drawdown_episodes": dd.loc[~dd.coverage_complete.eq(True), "episode_id"].nunique(),
        "risk_adjusted_eligible": bool(risk_adjusted),
        "eligible_for_ranking": bool(sufficient and risk_adjusted and np.isfinite(ratio)),
        "insufficient_reasons": ",".join(reasons),
        "q05_raw": np.quantile(raw_values, .05) if len(raw) else np.nan,
        "q50_raw": np.quantile(raw_values, .50) if len(raw) else np.nan,
        "q95_raw": np.quantile(raw_values, .95) if len(raw) else np.nan,
        "reduced": bool(usable.get("reduced", pd.Series(False, index=usable.index)).eq(True).any()),
        "backfilled_intervals": int(raw.get("history_is_backfilled", pd.Series(False, index=raw.index)).sum()),
    }
    return result, dd


def analyze(instruments, prices, fx, labels, schedule, rf_events, age_calendar,
            benchmark, benchmark_prices, *, relabel=None, spec=PerformanceSpec()):
    if not instruments:
        raise ValueError("Empty approved universe; no fallback to historical candidates")
    if benchmark.currency != "USD":
        raise ValueError("Analytical benchmark must be USD")
    benchmark.validate()
    identities = [i.instrument_id for i in instruments]
    if len(set(identities)) != len(identities) or benchmark.instrument_id in identities:
        raise ValueError("Holding and benchmark instrument identities must be distinct")
    for instrument in instruments:
        instrument.validate()
        if instrument.instrument_id not in prices:
            raise ValueError(f"Missing approved instrument {instrument.instrument_id}; no silent removal")
    benchmark_levels = usd_levels(benchmark_prices, benchmark)
    panels = {}
    def cash(instrument):
        return rf_events.get(instrument.cash_currency, pd.DataFrame()) if isinstance(rf_events, dict) else rf_events
    for instrument in instruments:
        panels[(instrument.instrument_id, "base")] = prepare_panel(
            prices[instrument.instrument_id], instrument, labels, schedule, cash(instrument), age_calendar,
            benchmark_levels, fx=fx.get(instrument.instrument_id), spec=spec)
    starts, ends, unavailable = [], [], []
    for instrument in instruments:
        panel = panels[(instrument.instrument_id, "base")]
        usable = panel[panel.label_valid & panel.raw_return.notna()]
        if usable.empty:
            unavailable.append(instrument.instrument_id)
        else:
            starts.append(max(usable.label_date.min(), usable.start_date.min()))
            ends.append(usable.label_date.max())
    common_start = max(starts) if starts and not unavailable else pd.NaT
    common_end = min(ends) if ends and not unavailable else pd.NaT
    if pd.notna(common_start) and common_start > common_end:
        common_start = common_end = pd.NaT
    cache = {}
    for instrument in instruments:
        if instrument.circularity in {"direct", "proxy_direct"}:
            if relabel is None:
                raise ValueError("Direct circularity requires an actual exclusion/relabel callback")
            excluded = tuple(sorted(instrument.excluded_inputs))
            if excluded not in cache:
                cache[excluded] = relabel(excluded)
            alternate = cache[excluded]
            if not alternate.index.equals(labels.index):
                raise ValueError("Ex-own relabel must preserve the complete session grid")
            if "live_inputs" not in alternate:
                raise ValueError("Ex-own relabel must export input identities for exclusion checks")
            import json
            from .spec import FEATURES
            removed_sources = {s for name in excluded for s in FEATURES.get(name, (name,))}
            if "g_equity" in excluded:
                removed_sources |= set(FEATURES["g_spx"]) | set(FEATURES["g_ixic"])
            if alternate.live_inputs.map(lambda x: bool(set(json.loads(x)) & removed_sources)).any():
                raise ValueError("Circularity rerun still contains the excluded input")
            panels[(instrument.instrument_id, "ex_own")] = prepare_panel(
                prices[instrument.instrument_id], instrument, alternate, schedule, cash(instrument), age_calendar,
                benchmark_levels, fx=fx.get(instrument.instrument_id), spec=spec)
    metrics, drawdowns, exposures, coverage = [], [], [], []
    for instrument in instruments:
        for variant in ("base", "ex_own"):
            if (instrument.instrument_id, variant) not in panels:
                continue
            panel = panels[(instrument.instrument_id, variant)]
            exposures.append(panel.assign(variant=variant))
            coverage.append({
                "instrument_id": instrument.instrument_id, "variant": variant,
                "first_label_date": panel.label_date.min(), "last_label_date": panel.label_date.max(),
                "native_intervals": len(panel), "valid_raw_intervals": int(panel.raw_return.notna().sum()),
                "no_label": int(panel.label_date.isna().sum()),
                "undefined_label": int((panel.label_date.notna() & ~panel.label_valid).sum()),
                "unavailable_raw_intervals": int(panel.raw_return.isna().sum()),
                **{reason: int(panel.return_status.eq(reason).sum()) for reason in (
                    "native_close_not_final", "native_bar_missing", "fx_missing", "missing_cashflow_or_invalid_return")},
                "missing_or_stale_rf": int(panel.risk_free.isna().sum()),
                "exact_benchmark_intervals": int(panel.benchmark_return.notna().sum()),
                "unique_valid_label_sessions": panel.loc[
                    panel.label_valid & panel.raw_return.notna(), "label_date"].nunique(),
                "fx_gap_hours_min": panel.fx_gap_hours.min(),
                "fx_gap_hours_max": panel.fx_gap_hours.max(),
                "comparison_group": instrument.comparison_group,
            })
            for sample in ("own_life", "common_window"):
                window = panel if sample == "own_life" else panel[
                    panel.label_date.between(common_start, common_end)] if pd.notna(common_start) else panel.iloc[:0]
                for overlay in ("all", "stressed", "calm"):
                    subset = window if overlay == "all" else window[
                        window.stressed.eq(overlay == "stressed").fillna(False)]
                    regimes = list(REGIMES[1:]) + (["ALL_STRESSED"] if overlay == "stressed" else [])
                    for regime in regimes:
                        cell = subset if regime == "ALL_STRESSED" else subset[subset.regime.eq(regime)]
                        episode = "stress_episode" if regime == "ALL_STRESSED" else (
                            "regime_episode" if overlay == "all" else "joint_episode")
                        identity = {"instrument_id": instrument.instrument_id, "variant": variant,
                                    "sample": sample, "overlay": overlay, "regime": regime,
                                    "comparison_group": instrument.comparison_group}
                        key = "|".join(identity.values())
                        row, dd = cell_metrics(cell, episode_column=episode, risk_adjusted=instrument.risk_adjusted,
                                               is_benchmark=instrument.price_series_id == benchmark.price_series_id,
                                               spec=spec, key=key)
                        metrics.append({**identity, **row})
                        drawdowns.append(dd.assign(**identity))
    exposure = pd.concat(exposures, ignore_index=True)
    exposure["native_year"] = exposure.end_date.dt.year
    counts = exposure.groupby(["instrument_id", "variant", "native_year"]).agg(
        native_intervals=("raw_return", "count"), unique_label_sessions=("label_date", "nunique")).reset_index()
    nonempty_drawdowns = [d for d in drawdowns if not d.empty]
    return {
        "metrics": pd.DataFrame(metrics),
        "episode_drawdowns": pd.concat(nonempty_drawdowns, ignore_index=True)
        if nonempty_drawdowns else drawdowns[0],
        "intervals": exposure, "coverage": pd.DataFrame(coverage), "intervals_per_year": counts,
        "windows": pd.DataFrame([{"common_start": common_start, "common_end": common_end,
                                 "unavailable_instruments": ",".join(unavailable),
                                 "common_window_available": bool(pd.notna(common_start))}]),
    }
