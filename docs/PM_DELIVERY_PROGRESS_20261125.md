# Delivery-focused PM check — 25 November 2026

## Late-session update — newer 35-line delivery

Supersedes the older 23-line operational checkpoint below. Researcher's final
cash/identity record now supports 35 verified measured ETFs (34 current-regime
ranking eligible), using own-currency cash under v1.3 + M1. EQQQ/SEML/EEXF
withheld; distribution event discrepancies remain disclosed, not price-corrected.
New sealed delivery: `actual_runs/20261125T231059Z-6fbd7372/report.pdf`, as-of
23:11:23 UTC. Recorded engineering tests: 135 acceptance + six monthly metadata;
PM verified all 423 artifact hashes. --check passes after quarantining an
unmanifested Finder .DS_Store, without changing any research artifact or seal.

Config now targets the new baseline; latest.pdf remains the OLD monthly report.
Expanded online monthly run and expanded researcher final-PDF review are not
claimed verified by this PM check. Newly added eToro adapter fetches latest
1,000 candles rather than a narrow incremental window, although central storage
is deduplicated/append-only. This is a remaining gap against owner's raw-data
request. Full current instructions and limitations: `TOMORROW_HANDOFF.md`.


## Monthly integration — current working state

Latest engineer delivery is now sealed: actual run
`20261125T213359Z-93fc198f`, one-page actual 23/38-line report, researcher
`FINAL_REPORT_RESEARCH_REVIEW.md` accepted with limitations. Previous pending
visual/seal statements below are historical checkpoints.

New operational command: `./monthly-report`. Config now selects the actual
research backend and binds the reviewed scope/identity/measurement/ranking
records; it no longer waits on empty investment-approval command hooks.
Project-local environment is ready. Read-only setup check passes.

**Completed and verified:** real online monthly run
`20261125T221644Z-d886daf4` refreshed **51/51 tasks with zero errors**,
created a current snapshot at **2026-11-25 22:18:40 UTC**, extended history
through **25 November**, and published `monthly_runs/latest.pdf`.
Current rules-based result: **Early Recession, stressed**.

Final combined regression scope: **121 tests passed in 26.39 seconds**
(the redundant scratch receipt was removed during the 2026-11-27 cleanup;
this result is retained here). Exact-output feature caching was checked
against the original detector across exclusions; frozen detector files remain
unchanged. Actual concurrent invocation was rejected before a second writer.
The initial slower trial was deliberately interrupted without publication;
the subsequent full run completed successfully. Failed-refresh preservation
of the previous report is covered by the monthly integration test.

Archive manifest/seal and all artifact hashes were independently verified;
latest PDF matches the archive byte for byte. PDF has one page and its rendered
preview was inspected. Independent receipt:
`research/market_regime/monthly_runs/verification-20261125.json`.
Coverage remains **23 of 38 actual fund lines**; 15 FX-pending lines and
unavailable index slots remain explicit. No synthetic completion is claimed.
No unattended schedule is activated; monthly operation is the manual command.

Tomorrow's self-contained instructions: `docs/TOMORROW_HANDOFF.md`.

## Follow-up check after researcher empirical review

New researcher deliverable: `ACTUAL_REPORT_REVIEW_20261125.md`, verdict
**Accepted as partial, conditional on disclosure/layout fixes**. It reproduces
ranks, current scores and timeline, but requires prominent partial coverage,
uncertainty/intervals, less prescriptive ranking headings, stress sensitivity,
consistent circularity classification and bond-distribution verification.

New engineer replay: `actual_runs/20261125T213359Z-93fc198f/`, with a one-page
PDF, rendered visual crops and byte-identical base metrics verified for both
execution lags. Saved acceptance output reports **107 tests passed** (not
independently rerun by PM during this follow-up). Coverage remains 23/38 and
11 unavailable index slots. No actual run manifest/SEALED.json was found.
Current page source still uses favour/avoid headings, so the researcher's
requested wording changes have not yet been implemented at this checkpoint.
Monthly config remains unchanged with four unset integration fields.

Critical path remains applying the bounded reviewer fixes, checking distribution
data, freezing/publishing the partial actual report, then connecting monthly
execution. Do not report the conditional research review as final acceptance.

## Verified new progress

- Researcher finalised short exposure names and the supporting identity table;
  supplied a measurement/ranking record, machine-readable ranking rules,
  identity review for 23 USD trading lines and source-family circularity record.
- Engineer added actual acquisition, live snapshot, ranking, actual-run and
  one-page export modules. Actual run `20261125T212119Z-2e07b38f` contains a
  real-data `report.pdf`, metrics and five top/five bottom candidate tables.
- That run measures 23 USD-quoted fund lines of 38. Thirteen GBP and two EUR
  lines remain unavailable for USD comparison; all 11 index slots are listed
  unavailable. It is partial actual-data delivery, not a synthetic demonstration.
- The saved as-of assessment is timestamped 25 Nov 2026 21:21:19 UTC, early
  recession/stressed, explicitly not a before-open trading signal and initialized
  from reconstructed history. This PM progress check is not fresh live validation.
- Rendered the draft PDF and confirmed it is one page. Layout defects remain:
  crowded exposure/ticker labels and overlap near the lower recommendation block.
- The run has `pending_visual_review.json`, no manifest and no seal. Current
  actual-run, live-snapshot, ranking, analysis and page-rendering code have changed
  since its snapshot. Do not label this PDF final or reproducible under current
  code until a reconciled run is completed and sealed.
- Monthly `--check` still fails: universe/approval paths and snapshot/report
  command arrays are unset. PDF validation dependency is now available.
- Top-level project status still says empirical analysis has not started;
  it is stale relative to the actual artifacts.

## What is holding delivery up

The delay is now integration/closure and incomplete source coverage, not absence
of engineering output. New code exists but the delivered run is neither visually
accepted nor sealed. Monthly orchestration has not been connected to the newer
research-only actual reporting path. Old investment/universe gating and newer
research measurement records must be reconciled without inventing approvals or
blocking routine unchanged-methodology monthly operation.

Researcher has substantially advanced definitions and USD-line identity checks,
but has not delivered final empirical-report review or verified the remaining
15 converted lines/11 index data routes. New source/circularity clarifications
must be reflected consistently in the final run and code.

## Immediate critical path

1. Researcher and engineer freeze one measurement/source/circularity record and
   one code version for the first actual delivery. No new metrics or synthetic
   iterations. Distinguish the research universe from investment eligibility.
2. Fix the one-page typography and recommendation overlap. Regenerate once from
   the frozen inputs, run the relevant checks, and obtain researcher review of
   actual metrics, ranks and the as-of disclosure. Seal and publish the report.
   A partial 23-line release must be labelled partial, never claim full coverage.
3. In parallel, researcher/engineer resolve remaining currency lines: verified
   USD quotes under the same fund identity where available, otherwise one
   agreed, disclosed USD conversion convention. Do not splice histories or ask
   the owner to decide every routine technical detail. Keep unavailable index
   routes explicit instead of holding the entire ETF delivery hostage.
4. Wire the tested actual snapshot/report into `monthly.py` with a consistent
   research-authorization contract. Prove one complete run, duplicate-month
   revision and failure preserving last good output. Then activate scheduling.
5. Update `MARKET_REGIME.md` with actual artifact paths and readiness. Do not
   leave completion to be inferred from source modification times.
