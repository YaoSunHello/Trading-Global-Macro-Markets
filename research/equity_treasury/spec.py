from ..policy_cycles import spec as policy

FEATURE = {
    "signal_id": "cyclical_defensive_42_v1", "version": "1.0.0",
    "cyclical": ["XLY", "XLI", "XLB"], "defensive": ["XLP", "XLV", "XLU"],
    "within_basket_weights": "equal thirds; reset at every completed equity session close",
    "input": "Yahoo adj_close total-return proxy, including distributions and splits; ETF expenses embedded",
    "formula": "(product(1+mean(cyclical daily total returns),42) / product(1+mean(defensive daily total returns),42))-1",
    "lookback_sessions": 42, "threshold": None,
    "availability": "prior completed equity-session close; reconstructed availability at following equity-session 16:00 ET; actual ingestion timestamps retained separately",
    "missing": "require all six positive prices at all 43 expected SPY-calendar closes; no forward fill, shortened window, price-return fallback or constituent substitution",
    "book": "EPUB chapters 5 and 6, figures 5.9/6.4-6.6: Bloomberg/authors; reproducible index identifiers and constituents not specified in text/captions",
    "proxy": "US large-cap sector ETF proxy, not a reconstruction of the book's proprietary series; excludes ambiguous technology/finance/energy sectors",
}

SPEC = {
    "study": "equity relative strength and forward Treasury outcomes, not a portfolio or Fed-decision model",
    "feature": FEATURE, "start": "1994-02-01",
    "sample": "all available frozen input history from common ETF inception plus 42 complete sessions, monthly completed 10Y-CMT-calendar closes; no date/outcome selection",
    "targets": {"SYN8Y": {"maturity": 8.0, "role": "primary"},
                "SYN2Y": {"maturity": 2.0, "role": "secondary exploratory"}},
    "horizons_months": [1, 3, 6], "primary": {"target": "SYN8Y", "horizon_months": 3},
    "primary_hypothesis": "negative OLS slope: a weaker ratio predicts higher forward Treasury excess returns",
    "decision": "month-end usable 10Y-CMT session close",
    "execution_lag_sessions": 1,
    "endpoints": "entry next Treasury session close; exit next Treasury session after the corresponding completed month-end h months later",
    "returns": "existing daily par-bond wealth: duration total return minus compounded 91-day discount-bill investment-yield accrual on identical execution dates",
    "bill_missing": "reuse previous interval-start bill fixing only within five calendar days; otherwise that interval and any spanning outcome are missing",
    "costs": "gross outcome regressions, not allocation rules: no hypothetical trades or transaction-cost deduction",
    "yield_outcome": "execution-end minus execution-start target yield, in basis points; distinct from total or excess returns",
    "market_control": "target CMT yield change across 42 Treasury sessions, ending two Treasury sessions before formation; H.15 assumed next-session 16:30 ET, therefore unavailable at the next-session 16:00 close",
    "incremental": "one nested comparison, SYN8Y 3m: excess~trailing_yield_change versus excess~trailing_yield_change+equity_feature on identical rows, full and reserved samples only; report feature slope and in-sample delta R2, not OOS forecast improvement",
    "contemporaneous": "equity feature versus the observable trailing 42-session target-yield change; descriptive correlation, never called leading",
    "regression": "OLS with intercept; x in percentage points, excess return in percentage points, yield changes in basis points; report effect of 1pp weaker x",
    "dependence": {
        "method": "pairs bootstrap of entire completed policy cycles; preserve all within-cycle overlapping monthly rows; refit OLS each resample",
        "min_complete_cycles": 6, "min_observations": 36,
        "bootstrap_reps": 2000, "seed": 20261111,
        "ci": "percentile 95%; none for individual cycles or cells below the independent-cycle gate; no IID or fallback HAC intervals",
        "eligible": "for interval estimation only, complete cycles fully observed from cycle start; discard forward windows crossing the next cycle start; bootstrap estimate reported separately from full-sample estimate",
        "warning": "cycle blocks are an approximation, not proof of independence across macro regimes",
    },
    "reserved_cycle_start": policy.SPEC["reserved_cycle_start"],
    "reserved_note": policy.SPEC["reserved_note"],
    "policy": "existing source-backed state known at formation close; final hikes/yield peaks never features or sample selectors",
    "subgroups": ["all", "hiking", "hold_after_hiking", "hiking_or_hold_after_hiking",
                  "high_rising", "high_falling", "high_flat", "not_high_rising",
                  "not_high_falling", "not_high_flat", "inflation_unknown"],
    "inflation": "existing headline L1_FIXED high >=3.5%, M1_DYOY_3M rising >0.30pp/falling <-0.30pp; exact vintage-period arithmetic, 90-day staleness; ALFRED day-only vintage usable following calendar midnight ET; no estimated CPI",
    "secondary": "all yield regressions, nonprimary targets/horizons, state/inflation/per-cycle/2022 descriptions and incremental comparison are exploratory; no specification selection",
    "missing_outcomes": "no interpolation; absent execution endpoints, required yields/bill observations or incomplete follow-up give NaN; retain and count missing rows; no pretending missing returns are zero",
    "verdict": "insufficient evidence if primary independent-cycle interval unsupported; otherwise require predicted sign, interval excluding zero, cross-cycle stability and incremental support before considering useful leading information; no validation claim from in-sample fit",
    "portfolio": "no allocation changes, equity long/short, shorts, leverage or threshold search",
}


def freeze(out, hashes):
    return policy.freeze(out, hashes, spec=SPEC)


def verify(out, hashes):
    return policy.verify(out, hashes, spec=SPEC)
