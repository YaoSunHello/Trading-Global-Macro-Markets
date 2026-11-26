# Project recap and data flow

Reviewed 19 November 2026.

## What is built

`macrodb` is a local historical macroeconomic and market database, implemented in
Python with DuckDB and Parquet. There is no website frontend in this repository;
the website connections are provider adapters that download research inputs.

The catalog defines canonical series, units and provider mappings. Adapters cover
FRED/ALFRED, ECB, Treasury FiscalData, official Federal Reserve policy documents,
Yahoo Finance, OECD, Stooq and Kenneth French. Routine refreshes use enabled
providers; Yahoo requires explicit selection. Stooq and French remain disabled.

## Website-to-research flow

```mermaid
flowchart LR
    A[Provider websites and APIs] --> B[Adapters: rate limits and retries]
    B --> C[Raw response archive and provenance]
    C --> D[Bronze: source observations and revisions]
    D --> E[Silver: normalized units and quality flags]
    E --> F[MacroDB access and point-in-time queries]
    F --> G[Research inputs]
    E --> H[Coverage and quality reports]
    D --> I[Parquet snapshots]
    E --> I
    J[Official Fed documents and FRED targets] --> K[Central policy events and source lineage]
    K --> G
```

FRED incremental refreshes retain vintage history where available. Other providers
generally establish availability at ingestion, and cannot reconstruct historical
knowledge. Approved October 2025 CPI estimates remain explicitly flagged, with
actual creation times and source lineage. They are not official releases.

## Research completed

| Study | Existing finding | Location |
|---|---|---|
| Inflation states | States can be measured; momentum is noisy and Treasury-return relevance was not established. | `results/inflation_states/FINDINGS.md` |
| Policy cycles | Fixed duration rule shows a full-sample advantage, but trails bills in reserved cycles. | `results/policy_cycles/FINDINGS.md` |
| Hiking-cycle completion | Numerical completion filter is not validated; no numerical activations occurred. | `results/hiking_cycles/FINDINGS.md` |
| Equity relative strength | Weak descriptive relationship; insufficient independent cycles for validation. | `results/equity_treasury/FINDINGS.md` |

These are existing frozen research findings, not recomputed conclusions from the
latest refresh. Changed input hashes require a separately versioned research run.
October 2026 inflation sensitivity is recorded separately in
`results/inflation_states/LATEST_OCT2026.md` and uses estimated October 2025 history.

## Refresh procedure

Run these commands sequentially: DuckDB permits only one writer. Tests that read
the local database must also wait for ingestion to finish.

```bash
PYTHONPATH=src python3 -m macrodb.cli ingest --provider fred ecb treasury yahoo fomc oecd
PYTHONPATH=src python3 -m macrodb.cli build-silver
PYTHONPATH=src python3 -m macrodb.cli report
PYTHONPATH=src python3 -m macrodb.cli export
PYTHONPATH=src:. python3 -m pytest -q
```

Inspect ingestion task outcomes as well as the process exit status: one source
failure does not abort other tasks. Reports retain historical ingestion issues.
The ECB refinancing rate is a change-date series; an empty HTTP 200 CSV window
means no new observations. Empty non-CSV responses still fail validation.

Generated database, raw archives, reports and snapshots live under gitignored
`data/`. The current coverage and quality summary is `data/reports/report.md`.

## Refresh result: 19 November 2026

The initial network-enabled batch added 380 Bronze records. After correcting the
ECB empty-window handling, verification batch `20261119T095536-e88d8fc1`
completed all 40 tasks successfully, with no further new records. No new policy
events were added. Silver rebuilt 40 series and wrote 301,672 versioned rows;
coverage reports and Parquet snapshots were regenerated.

ECB FX and Yahoo market coverage extends through 18 November. OECD CLI and
Treasury average-rate coverage extends through October. The coverage report still
flags `EA.HICP.ALL_ITEMS.YOY` (last observation December 2025); a successful source
request does not guarantee a fresh observation. The discontinued single Fed
target series is also flagged stale, as expected (last observation December 2008).
Historical failed/interrupted ingestion attempts remain in the audit trail.
