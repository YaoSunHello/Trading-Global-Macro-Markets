# Researcher and engineer prompts — 25 November 2026

**Superseding completion note (25 November, late session):** monthly integration
is complete and verified on real sources. Run `./monthly-report`; read
[TOMORROW_HANDOFF.md](TOMORROW_HANDOFF.md). Online run
`20261125T221644Z-d886daf4` succeeded; 121 tests passed. Earlier integration
prompts below are historical. Remaining research gaps are 15 FX-pending fund
lines and unavailable index slots; routine monthly continuation needs no new
investment-approval gate.

## Latest priority — monthly repeatability

The owner additionally requires monthly regime/report updates. The implemented
orchestrator is `research/market_regime/monthly.py`; read
`docs/MONTHLY_REPORTING.md` and `docs/FINAL_REPORT_BRIEF.md` before older instructions
below. Its setup check currently fails honestly: no approved universe/approval
paths, no live-snapshot command or final one-page export command, PDF validator
dependency not installed. Eight orchestration tests pass.

Engineer: finish the current as-of snapshot and actual one-page exporter against
that artifact contract, configure the two command arrays and final input paths,
install the report environment dependencies, and demonstrate a real complete
monthly run plus a failed-refresh case preserving the last report. Never use the
old fixed diagnostic or fixtures as today's assessment. Support monthly dates
and immutable archives; do not create a parallel ad hoc monthly script.

Researcher: fix the ranking/display-name and mixed-market conventions once, and
document which changes require review versus normal monthly continuation. Do
not add a new human approval requirement every month for unchanged rules and
universe. Review the first actual monthly report and its freshness disclosures.

PM: schedule only the proven end-to-end command once operational; no automatic
job is installed by this implementation. Expose failed/stale outputs explicitly.

Shared workspace: `/Users/yaosun/Desktop/Master Folder/Startup Ideas/Trading Macro Market`.

## Owner decision

The owner accepts the April 2011–November 2026 empirical sample. The 2008 financial
crisis can be discussed qualitatively, clearly separated from measured results.
Do not backfill labels, infer 2008 fund performance from this detector, or claim
2008 validation. This resolves the coverage objection, not the remaining M5 checks
or individual instrument approvals.

## Prompt for researcher

Work in the shared workspace above. Complete M5 review of sealed diagnostic run
`research/market_regime/runs/20261125T165047Z-d6d97513/` using
`docs/LABEL_REVIEW.md`, `docs/MARKET_REGIME_IMPLEMENTATION_GUIDE.md`,
`research/market_regime/research_semantics.json` and `docs/PM_REVIEW_20261125.md`.

The owner accepts the empirical start on 7 April 2011. Treat 2008 only as a
sourced qualitative discussion, separate from empirical findings. Do not extend
the sample or change the detector to recover it.

Review mechanical evidence, the 2020/2022 input drivers and state chronology,
20 post-start undefined sessions, episode counts, and existing threshold
sensitivities. Explain market-based labels without equating them to official
recession declarations. Do not view ETF performance before issuing the verdict.
Write a reasoned Accepted / Accepted with limitations / Changes required verdict
in `docs/LABEL_REVIEW.md` and update current status in `docs/MARKET_REGIME.md`.
Owner sample acceptance is not evidence that the other checks pass.

Prepare the performance-universe addendum without examining returns:
38 main ETF candidates plus optional SSAC in `docs/ETF_CANDIDATES.md` and its
JSON inventory. All individual approvals/UK eToro checks currently remain pending;
do not infer them from the owner's sample decision. Preserve category changes.
The 11 commodity/currency index slots are not selected yet: propose exact index
identities, methodology, live/backfilled history and price/excess/total-return
definitions, with data-access evidence. No substitute ETF or CFD without approval.

Resolve the mixed ETF/index performance conventions with the engineer before
final runs: USD conversion, common dates and non-US closing times, distributions,
cash/collateral and risk-free treatment, and direct/indirect circularity mapping.
Preserve the approved one-session label/return convention and document the exact
mapping across non-US trading calendars; version any substantive spec change.
Do not silently treat a commodity price or FX spot index as an investable
total-return series. Do not splice US proxy ETF history into a UCITS fund.

Deliver a written M5 verdict, a coverage/limitations note and an explicit list of
unresolved universe/methodology decisions. Preserve sealed diagnostic artifacts.

## Prompt for engineer

Work in the shared workspace above. Read `docs/PM_REVIEW_20261125.md`,
`docs/LABEL_REVIEW.md`, `docs/MARKET_REGIME_IMPLEMENTATION_GUIDE.md`,
`docs/ETF_CANDIDATES.md` and `docs/ETF_CANDIDATE_INVENTORY.json`.

The owner accepts the empirical sample beginning April 2011; 2008 is qualitative
context only. Preserve detector v1.2 / semantics 1.2-S1 and sealed run
`20261125T165047Z-d6d97513`. Do not tune labels from performance.

Start M6 implementation and offline fixtures now, without producing final
performance results before M5 acceptance and explicit universe approval.
Do not ingest the superseded 50-ETF list or treat current candidates as approved.
Use manifest-driven instrument configuration, so final identities can be supplied
without changing the analysis logic. Keep candidate and approved universe statuses
distinct; an empty approved universe must fail clearly rather than use defaults.

Implement guide sections 3.3, 8.1–8.2 and 9–9.1: next-session return pairing,
distribution-adjusted returns, prescribed bill conversion, Sharpe/Sortino,
SPY benchmark alpha/std, episode-specific drawdowns, fixed-seed bootstrap,
250-session/3-episode minimum cells, counts/dates, circularity reruns, own-life
and common-window panels, calm/stressed panels and Sharpe/volatility bubbles.
Retain SPY as an analytical benchmark where required, separately from the
owner's eligible holdings. Read the prescribed chart skill if installed; if
`dataviz` is unavailable, report the gap and use standard plotting tools.

Coordinate the researcher's mixed ETF/index addendum before actual returns are
computed. Explicitly specify USD conversion, exchange-session/close alignment,
total-return versus spot/price index treatment and cash/collateral conventions.
Do not double-count cash yields or subtract risk-free as if every index were a
funded total-return portfolio. Report index results separately where definitions
are not directly comparable. Check SEMI's 2024 London listing against older
same-fund history; never fabricate or splice fund histories.

Use meaningful timing, FX-conversion, total-return, episode-boundary,
insufficient-cell and reproducibility tests with synthetic fixtures. Route all
eventual approved input acquisition through the central database, serial writers.
After M5 acceptance and universe approval, ingest the approved instruments,
produce a new immutable performance run, notebook/report, tables and charts with
code/spec/input hashes, actual windows and limitations. No final-run substitution
or removal of an approved instrument without documenting the coverage gap.

Deliver implemented analysis, test results and a concise remaining-gates handoff.
