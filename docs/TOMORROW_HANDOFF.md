# Tomorrow: current delivery and one-command run

## Latest status — supersedes the 22:23 handoff

The newer report is `research/market_regime/actual_runs/20261125T231059Z-6fbd7372/report.pdf`.
It uses convention v1.3 + M1: **35 verified measured ETFs**, with 34 eligible
for the current-regime ranking. EQQQ, SEML and EEXF remain withheld for identity
verification. SEMI has a short verified London history and insufficient current
cell evidence. Regime: Early Recession, stressed; as-of 25 November 2026
23:11:23 UTC, performance through 25 November.

**Important: `monthly_runs/latest.pdf` still points to the older 23-line run.**
Do not use that older publication to describe the expanded delivery. The current
monthly config points to the newer sealed 35-line baseline, with own-currency
cash benchmarks and the separate unranked eToro price panel.

## Tomorrow's command

From the project folder:

```bash
./monthly-report
```

Optional setup-only check: `./monthly-report --check`.
Current setup check passes. No full online expanded monthly rerun was performed
by PM during this late status check; the prior end-to-end run tested the older
23-line scope. The newer baseline records 135 acceptance tests passed in
26.42 seconds, six monthly metadata tests passed, and empirical replay checks.
PM independently verified all 423 sealed artifact hashes on the newer baseline.

The command selects the local environment, refreshes sources, calculates the
current regime and conditional performance, generates/checks/seals a new revision,
then publishes `research/market_regime/monthly_runs/latest.pdf` and `latest.json`.
Allow several minutes; wait for REPORT READY. Failure must preserve the previous
publication. No unattended schedule is installed.

## Researcher's latest progress and limitations

See `docs/DISTRIBUTION_CASH_IDENTITY_RECORD.md` (latest final record),
`ACTUAL_SOURCE_IDENTITY_REVIEW.json`, `PERFORMANCE_CIRCULARITY_RECORD.json`
and `DISTRIBUTION_VERIFICATION_V1.json`.

- Added 12 verified non-USD lines to the original 23. Uses local quote-currency
  returns and corresponding cash: USD bill, GBP SONIA and EUR EONIA/ESTR.
  This is not a uniform USD-converted investor-return comparison.
- Local cash availability follows conservative London/TARGET business-day rules;
  original ingestion clocks retained and reconstructed availability disclosed.
- Listing starts and GBp unit scaling are recorded; pre-listing source rows dropped.
- Revised direct/proxy source-family sensitivities are supporting evidence only;
  they do not filter or reorder primary M1 ranks.
- Distribution checks compare events only. IEMB has 79 amount mismatches;
  adjusted-close arithmetic and the proposed currency explanation are untested.
  Do not claim a proven direction or magnitude of return bias. No manual price fix.
- Commodity/currency eToro prices are an unranked descriptive panel; funded-index
  returns, carry/roll and investment eligibility remain unverified.
- The researcher's FINAL_REPORT_RESEARCH_REVIEW.md still reviews the older
  23-line report. A bounded research review of the expanded 35-line PDF is not
  recorded there; engineering visual/replay evidence is separate.

## Raw data policy: one exception to the earlier explanation

Yahoo, FRED and ECB use incremental date windows; the central raw store appends
new/changed observations and deduplicates identical facts. Existing history is
used locally for calculations. **The newly added eToro adapter currently requests
its latest 1,000 daily candles each run**, then appends/deduplicates centrally.
It does not yet satisfy a narrow new-dates-only request policy. Do not describe
all providers as incremental downloads. Reducing this eToro request window is a
remaining engineering task; avoid a full historical rebuild to address it.

## Seal check recovery

During PM's check the only extra file in the newer sealed archive was macOS
Finder `.DS_Store`. It was moved intact to
`tmp/archive-finder-metadata-231059.DS_Store`; no manifested research artifact or
seal was modified. All 423 hashes then verified and --check passed. Avoid opening
sealed folders in Finder. If another inventory error occurs, inspect unexpected
files; never disable validation or alter a manifest to make it pass.

Earlier validation and progress: `docs/PM_DELIVERY_PROGRESS_20261125.md`.
