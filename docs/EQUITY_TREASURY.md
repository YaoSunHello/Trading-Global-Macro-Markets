# Cyclical/defensive equity relative strength and Treasury outcomes

## Book observations, not rules

Chapters 5/6 (figures 5.9 and 6.4-6.6) describe weakening cyclical/defensive equities around
yield peaks, false signals, variable/coincident timing across broader sell-offs, and the 2022
inflation-led failure. Text/captions attribute Bloomberg and authors' calculations but do not
give reproducible index identifiers/sector weights. We do not claim to replicate those indexes.
The approximately -5% observation is not a threshold. We do not implement the book's separate
moving-average trading example, forecast policy decisions, identify peak dates for signals or trade equities.

## One declared research extension

Candidate `cyclical_defensive_42_v1`, definition 1.0.0:

| Basket | Sector fund constituents | Weights |
|---|---|---|
| Cyclical | XLY discretionary, XLI industrials, XLB materials | 1/3 each |
| Defensive | XLP staples, XLV health care, XLU utilities | 1/3 each |

Discretionary demand, investment and materials are growth-sensitive; necessary consumption,
health care and regulated utilities are relatively defensive. Ambiguous technology, finance,
energy, communications and real estate are not included. No alternatives were tested.
Each is an actual historical US large-cap sector ETF, internally capitalization-weighted under
its issuer's methodology. The *between-sector* basket resets to equal thirds at every completed
close. This is a theoretical feature index, not an equity long/short portfolio; no equity trading
costs are modeled. Fund fees are embedded; sector classification/holdings changes remain in the data.

Use Yahoo dividend/split-adjusted close as a distribution-reinvestment total-return proxy.
Daily basket return is the arithmetic mean of the three constituent daily adjusted returns.
Feature = product(1 + cyclical daily return, 42 sessions) /
product(1 + defensive daily return, 42 sessions) - 1.
This is not mean(42-day constituent returns) and not a price-only ratio.
Require all six positive prices at all 43 expected SPY-calendar closes. No fill, shortened
lookback, basket substitution or normalization fitted on future data. The continuous feature
enters regression in percentage points; no entry threshold or parameter search.

## Database and timing

Catalog mappings are ingested into ordinary macrodb raw/Bronze/Silver **before** research.
Research has no downloading or shadow input source. Frozen hashes cover the full loaded versions,
Treasury markets, SPY session calendar, CPI vintages, policy events, source manifest and signal-pool entry.
Market inputs stay in the local database/archive (Yahoo personal-use terms); reports export derived
features, Bronze IDs and provenance, not a redistributable raw equity-price dataset.

Yahoo's daily timestamp denotes bar start, not publication time. A bar fetched before its assumed
16:00 ET close is incomplete and excluded. For historical reconstruction the feature ends at the
equity session *before* formation and is assumed known at the following equity-session 16:00 close.
The actual source/ingestion availability timestamp remains separate; `strict_pit_available`
requires it to precede formation. Backfilled history is never labeled verified historical PIT.
Later split/dividend rescaling generally cancels within one ETF's return ratio, but corrections,
corporate-action processing and survivorship/sector-methodology effects remain limitations.
Strict historical vintage verification is unavailable, including for daily current-only CMT data.

Form at completed month-end 10Y-CMT-calendar closes. Reuse source-backed policy states known at
that close, including intermeeting changes; no retrospectively selected final hikes/yield peaks.
Headline inflation uses declared L1_FIXED high >=3.5% and M1_DYOY_3M rising >0.30pp,
falling <-0.30pp, otherwise flat. Report high/not-high crossed with rising/falling/flat and unknown.
ALFRED day-only vintages become usable next calendar midnight ET. Exact observation months are
required, stale CPI (>90 days after period end) is unknown, and user-approved CPI estimates are
excluded. This reuses the declared economic labels with conservative availability.

## Treasury outcomes and one incremental comparison

Primary SYN8Y (existing 5Y/10Y CMT interpolated 8Y daily par-bond model), three months.
Secondary SYN2Y and one/six months are exploratory. Execute at the next Treasury-session close;
exit at the next session after the corresponding month-end h months later. No return at the
formation close is tradable. Use existing synthetic daily par-bond wealth and compounded bill
financing. Excess = Treasury total return minus bills return on identical endpoints.
The existing interval-start bill fixing can carry at most five calendar days; a stale/missing
rate invalidates the interval and every outcome spanning it, rather than earning zero cash.
These are gross outcome regressions, **not** strategies; no hypothetical trading costs/allocations.

Yield change = execution-end minus execution-start target yield, in basis points.
A yield change is **not** total return: carry, compounding and bill financing matter.
Missing execution dates, endpoints, intervening target observations or required bill rates leave
outcomes missing. Incomplete follow-up stays missing and is counted, never filled with zero.

Primary OLS: forward excess return (pp) = intercept + beta * feature (pp).
Hypothesis beta <0; report -beta as effect of a 1pp weaker ratio. Yield regressions are secondary.
Predeclared incremental comparison only: SYN8Y/3m excess~trailing_yield_change versus
excess~trailing_yield_change+feature, on identical full/reserved rows. Trailing yield change
uses 42 Treasury sessions, ending *two sessions before formation*: H.15 yields are assumed
available next-session 16:30 ET, later than next-session 16:00 formation. Report feature slope
and in-sample delta R-squared, **not** a live forecast gain or independent validation.
Feature/trailing-yield correlation is separately contemporaneous description, not leading evidence.

## Dependence, samples and verdict

Full eligible observations determine descriptive OLS slopes. Individual-cycle and calendar-2022
results are exploratory descriptions without within-cycle IID confidence intervals.
For uncertainty, use existing independent-cycle discipline: at least six completed policy cycles
fully observed from their starts and at least 36 monthly rows in the cell; remove windows crossing
the next cycle start. Bootstrap entire cycles (2,000 pairs draws, seed 20261111), preserving all
within-cycle overlap; refit OLS. Report this supported-subset estimate separately from the full
estimate. No fall-back IID/monthly-bootstrap/HAC interval when the cycle gate fails. Macrocycles
need not be genuinely independent; intervals, when supported, are approximate.

Reserved cycles start in 2015+, unchanged from existing studies. "Reserved" acknowledges prior
exposure, not blind out-of-sample. Explicitly report design/reserved sample counts, observed and
fully covered complete cycles, missing outcomes and purged crossing windows. Do not count
overlapping months or adjacent state spells as independent policy episodes.

All nonprimary analyses are exploratory. Unsupported primary cycle uncertainty implies
**insufficient evidence**, even if a descriptive slope has the expected sign. A leading-indicator
claim would additionally need stability across cycles/inflation and incremental support, not
just contemporaneous correlation or an in-sample R-squared improvement.
The signal pool registers a candidate only; portfolio allocation rules are unchanged.

```bash
PYTHONPATH=src python3 -m macrodb.cli ingest --provider yahoo --include-disabled --series XLY.adj_close XLI.adj_close XLB.adj_close XLP.adj_close XLV.adj_close XLU.adj_close
PYTHONPATH=src python3 -m macrodb.cli build-silver
PYTHONPATH=src:. python3 -m research.equity_treasury.run --freeze-only
PYTHONPATH=src:. python3 -m research.equity_treasury
python3 -m pytest -q tests/test_equity_treasury.py
```

Default output: `results/equity_treasury/`. A changed configuration/input hash is rejected;
new data requires an explicitly new `--out` directory, not overwriting a frozen study.
