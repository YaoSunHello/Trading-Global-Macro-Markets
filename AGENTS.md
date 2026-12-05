# Reuse-first research and engineering

Before building a new component, collecting data, or launching a study:

1. Inspect `research/studies.yaml`, relevant completed findings/reviews,
   `research/releases/`, `research/components.yaml`, `src/`, `tools/`, existing
   study modules and report/notebook components. Search before writing a
   parallel implementation.
2. Read `config/catalog.yaml` / `config/providers.yaml` and inspect actual local
   coverage with `macrodb catalog-report` and `macrodb assess-data` (or
   `python -m macrodb.cli ...`). Both new inventory commands open DuckDB
   read-only and never collect data. The gap screen does not prove complete
   calendars, suitable vintages, or leak-free inputs.
3. Record the pre-study asset search, input requirements (including warm-up),
   gap assessment, component versions/parameters, reused/extended/new assets,
   and reasons for any new implementation. Use `research/templates/`.
4. Enrich MacroDB centrally only for identified missing/outdated series.
   Prefer targeted provider/series incremental refreshes. Historical backfills,
   revised-history providers, disabled providers, or unavoidable full requests
   need a recorded reason. Never download replacement datasets inside a rule.
5. Reuse shared implementations through `research_library` where registered.
   Keep new reusable features/models in shared modules, with focused tests,
   assumptions, examples, validation status, and a registry entry. Preserve
   compatibility or publish a new component version. Do not copy frozen code
   snapshots out of archives and treat them as new independent implementations.
6. Freeze the hypothesis, data identities, component configurations, code
   revision/dependencies, execution/cost conventions, and validation plan before
   outcomes. Fitted models require separate fitted artifacts, training dates,
   preprocessing fit scope, feature order, seed and split/refit policy.
7. Validate and report weaknesses, robustness, failure cases and limitations.
   `yao-secret-theme.md` is the visual source of truth; use
   `src/research_reporting/`, register the licensed local `assets/fonts/`
   before charts, and reuse `cici_a4_report@1.0.0` for new English PDF reports
   (the compatible branding wrapper around `yao_a4_report@1.0.0`).
   Read `docs/THEMED_MARKET_REPORTS.md`; disclose remaining legacy/font
   exceptions. The pinned monthly publisher is not automatically restyled.
8. Publish a new immutable version under `research/releases/<study>/<version>/`
   only after the documented promotion review. Successful tests/runs, good
   returns, and historical reviews do not themselves approve new research.
   Research approval is never authorization for live trading.

See `docs/REUSE_FIRST_RESEARCH.md` for commands, scope, promotion criteria, and
the current limitations of these lightweight mechanisms.

Preserve catalogs, component definitions, study records, reviewed releases,
theme/fonts/templates, unique data, credentials, and uncommitted work during
cleanup. Use shorter review periods for regenerable exploratory outputs.
Do not move/edit hash-pinned market-regime code, configuration or sealed
archives as housekeeping. Do not overwrite findings or rewrite Git history.
Use read-only database connections for inventory, research audits and replay.

## Report branding

For future work the theme is **CiCi's Secret** (English) / **七七的秘密**
(Chinese), as requested on 4 December 2026. Keep the existing palette, licensed
fonts and layout. `yao-secret-theme.md` remains the canonical filename for
compatibility; do not restyle or rename sealed historical outputs or the pinned
monthly publisher as part of this naming change.
