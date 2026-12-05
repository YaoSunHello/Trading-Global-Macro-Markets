"""Owner-approved v1.2 and research consultation S1; never fitted to ETF returns."""
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class InputSpec:
    series_id: str
    provider: str
    rule: str
    max_stale: int = 5
    calendars: tuple[str, ...] = ("US_BANK",)
    role: str = "context"


INPUTS = (
    InputSpec("SPX.close", "yahoo", "yahoo_midnight", role="detector"),
    InputSpec("IXIC.close", "yahoo", "yahoo_midnight", role="detector"),
    InputSpec("XLY.close", "yahoo", "yahoo_midnight", role="detector"),
    InputSpec("XLP.close", "yahoo", "yahoo_midnight", role="detector"),
    InputSpec("HG.close", "yahoo", "yahoo_midnight", role="detector"),
    InputSpec("GC.close", "yahoo", "yahoo_midnight", role="detector"),
    InputSpec("VIX.close", "yahoo", "yahoo_midnight", role="detector"),
    InputSpec("US.TREASURY.CMT.10Y", "fred", "fred_next_session_18", role="detector"),
    InputSpec("US.BREAKEVEN.5Y", "fred", "fred_next_session_18", role="detector"),
    InputSpec("US.CREDIT.BAA10Y.SPREAD", "fred", "fred_next_session_18", role="detector"),
    InputSpec("OIL.BRENT.SPOT", "fred", "brent_seven_days", 12, ("US_BANK", "UK_BANK"), "detector"),
    InputSpec("US.TREASURY.CMT.2Y", "fred", "fred_next_session_18"),
    InputSpec("US.TBILL.3M.DISCOUNT", "fred", "fred_next_session_18"),
    InputSpec("US.BREAKEVEN.10Y", "fred", "fred_next_session_18"),
    InputSpec("US.BREAKEVEN.5Y5Y_FWD", "fred", "fred_next_session_18"),
    InputSpec("US.TIPS.REAL.CMT.5Y", "fred", "fred_next_session_18"),
    InputSpec("US.TIPS.REAL.CMT.10Y", "fred", "fred_next_session_18"),
    InputSpec("US.FED_FUNDS.TARGET.SINGLE", "fred", "fred_next_session_18"),
    InputSpec("US.FED_FUNDS.TARGET.UPPER", "fred", "fred_next_session_18"),
    InputSpec("DXY.close", "yahoo", "yahoo_midnight"),
    InputSpec("USD.BROAD.INDEX", "fred", "fred_next_session_18"),
    InputSpec("US.CREDIT.HY.OAS", "fred", "fred_next_session_18"),
    InputSpec("US.FINANCIAL_CONDITIONS.NFCI", "fred", "vintage_only", 12),
    InputSpec("US.CPI.ALL_ITEMS.SA", "fred", "vintage_only", 75),
    InputSpec("US.CPI.CORE.SA", "fred", "vintage_only", 75),
    InputSpec("VIX3M.close", "yahoo", "yahoo_midnight"),
)

REGIMES = ("UNDEFINED", "GOLDILOCKS", "OVERHEATING", "STAGFLATION",
           "EARLY_RECESSION", "LATE_RECESSION")
FEATURES = {
    "g_spx": ("SPX.close",),
    "g_ixic": ("IXIC.close",),
    "g_cycdef": ("XLY.close", "XLP.close"),
    "g_cugold": ("HG.close", "GC.close"),
    "i_breakeven": ("US.BREAKEVEN.5Y",),
    "i_oil": ("OIL.BRENT.SPOT",),
    "s_vix": ("VIX.close",),
    "s_rates": ("US.TREASURY.CMT.10Y",),
    "s_oil": ("OIL.BRENT.SPOT",),
    "s_credit": ("US.CREDIT.BAA10Y.SPREAD",),
}


@dataclass(frozen=True)
class DetectorSpec:
    version: str = "1.2"
    semantics: str = "1.2-S1"
    long_window: int = 200
    ratio_window: int = 55
    z_min: int = 504
    z_window: int = 1260
    stress_window: int = 252
    vol_window: int = 21
    growth_mean_window: int = 63
    dead_band: float = .25
    clip: float = 4.
    std_floor: float = 1e-12
    growth_min: int = 2
    inflation_min: int = 2
    stress_min: int = 3
    dwell: int = 5
    stress_threshold: float = 2.
    stress_off: int = 5
    inputs: tuple[InputSpec, ...] = INPUTS

    def configuration(self):
        return {
            **asdict(self), "regimes": REGIMES, "features": FEATURES,
            "price_field": "close", "std_ddof": 1,
            "availability": "PIT=max(original,rule); ingestion_only=approved rule, reconstructed, PIT=false",
            "vintage_date": "next ET midnight after realtime_start; real published_at never moved earlier",
            "windows": "valid original observations; ratios on intersecting dates; no carried observations",
            "G63": "new contributor identity tuple, including membership changes; equal scores not deduplicated",
            "staleness": "XNYS index minus left-search of usable_ts ET date; stale iff age>limit",
            "missing": "source-calendar nulls are nonpublication; other explicit nulls invalidate; no resurrection",
            "fed_hiking": "as-of SINGLE through 2008-12-15 then UPPER; change over 63 XNYS sessions>=0.25pp",
            "reset": "axis, regime persistence and stress reset after any UNDEFINED; retain G history",
            "outliers": "never filter Silver OUTLIER; clip axis z only; max stress unclipped",
            "feature_formulas": {
                "g_spx": "z(log(SPX/MA200))", "g_ixic": "z(log(IXIC/MA200))",
                "g_cycdef": "z(log((XLY/XLP)/MA55))",
                "g_cugold": "z(log((HG/GC)/MA55))",
                "i_breakeven": "z(BE5-MA200(BE5))",
                "i_oil": "z(log(Brent/MA200))",
                "s_vix": "z252(VIX level)",
                "s_rates": "z252(std21(diff(10Y yield in bp)))",
                "s_oil": "z252(std21(diff(log(Brent))))",
                "s_credit": "z252(BAA10Y level)",
            },
            "vintage_initialization": "A released backfilled curve initializes native rolling features immediately; emit nothing before the genuine release. Later revisions recompute current features, never past emitted labels.",
            "estimated_inputs": "Exclude all stored estimates, even after creation, in this diagnostic",
            "USD_selection_rule": "Prefer DXY.close iff live fetch, positivity, no XNYS gaps beyond source holidays, and finality pass; otherwise USD.BROAD.INDEX. Correlation is informational, never a gate.",
            "recession_mean": "requires full G63 history for weak/low split",
            "return_pairing": "L(t) uses before-open data; paired only with close(t)->close(t+1)",
            "sample_end": "last completed session with all three axis minima; retain undefined rows in exports",
            "limitations": "reconstructed market history; Yahoo close remains split-restated; no performance",
        }
