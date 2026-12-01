# Monthly market-regime report — one-command operation

**Late-session update:** config now targets sealed 35-line v1.3 + M1 delivery
`actual_runs/20261125T231059Z-6fbd7372`. See [current tomorrow notes](TOMORROW_HANDOFF.md)
for superseding coverage, validation and publication status. The older 23-line
coverage descriptions below are historical. eToro fetches latest 1,000 candles;
other configured sources use incremental windows. Expanded monthly online
execution has not been independently verified by the late PM check.


## Tomorrow's command

From the project folder:

```bash
./monthly-report
```

The launcher selects the project-local `.venv-monthly` environment and sets its
own working directory. It also works when invoked by absolute path from elsewhere.
No manual ingestion, file copying, approval editing or separate PDF command is
required for the reviewed research scope.

**Latest report:** `research/market_regime/monthly_runs/latest.pdf`.
**Latest status and archive location:** `research/market_regime/monthly_runs/latest.json`.
Each run prints its progress and the final PDF path. Exit 0 means published;
a nonzero exit means failed, with the prior good report retained.

## What is delivered

One-page actual-data A2 landscape PDF: current rules-based regime and stress
assessment, historical regime timeline, five-regime ETF performance matrix,
and Top/Bottom research candidates. The reviewed initial coverage is **23 of
38 fund lines**. Fifteen non-USD lines remain unavailable until the separate FX
convention is resolved; commodity/currency index sources are also unavailable.
These limitations remain visible. This is a proposed research universe, not
investment approval or verified eToro ownership eligibility. Pending investment
approvals do not prevent the already authorised descriptive research workflow.

## Useful commands

```bash
./monthly-report --check
./monthly-report
./monthly-report --month 2026-11 --allow-partial-month
./monthly-report --month 2026-10
./monthly-report --offline
```

Default: current calendar month, explicitly month-to-date when incomplete.
Selecting a completed month caps performance history at that month-end.
The current regime is always evaluated **as of the actual run cutoff**, after
refresh, and never falsely backdated to the selected month-end. The historical
sample and the current-assessment timestamp are separate in the report/receipt.
Every invocation writes a new dated revision, including reruns within a month.
`--offline` is a diagnostic/replay option: it skips downloads, is marked offline,
and still enforces current source staleness. It must not imply freshly fetched data.

## Execution and state continuation

1. Verify the accepted detector, sealed actual research baseline, scope and
   frozen identity/measurement/ranking hashes. No thresholds are tuned.
2. Acquire a nonblocking run lock. Refresh required registered fund, detector,
   bill and benchmark series centrally and incrementally with a single writer.
3. Rebuild Silver and save quality evidence. Any provider error stops publication.
4. Save a UTC cutoff after refresh and only consume versions actually known
   and available before it; finality and source-lag checks remain in force.
5. Preserve the accepted historical prefix. Reconstruct intervening daily states
   from source histories known at the cutoff, then evaluate the current regime.
   This avoids artificial persistence resets when reports run monthly rather
   than daily. Intervening states are explicitly **as-of-known reconstructed
   history**, not claims of historical live or point-in-time signals. Revisions
   learned after the cutoff are excluded; prior published reports never change.
6. Extend performance labels beyond the original November-2026 endpoint,
   respecting the chosen month and last completed session. Recompute actual
   returns, evidence thresholds, confidence intervals, stress/common-window and
   execution/source-family sensitivities. Missing lines stay unavailable.
7. Render and structurally check the one-page PDF, render a preview, validate
   disjoint ranking lists and supporting files, hash/seal the archive, then
   publish `latest.pdf` and `latest.json` only on success.

The baseline layout was visually reviewed. Monthly runs perform automated
page-count, text-boundary and rendering checks; they do not pretend a human
reviewed each new report. Source-data quality limitations and overlapping
exposures remain research limitations, not guarantees of future performance.

## Archive and troubleshooting

Follow the [workspace retention policy](WORKSPACE_RETENTION.md) during monthly
maintenance. Pinned baselines and published/meaningful revisions remain
protected. Never partially prune a sealed archive or generate previews inside
it; exact file inventories are checked as well as hashes.

`research/market_regime/monthly_runs/YYYY-MM/RUN-ID/` contains the PDF and preview,
metrics, identity and ranking tables, price/provenance Parquets, live input and
prior-state snapshots, quality reports, code/configuration copies, status and
SHA-256 manifest. `SEALED.json` identifies successful sealed runs.

- Setup check fails: inspect the printed dependency/scope/hash issue. Changed
  research methods require an explicit configuration revision, not fake approvals.
- Provider/network failure: inspect the new archive's `refresh.json`, quality
  evidence, `status.json` and `failure.log`; retry the same command later.
- DuckDB busy: wait for the other writer; do not interrupt or run concurrent refreshes.
- Stale/undefined current regime: publication stops; latest good report remains
  dated. Never present that previous PDF as newly updated.
- A complete month does not mean identical results on rerun: adjusted-price
  providers may revise history. Each revision has its own recorded inputs/hashes.

On a new machine, recreate the local environment before the first run:

```bash
python3 -m venv --system-site-packages .venv-monthly
.venv-monthly/bin/python -m pip install -e '.[monthly-report]'
./monthly-report --check
```

FRED credentials remain in the existing local `.env`/environment. No credentials
are printed or copied into report artifacts. Network access is required for the
normal command. The local environment and secret files are gitignored.

## Schedule

No unattended scheduler is installed. Run the same command on demand tomorrow
and monthly thereafter, preferably on the second business day after month-end
with `--month YYYY-MM` for the completed month, or run it without flags for the
current assessment/month-to-date report. Scheduling can trigger this exact
verified command later; it must preserve its working directory, credentials,
network access and nonzero-exit reporting.
