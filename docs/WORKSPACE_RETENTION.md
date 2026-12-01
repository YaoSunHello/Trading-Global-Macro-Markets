# Workspace retention and maintenance

## What is authoritative

Keep source code, useful notebooks and tests, configuration and dependency
files, documentation, references, meaningful findings, final deliverables, and
unique source data. The local `data/macrodb.duckdb`, raw-response archive,
provenance, and acquisition evidence are not disposable caches. Credentials
stay local; never include their contents in an inventory or archive.

Preserve [yao-secret-theme.md](../yao-secret-theme.md), the reporting visual
source of truth, plus supporting fonts/licenses, templates, shared plotting
styles, and reusable report components. They are source assets, not disposable
rendering scratch. See [reporting style and adoption status](REPORTING_STYLE.md).

Protect the central data definitions (`config/catalog.yaml` and related source/
reference configuration), component registry/shared implementations, study
index and plans, unique gap/validation evidence, and **all finalized research
releases** under `research/releases/`. A generated latest catalog CSV may be
refreshed, but snapshots/data identities referenced by a release are immutable
evidence. The new directories/templates are source assets, not generated clutter.
See [the reuse-first workflow](REUSE_FIRST_RESEARCH.md).

The database and most run archives are gitignored. Git is **not** their backup.
Before risky maintenance, maintain a protected backup of unique local inputs
and reviewed deliverables. Do not copy secrets into research archives.

Sealed research archives contain exact file inventories and SHA-256 hashes.
Do not edit, partially prune, rename files inside, or run notebooks/rendering
helpers into those directories. In particular, frozen code copies are
reproducibility evidence, not duplicated live utilities to refactor.
Unmanifested Finder metadata is not a research artifact; remove it only after
checking the manifest and then verify the seal again.

## Monthly retention review

Review after a successful delivery and at least monthly. This is a manual
maintenance policy, not an installed scheduler or a change to any study runner.
Age is a review trigger, never sufficient evidence for deletion.

| Class | Retention rule |
|---|---|
| Pinned baselines and unique methods/data | Keep indefinitely while referenced by code, configuration, findings, manifests, or reproducibility requirements. Keep at least one complete representative run for every distinct methodology. |
| Monthly deliveries | Keep one complete successful revision per reporting month, the currently published revision, and revisions supporting a decision or materially different conclusion. Review redundant same-month revisions after 30 days; remove a sealed run only as a whole after explicit dependency review and approval. |
| Finalized research releases | Preserve every published version, its review, essential data/model/code identities and report artifacts. New conclusions create a new version; no exploratory expiration or silent replacement. Research approval is distinct from live-trading authorization. |
| Other successful exploratory runs | Keep reviewed findings and complete representative inputs/code/results. Review regenerable/repetitive exploratory payloads after 14 days against representatives by hashes/configuration, not by performance; retain the latest useful run and compact summaries. Unique evidence, unresolved questions and referenced outputs are exempt. |
| Failed/interrupted exploratory runs and logs | Review after 7 days. Keep unresolved failures, unique code/inputs, and concise error/refresh receipts; remove only diagnosed, superseded payloads. Do not delete an active run or lock file. |
| Database batch mirrors | Review after 30 days or a large ingestion. Remove only after exact row comparison with the retained database and reference checks; retain current Parquet snapshots and raw provenance. Mirrors still get written by ingestion; this policy does not disable that behavior. |
| Scratch previews and caches | Remove after review/use, or at the monthly review. Keep reusable scripts in `tools/`, never only under `tmp/`. Exclude active, tracked, unique, and manifested files. |
| `results/`, final PDFs, papers/books | Keep meaningful findings, representative results, reference sources, and final deliverables. Regenerability alone is not a reason to delete them. |

For each cleanup: inventory the **whole workspace**, check Git status including
ignored files, identify protected baselines and references, estimate savings,
and obtain approval for the exact proposed scope. Recheck for concurrent edits
before deletion. Do not use blanket `git clean`, wildcard recursive deletion,
or broad rules such as "delete every runs directory."

Afterward, run the relevant existing tests and `./monthly-report --check`,
verify retained seals, confirm raw-source references resolve, and measure disk
usage. Do not refresh live sources just to validate housekeeping.

## Cleanup on 2026-11-27

The approved scope covers all workspace subfolders, not just `research/`.
No analytical code, thresholds, transaction-cost assumptions, application
behavior, database contents, or Git history is changed.

An existing real-database audit test previously used a writable connection,
which re-executed schema setup (including `CREATE OR REPLACE VIEW`) and changed
the database file identity during the initial test run. Observation counts
and exact batch-row comparisons remained unchanged. The test now explicitly
uses and closes a read-only connection; the cleanup itself checks the
database identity before and after deletion and does not compact or replace it.

- Remove 28 `data/parquet/bronze_batches/*.parquet` mirrors after comparing
  every row with `bronze_observation` using `EXCEPT`: zero differing/missing
  rows. Keep `data/parquet/{bronze,silver,reference,policy}/`, DuckDB, and raw
  sources. The database retains batch IDs and original source provenance.
- Remove only `intervals.csv` and `intervals_lag1.csv` from unsealed draft
  `research/market_regime/actual_runs/20261125T212119Z-2e07b38f/`. Keep its
  PDF, metrics, rankings, unique source-code snapshots, and all frozen inputs.
  Its historical review remains valid evidence about that draft, not the
  later accepted delivery.
- Consolidate repeated VIX runs into the
  [compact historical-results index](../research/vix_regime/retained_results/INDEX.md).
  Preserve their summaries/configuration/unique evidence; delete only payloads
  matching the retained representative at the same relative path.
- Remove the old refresh `before.csv` and `changes.csv` for
  `20261111T102139Z`; keep its summary/tasks/versions/freshness receipts,
  database observation history, and current quality reports.
- Remove disposable Python/pytest caches, Finder metadata, and the nine
  rendering-preview PNGs under `tmp/pdfs/`. Keep unique validation evidence
  and the auxiliary PDF in `output/pdf/`.

At the owner's follow-up request, remove `tmp/monthly-validation.txt` and
`tmp/monthly-validation-final.txt`, then the empty `tmp/` directory (another
8 KiB). The former records superseded test failures; the latter's meaningful
result, 121 tests passed in 26.39 seconds, remains in
`PM_DELIVERY_PROGRESS_20261125.md`. These obsolete logs are not application
inputs. Reusable `tools/`, `tests/`, the theme specification, and all reporting
components remain preserved.

All sealed archives remain intact, including the accepted diagnostic
`runs/20261125T165047Z-d6d97513`, the original 23-line delivery
`actual_runs/20261125T213359Z-93fc198f`, the 35-line delivery
`actual_runs/20261125T231059Z-6fbd7372`, and the successful monthly archive
`monthly_runs/2026-11/20261125T221644Z-d886daf4`, relative to
`research/market_regime/`. Older diagnostic/synthetic archives and interrupted
monthly work also remain because they contain provenance or unique work.

The older synthetic archive `performance_runs/20261125T201823Z-3c1c905b`
had a pre-existing extra `.DS_Store`, with no changed or missing manifested
artifacts. Removing that unmanifested metadata restores inventory verification;
the seal and research files are not changed.

Measured recovery: **664.5 MiB (696.8 MB)** from 942 removed files, with 95
evidence files consolidated into compact historical folders. More unique
metadata was retained than the initial estimate assumed. The local virtual
environment remains installed; its disposable bytecode was cleared.

Post-cleanup checks: 297 tests passed; the monthly setup check reported ready;
all seven retained seals verified; all 855 distinct raw-response paths resolved;
and every saved empirical metric cell in the 35-ETF delivery reproduced
exactly for both execution lags without source access. Database identity
remained unchanged during cleanup and these subsequent checks. Upstream
Backtrader/PDF-library deprecation warnings remain. No live refresh was run.
Signal-only, portfolio, and incremental demo commands also ran successfully.
Database init/build/report/export were exercised against a disposable isolated
database, and both preserved rendering helpers produced readable output.
Temporary verification outputs were removed; local documentation links and
patch whitespace checks passed.

## Reconstructing removed outputs

**Bronze batch mirrors:** `_mirror_batch_parquet` in `src/macrodb/ingest.py`
defines each mirror as
`SELECT * FROM bronze_observation WHERE batch_id = <recorded batch ID>`,
exported as Parquet. Re-export a needed batch from a read-only DuckDB
connection with `COPY` to a new file under `data/parquet/bronze_batches/`.
`python -m macrodb.cli export` refreshes the current layer snapshots; it
does **not** recreate per-batch mirrors.

**Draft interval tables:** use the draft's retained `code/performance_data.py`
and `code/performance_spec.py`, not today's evolving analysis implementation.
For each instrument in its `research_universe.json`, call the archived
`prepare_panel` with its frozen prices/FX, accepted labels/schedule, risk-free
events, age calendar, and benchmark levels. For `circularity == "direct"`,
also use the saved exclusion labels named by `inputs/exclusions.json`.
Concatenate each instrument's `base`, then `ex_own` panels in universe order,
assign `variant`, and add `native_year = end_date.dt.year`. Run with the saved
`PerformanceSpec` for execution lags 0 and 1 and write with
`to_csv(index=False)`. These are the interval-table operations in the
archived `code/analysis.py:analyze`; no refitting or downloads are needed.
Before cleanup, reconstruction was checked against both original CSV hashes.
Use a fresh output directory rather than modifying the historical draft.

**Repeated VIX payloads:** the index maps compact archives to the complete
same-method representative. Unique retained metadata still describes its
original run. Today's ETF/SPY strategy is different from the earlier
contango/cash and backwardation/cash experiments; do not rerun today's rule
and call it reproduction of those older methods.

**Refresh diagnostics/previews:** the current report command regenerates
current coverage/quality reports, not the exact old before/after diff. Old
observation and batch history remains in DuckDB. Rendering previews can be
rebuilt from the retained PDFs.

## Preserved rendering helpers

Run from the workspace root:

```bash
# macOS PDFKit/AppKit helper; create a disposable destination first.
mkdir -p tmp/pdf-preview
swift tools/render_pdf.swift research/market_regime/final_report/report_final.pdf tmp/pdf-preview

# Optional historical layout demonstration; pandas + ReportLab required.
# Reads the retained synthetic run, not empirical market returns.
python tools/build_performance_reader.py
```

The Python helper keeps its original fixed input/output paths and calculations.
It writes `output/pdf/Performance-Demonstration-Readable.pdf`; it is not the
monthly publisher. ReportLab and the Swift helper are optional manual tools,
not new requirements for the research framework.

## Working tree versus Git history

At assessment, working files occupied about 3.35 GiB and `.git` another
36 MiB. No history-only paths were found across local refs, but prior versions
of tracked findings, code, books, and references remain in Git. Large local
run archives and the database are ignored and are not rescued by Git history.
Removing a tracked export would not remove its historical blobs.

No history rewrite, force-push, object pruning, or Git garbage collection is
part of this cleanup. DuckDB also reports about 398 MiB of internally reusable
free blocks; they remain allocated for future database use. Compaction or
database replacement is excluded from the approval.
