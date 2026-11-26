# Final delivery brief — owner clarification, 25 November 2026

**Monthly requirement:** the same report must be reproducible each month under
unchanged approved rules. Runner and exporter contract: [MONTHLY_REPORTING.md](MONTHLY_REPORTING.md).
Engineer must connect live-snapshot and one-page outputs to
`research.market_regime.monthly`, not leave the final deliverable as a one-off.

This is the controlling presentation/product brief. It replaces synthetic
demonstrations as the intended deliverable. It does not approve individual
candidate instruments or alter detector v1.2 / semantics 1.2-S1.

## Owner objective

One readable page answering:
1. What is the current market regime, from explicit rules and information
   genuinely available at the stated report time?
2. How have actual ETFs/indices performed under each regime?
3. Which five eligible assets rank highest and lowest for the current regime,
   to inform allocation preference or avoidance?

The historical calculations must be thorough; the reader-facing report must be
simple. Keep complete metrics, identities, methodology and audit evidence in
supporting files, not additional pages of the primary report.

## Page layout

- Header: report date/time and timezone, current persisted regime, stress flag,
  state start date, data freshness; three short growth/inflation/stress rule
  explanations with observed scores and thresholds. No invented confidence %.
- Narrow timeline: actual dates on the x-axis with annual ticks; five regime
  rows and coloured contiguous segments; undefined gaps; separate stress strip.
- Main comparison: actual selected exposures by five regime columns, grouped
  by asset class. Short display names; Sharpe colour and volatility bubble area
  for comparable funded returns, counts/eligibility in supporting data. Separate
  index definitions; spot-only series must not receive funded-return Sharpe ranks.
- Decision panel: Top 5 / Bottom 5 under the current regime. Exposure name,
  ticker in small type, conditional Sharpe and a concise evidence qualification.
  Interpret as favour/avoid or underweight candidates, not automatic short trades.
- Footer: actual sample, minimum-cell rule, historical reconstructed-data caveat,
  and 2008 qualitative-only note; supporting-data location.

Deliver a rendered, legible one-page PDF, with a rendered HTML companion if
useful. Choose a landscape page size that keeps the full universe readable;
do not force dozens of rows into microscopic A4 text. Verify at normal viewing
size and state the page size. Reduce decorative text before dropping exposures.

## Current-regime requirement — work still needed

The historical sealed run is not proof of a current point-in-time signal.
Its last stored label is dated 24 November 2026 and explicitly not PIT-reliable.
Do not relabel it as today's live assessment.

Add a separately saved as-of evaluation using the same rule/state semantics.
Refresh required central inputs, use only final observations actually available
before the stated decision time, preserve first-seen/release/ingestion clocks,
apply conservative source lags, and enforce missing/stale/minimum-live rules.
Revisions first learned after the as-of cutoff must not enter the snapshot.
Initialize and continue persistence states from a documented prior-state/input
history; label any reconstructed pre-monitoring state initialization explicitly.
Future live snapshots must be append-only and reproducible from saved inputs.
If no fresh eligible label can be computed, say unavailable or show the last
valid regime with its date and stale status. Do not silently call it current.
The live snapshot may use recently available data with differing observation
dates; report input freshness rather than promising all observations are today.

## Ranking recommendation — pre-results default, separate from detector

Retain approved own-life primary performance and common-window sensitivity.
Rank eligible funded ETF/total-return rows by conditional Sharpe in the current
persisted regime, using data available by the report cutoff and the established
one-session timing. Show common-window rank stability and unequal histories in
supporting evidence. Freeze the deterministic tie-break before viewing results.

Show the current stress flag and stress-matched sensitivity, but do not quietly
replace the primary regime ranking with a thinner stress-only cell. Apply the
250-unique-label-session and three-episode rules per instrument/cell. Exclude
missing, insufficient and incompatible-return rows; if fewer than ten eligible
assets exist, show fewer and explain. Top and bottom lists must not overlap.
Commodity ER and spot FX can have separately labelled analysis, not a pooled
funded-asset ranking. Do not fill missing ranks with simulated data or proxies.

Historical conditional ranks support an allocation shortlist, not validated
future optimal allocations. No position weights or short-sale instructions are
implied. A tested allocation strategy would require separate out-of-sample,
turnover/cost and portfolio-risk work; do not claim that has been completed.

## Responsibilities and readiness

- Researcher: final concise exposure names; reconcile method drafts; specify
  ranking eligibility/tie-break/evidence and interpretation; verify identities
  and index sources; review the empirical one-pager and current-data explanation.
- Engineer: as-of snapshot path, actual data pipeline and ranking implementation,
  native-clock/FX correctness, regime timeline and legible rendered one-page PDF.
- PM: check the finished report against all three questions, source freshness,
  absence of synthetic results and separation of current versus historical claims.

Reusable: accepted historical regime rules/labels, conditional-performance
pipeline and tests. Not yet delivered: verified live as-of regime snapshot,
approved/ingested actual performance universe, empirical comparison and rankings,
and the requested final one-page report. Current development is a foundation,
not completion of this clarified product objective.
