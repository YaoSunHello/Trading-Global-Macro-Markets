# Reuse-first research

**Inspect existing assets -> assess gaps -> reuse or extend -> run research ->
validate -> publish a reviewed, versioned research release.**

This is a repository workflow, not a new research platform. MacroDB remains
the data foundation; existing engines and study methodologies are unchanged.
The new code fills two specific gaps: a unified read-only data inventory/gap
screen and stable component resolution/provenance. It does not duplicate
ingestion, implement new indicators, fit models, or automatically approve work.

## 1. Discover before collecting or implementing

Start with [the study index](../research/studies.yaml), its linked findings and
reviews, [the component registry](../research/components.yaml), and
[finalized releases](../research/releases/README.md). Also inspect existing
`src/`, `research/`, notebooks, `results/`, and relevant documentation: the
initial registry is deliberately selective, not a claim that unlisted code
does not exist. Historical results retain their original scope and weaknesses.

Copy [the study plan](../research/templates/study_plan.yaml) and
[data requirements](../research/templates/data_requirements.yaml) into the
new study's source directory. Use a unique exploratory output directory, not
an older result directory. Record what you searched, reused, extended or added,
why existing assets do not fit any proposed new implementation, and where
reusable additions are registered. Define the question, papers, hypothesis,
falsification criteria, timing and validation plan before examining outcomes.

## 2. Maintain the central data catalog and assess gaps

`config/catalog.yaml` is the authoritative dataset/series/source registration;
provider configuration describes source constraints. Do not start a parallel
hand-maintained coverage spreadsheet. Refresh the local inventory from
registered database metadata and the existing coverage/policy reports:

```bash
python -m macrodb.cli catalog-report
python -m macrodb.cli assess-data research/templates/data_requirements.yaml \
  --out data/reports/example-gap-assessment.json
```

Both commands open the existing DuckDB **read-only**, close it, and perform no
network requests. `catalog-report` writes `data/reports/data_catalog.csv`
(or `--out PATH`), with each registered dataset/source mapping, fields,
canonical/native frequency and units, usable date coverage, row/gap/quality/PIT
status, storage/raw archive locations, provider update mode/command,
transformation pointer/hash, mapping notes and catalog hash. Datasets without
stored observations remain visible. FOMC documents are represented separately
as event storage, not misreported as ordinary scalar Silver series.

The database reference tables must have been initialized/synchronized through
the normal approved `init`/ingestion workflow; this read-only inventory does
not modify stale metadata to match edited configuration. Snapshot metadata and
actual source/transformation provenance must be retained with a study, not
just a mutable catalog CSV. For exact data identity retain Bronze/version IDs,
source response hashes, transformation/code versions and the frozen input
frame hashes used by the run. The catalog is for discovery, not a substitute
for those identities. Never put API keys or raw authenticated request
parameters in the catalog.

Transformation hashes in this discovery snapshot identify **current reference
code**, not necessarily the historical code that built already-stored rows.
Retain the actual build/run provenance when assessing and releasing a study.

Each requirement explicitly names canonical series, provider and field, start
and end dates, an allowed end lag in calendar days, and whether genuine
historical availability is required. Include lookback/warm-up history in the
start date. `assess-data` reports unregistered/ambiguous mappings, missing
data, short history, stale endpoints, stored quality/gap flags and unreliable
historical availability. Exit status **2** means outstanding work/review;
status **0** means only that every item is a **reuse candidate**.

**Screening limits:** endpoints do not establish internal completeness. The
underlying daily coverage estimate uses weekdays rather than exchange
calendars, and quality/gap flags cover all stored history, not just the study
window. Suspect-but-usable observations remain visible in the catalog and need
an explicit study decision. This screen uses latest stored revisions; it does
not replay historical information sets, verify release clocks, inspect fitted
model leakage, or assess event-document coverage. Use the existing
`MacroDB.get(as_of=..., vintage=...)`, PIT/quality APIs, study-specific calendar
checks and `policy_report` as appropriate before accepting inputs.

### Close only the actual data gaps

Record whether each requirement can be reused, needs an update/backfill, needs
quality/availability review, or is blocked. Do not fetch while merely screening.
For an approved update, select only affected providers/series, then rebuild
Silver for those series:

```bash
python -m macrodb.cli ingest --provider fred --series US.CPI.ALL_ITEMS.SA
python -m macrodb.cli build-silver --series US.CPI.ALL_ITEMS.SA
python -m macrodb.cli catalog-report
```

Overlap adapters (FRED, ECB, Yahoo, Stooq and Treasury) already request a rolling
revision/catch-up window, extended after missed refreshes and for slower
release periods. This is intentionally broader than strictly missing dates.
An incremental tail update does **not** fill missing early history; document a
deliberate full/backfill decision when necessary. French/OECD request revised
full history; eToro returns only its latest 1,000 candles and cannot satisfy an
arbitrary old-history gap. FOMC has its own document ingestion/lineage process.
Disabled/unavailable sources need a deliberate source decision, not a hidden
substitution. See [provider limitations](PROVIDERS.md). Retain raw responses,
original versions, source identifiers, availability assumptions and
transformation metadata centrally. Research must consume MacroDB rather than
independently downloading replacement input files.

## 3. Reuse versioned components, not copied notebook cells

[research/components.yaml](../research/components.yaml) records stable names,
explicit implementation-contract versions, inputs, parameters, outputs,
examples, dependencies, tests/status, assumptions and restrictions.
`src/research_library/` is the shared lazy-loading entry point:

```python
from research_library import search_components, resolve_component

matches = search_components("Treasury")
component = resolve_component(
    "treasury_par_bond_return", "1.0.0", {"n_years": 8.0}
)
returns = component(y0=entry_yields, y1=exit_yields, tau=elapsed_years)
identity = component.provenance()
```

Run repository research with `PYTHONPATH=src:.` from the workspace root.
Resolution requires an exact name/version, rejects unregistered parameters,
records effective defaults, and captures implementation/definition-file
hashes and installed dependency versions. The initial `1.0.0` identifiers
describe these registry contracts; they are not validation claims or promises
that changing source remains backward compatible. Check provenance as well as
the name/version. Runtime data and objects such as `SignalDefinition` and
session calendars are passed separately and must be captured in the study's
frozen configuration/input identities; `component.provenance()` alone does
not serialize them or all transitive imports.

The initial entries wrap existing momentum, Treasury return/yield/calendar,
VIX rule and fixed cyclical/defensive calculations. Formulas remain in their
existing modules to avoid altering pinned/reviewed code; not every legacy
feature has been physically moved into `src/`. New reusable implementations
belong in shared `src/` modules, with an explicit contract, focused tests and
registry documentation. Extend compatibly when possible; add a new version
for changed numerical meaning, defaults, input contracts or fitting procedure,
and keep prior versions recoverable. Document adapter/migration needs rather
than silently making older studies resolve to new behavior.

[signal_pool.yaml](../research/signal_pool.yaml) remains the hypothesis/
signal-candidate register, not a competing implementation registry.
Engineering tests are not statistical validation. The fixed 42-session
feature remains an unvalidated candidate. MACD and PCA were examples in the
requested workflow; **neither is registered/implemented by this change**.
The notebook-local pairs model has not been promoted into the shared library.
Some legacy statistical utilities require undeclared optional dependencies
(for example statsmodels); they are not advertised here as ready-to-use
validated components.

### Fitted models and leakage

Reusable model/fitting code belongs in the shared library; a fitted PCA,
scaler or other learned state is a separate artifact. If a study uses one,
record at least:

```yaml
fitted_models:
  - implementation: {name: REGISTERED_NAME, version: EXACT_VERSION, parameters: {}}
    artifact: models/fit-001.bin
    artifact_sha256: REQUIRED
    training_period: {start: YYYY-MM-DD, end: YYYY-MM-DD}
    training_data_manifest: inputs/training-manifest.json
    preprocessing: {feature_order: [], transformations: [], fit_scope: training_only}
    split_and_refit_policy: REQUIRED
    random_seed: REQUIRED_OR_EXPLICITLY_NOT_APPLICABLE
    evaluation_period: {start: YYYY-MM-DD, end: YYYY-MM-DD}
```

Fit imputation/scaling/selection and model state on training data only.
Validate the training cutoff against each forecast and walk-forward refit,
record overlap/embargo decisions where needed, and prevent test-period tuning.
Do not treat a current full-sample PCA fit as historical, reusable features.
No fitted-model artifact manager or automated leakage validator exists yet.

## 4. Separate experiments from finalized research

Study source/plans live with `research/<study>/`; regenerable experiments use
unique local run directories or `data/backtests/`. Existing findings and
sealed archives remain at their original locations, indexed by
[studies.yaml](../research/studies.yaml). Do not bulk-move them or claim they
have passed new criteria.

Future finalized releases use
`research/releases/<study-id>/<release-version>/` and the
[release manifest](../research/templates/release_manifest.yaml).
Keep exact recoverable code (clean commit, or an immutable sanitized source
snapshot plus manifest for uncommitted changes), dependency versions, data
identities and source/transformation metadata, component versions/parameters,
reproduction command and expected outputs. Never put credentials into a
source snapshot. Existing `signal_backtest.provenance.FrozenRun` can capture
code/config/input identities for suitable runners; do not build a parallel
provenance system or assume every older runner already integrates it.

Retain the final report/charts following
[yao-secret-theme.md](../yao-secret-theme.md), validation/robustness evidence,
failure cases and known limitations, and the named review/date/conditions.
Protect essential fitted artifacts and immutable external references.
Record each final artifact's SHA-256 in the manifest (excluding the
self-referential manifest hash); a Git commit or separate receipt can anchor
the manifest itself.

## Promotion to approved research

All of the following require an explicit documented review before changing a
candidate to `approved_research`:

1. The question, paper claims, fixed methodology, exploratory decisions and
   reuse/gap assessment are recorded, with justified additions in the registry.
2. Exact code, dependencies, input identities, availability/quality choices
   and component configurations are recoverable; the stated reproduction
   command is checked against the retained outputs by the reviewer.
3. Timing, leakage, survivorship, unit/price/currency choices, execution/cash/
   costs and benchmark comparability are reviewed with evidence. Fitted-model
   training/preprocessing/refitting is checked separately.
4. The preregistered or explicitly disclosed validation plan, uncertainty,
   sample size, dependence/multiple testing, robustness, failure cases and
   applicability limits are reviewed. Missing out-of-sample evidence must be
   explicit and restrict the claim; good performance or a passing test is
   insufficient. Negative findings may be approved as research.
5. Final report/charts are checked against the visual specification, including
   actual fonts, formats, palette, legibility, sources/as-of and disclosures.
   Missing brand fonts or unresolved format/layout alignment block promotion
   of new releases; document legacy exceptions without claiming compliance.
6. A named human reviewer records approval date, review evidence, status and
   conditions under which the finding applies. Significant limitations remain
   in the final report, not only in a private checklist.

`approved_research` means approved evidence for its stated scope. It is
**not** approval to trade live; execution/risk/operational authorization is a
separate process not implemented here. Historical PM/label/report acceptance
has not been automatically translated into this new status.

Once published, preserve a release unchanged. New evidence or conclusions
require a new version and an explicit supersession explanation; do not silently
overwrite an old conclusion. These are manual review/Git policies, not an
automated release gate. See the [release directory](../research/releases/README.md)
and [retention policy](WORKSPACE_RETENTION.md).
