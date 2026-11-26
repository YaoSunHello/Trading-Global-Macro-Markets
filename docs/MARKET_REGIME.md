# Multi-asset market-regime study: scope and status

**Latest delivery: PARTIAL 35 of 38 actual ETFs**, plus 43 separate, unranked
eToro price rows. The visually checked, sealed
[one-page landscape PDF](../research/market_regime/final_report/report_final.pdf)
uses **convention v1.1-v1.3 + M1**, code **performance-0.3**, and unchanged
detector **v1.2 / 1.2-S1**. Highest/Lowest lists are conditional Sharpe research
comparisons, not favour/avoid instructions or investment approval.

**Current assessment:** Early recession / stressed, as of
**2026-11-25T23:11:23.284989+00:00**, state age **5 XNYS sessions**.
G=-0.632888, G63=0.091718, I=-0.881665, S=2.214320.
This is market-implied, not an official recession or CPI statement.
The accepted historical timeline still ends on 24 November; the current
assessment is separately refreshed, with saved source clocks and provenance.

**Final engineering handoff:** shared `main` worktree at
`/Users/yaosun/Desktop/Master Folder/Startup Ideas/Trading Macro Market`.
No alternate worktree or new commit. Immutable run:
[20261125T231059Z-6fbd7372](../research/market_regime/actual_runs/20261125T231059Z-6fbd7372/SEALED.json),
**423 hashed artifacts**. Its `report.pdf` is byte-identical to the fixed
`research/market_regime/final_report/report_final.pdf`.
PDF SHA-256: `b17ff17f97c7ac72c2b4e221ad021f6ed07dab2553f2e35addc007b964ffe49c`.
Manifest SHA-256: `0770a792b44ef146772c5ef3228e4ef0fddb87c568015a5177aeb8028006180d`.
The actual PDF was regenerated once. Only supporting PNG layout was corrected
afterward; no PDF, metric or rule was recalculated for that correction.

Supporting evidence in that run: `metrics.csv`, `metrics_lag1.csv`,
`identities.csv`, `price_metrics.csv`, `price_identities.csv`, own-life/common-window
`plots/`, calm/stressed and circularity comparisons, `inputs/`, `live_snapshot/`,
`performance_spec.json`, `methodology.json`, code snapshots and
`visual_review.json`. All 12 supporting charts and the one-page PDF were
personally inspected. **135 tests passed in 26.42s** (`acceptance_tests.txt`);
the subsequent archive-metadata-only monthly correction passed its **6 focused
tests** (`monthly_metadata_tests.txt`). Saved-input empirical replay matched
every metric cell for both lags; the original 23-fund primary values remain
exactly unchanged. Sealing also independently replayed the current assessment.

**Remaining limitations:** EQQQ, SEML and EEXF identities are withheld, not
simulated; the owner explicitly authorised this partial delivery. SEMI is
measured but too thin for the current-regime list: 34 funds qualify there.
GBP/EUR lines use own-currency excess, approximating USD-hedged returns, with
native-hold timing and pence scaling; cash tenors differ from the USD bill.
SONIA/EONIA/ESTR are centrally ingested with conservative release reconstruction
and original timestamps retained, not represented as reliable historical PIT.
The six bond funds retain unverified adjustment arithmetic: IEMB has 79/166
issuer amount mismatches; IGLO one; other matched/shifted events do not prove
adjusted-close correctness. Rankings were not reshaped. Stress-matched ordering
has 24 eligible names and retains 3/5 primary highest-list names.
eToro raw history is centrally preserved as-is; the open 25 November bars are
excluded and one contradictory silver date is quarantined. Its short,
roll/calendar/funding-unverified price series have no Sharpe or ranking.

**Monthly workflow operational:** run `./monthly-report`.
[Tomorrow handoff](TOMORROW_HANDOFF.md) · [Process](MONTHLY_REPORTING.md).
`config/market_regime_monthly.json` now references the sealed 35-fund baseline,
frozen method/identity/circularity documents and code hashes; future refreshes
use fresh central prices, local cash and append/merge eToro latest-1,000 history.
Monthly archives now save the explicit performance specification and all
configured methodology evidence. No automatic schedule or extra monthly
report generation was started for this handoff. The older real online run
`20261125T221644Z-d886daf4` (51/51 tasks, 23/38 funds) remains historical.
The latest PDF link identifies the new first-actual baseline, not a newly
completed monthly refresh.

**Controlling final delivery brief:** [FINAL_REPORT_BRIEF.md](FINAL_REPORT_BRIEF.md).
Owner requires one readable page: a current as-of-data rules-based regime,
historical actual ETF/index regime comparison, regime timeline, and current-regime
Top 5 / Bottom 5 allocation candidates. **Delivered:** the visually checked
[ONE-PAGE A2 landscape PDF](../research/market_regime/final_report/report_final.pdf),
with a separate live as-of assessment, actual fund histories and fixed rankings.
See the actual-data handoff below; this is not a synthetic demonstration.

**Latest owner decision:** the April 2011 empirical start is acceptable; discuss
the 2008 financial crisis qualitatively, outside measured results. M6 analysis
implementation can proceed. M5 is accepted with limitations, and the latest
owner instruction authorises the **38 main candidates as proposed research
scope**, with SSAC optional. This is not investment or eToro approval.
[Next handoff prompts](NEXT_HANDOFF_PROMPTS.md).

**Earlier PM verification:** [25 November review](PM_REVIEW_20261125.md).
The earlier 70-test detector acceptance scope passed on rerun; all 90 sealed
artifact hashes still match. Researcher M5 is now accepted with limitations.
Performance implementation exists; PM reran its tests plus detector tests:
48 passed. Its statement that no real performance run existed describes that
earlier checkpoint, superseded by the actual-data delivery below.

**Earlier 23-fund delivery, superseded above:** **107 tests passed in 16.13s**. The sealed
actual run measures **23 USD-quoted fund lines**; **15 non-USD lines are FX
pending**, and 11 unselected index exposures are explicitly unavailable.
Current assessment: **Early recession / stressed**, as of
**2026-11-25T21:21:19.031846+00:00**. Researcher review:
[accepted with limitations, no blocking defect](FINAL_REPORT_RESEARCH_REVIEW.md).
The older synthetic demonstration is retained only as a development fixture.

**Latest performance-universe change / restart handoff:** the owner confirmed a
UK-registered eToro account, wants US-focused research and prefers commodity and
currency indices rather than ETFs. The provisional 50 slots now comprise 39 ETF
slots and 11 index slots. A UCITS candidate screen (38 main candidates + SSAC as an optional benchmark) is saved in
[ETF_CANDIDATES.md](ETF_CANDIDATES.md). The latest instruction permits ingestion
and descriptive analysis of the 38 main candidates; individual investment
approval and UK eToro eligibility remain unverified. The earlier five-year/
underlying-ownership screen is not evidence that every proposed candidate passes.
Indices still require identity and return-definition decisions. The superseded
ETF list was not ingested. See [ETF_SHORTLIST.md](ETF_SHORTLIST.md) for the
owner decisions, provisional allocation and next steps. This supersedes the old
50-ETF performance-universe instructions without changing detector v1.2.

Last updated 25 November 2026. Detailed engineering requirements, the decision log and the blocker list
live in [MARKET_REGIME_IMPLEMENTATION_GUIDE.md](MARKET_REGIME_IMPLEMENTATION_GUIDE.md) (v1.2, approved 25 Nov 2026). M5 verdict and protocol: [LABEL_REVIEW.md](LABEL_REVIEW.md).
Research rationale: [WILLER_RULE_CATALOG.md](WILLER_RULE_CATALOG.md), drawn from *Trading Global Macro Markets*.
Neither this review nor the guide independently verified every book quotation or empirical claim.

## Agreed scope

| Item | Decision |
|---|---|
| Question | Which assets do well in which market regime? Replace the VIX/VIX3M-only, S&P-centric regime |
| Axes | Three: growth, inflation, stress |
| States | Five: Goldilocks, Overheating, Stagflation, Early recession, Late recession. Stress is an overlay flag on top, not a sixth state |
| Inputs | Market prices and rates only: SPX and Nasdaq, cyclicals/defensives, copper/gold, 5Y breakeven, Brent, VIX, 10y yield vol, Baa spread. Original 2Y/10Y yields, `2s10s = 10Y - 2Y` and USD (`DX-Y.NYB`, alternative `DTWEXBGS`, chosen by pre-set data checks) are context columns, not label inputs unless a separately approved spec revision says so (owner decision U1 approved) |
| Output | Accepted M5 diagnostics, separate current as-of snapshot, actual one-page ETF comparison and Top/Bottom research candidates; unavailable FX/index exposures disclosed |
| Sample | **Actual valid labels: 2011-04-07 through 2026-11-24**, 3,912 sessions. Genuine Brent archive availability, not breakeven observation history, sets the start. No 2000-02 or 2008 labels |
| Method | Rule-based detector first; the book's 7-variable clustering is a later second pass |
| Use | Descriptive conditional returns. Not a trading strategy |

The existing `research/pairs_regime/` notebook is a separate pairs-trading study. `research/vix_regime/` supplies
the layout and timing conventions, not the model.

## Status

| Workstream | Status |
|---|---|
| Qualitative research and rule catalog | Complete. Chapter 7 read only in part; 3 of about 318 figures viewed |
| Executable specification | **Frozen v1.2 / semantics 1.2-S1.** [spec.py](../research/market_regime/spec.py), [specification artifact](../research/market_regime/specifications/1.2-S1/spec.json), [research coordination record](../research/market_regime/research_semantics.json). Owner parameters unchanged |
| Dependency audit | **Complete.** [Original read-only report](../research/market_regime/audits/20261125T153936Z/AUDIT_V1.txt) remains a historical snapshot; the detector/context inputs missing then have since been ingested |
| Ingestion (M1) | **Complete, serial central writers.** Original [B1/B2/B3 closure evidence](../research/market_regime/acquisition/20261125T160709Z/DEPENDENCY_CLOSURE.txt), plus [actual acquisition outcomes](../research/market_regime/actual_acquisition/20261125T205820Z/ingestion_outcomes.json): 38 candidate and 13 detector/bill/benchmark tasks successful, followed by Silver and coverage/quality reports |
| Detector implementation (M3/M4) | **Complete.** [data.py](../research/market_regime/data.py), pure [marketregime.py](../research/market_regime/marketregime.py), [run.py](../research/market_regime/run.py) and CLI. Features are native-observation/vintage-aware; states tick on XNYS sessions |
| Detector tests | **70 passed in 8.27s** across detector, adapters, reference/Bronze and Silver tests. [Saved output](../research/market_regime/acquisition/20261125T160709Z/acceptance_tests.txt); also frozen inside the run |
| Diagnostic outputs / label review (M5) | **ACCEPTED WITH LIMITATIONS** (researcher, 25 Nov 2026; [verdict and reasons](LABEL_REVIEW.md#6-researcher-m5-verdict-accepted-with-limitations)). Reviewed before any performance was viewed; no label or parameter changed. Immutable run [20261125T165047Z-d6d97513](../research/market_regime/runs/20261125T165047Z-d6d97513/REVIEW_HANDOFF.txt), with snapshots, features, scores, labels, overlays, context, plots, occupancy, transitions, durations and provenance |
| Performance pipeline (M6) | **Implemented on actual data.** Frozen v1.3+M1; USD/local cash, native timing, bootstrap, circularity and unchanged metrics. 135-test suite passed; subsequent monthly metadata fix passed 6 focused tests |
| Empirical performance (M7) | **PARTIAL 35/38 delivered and sealed**, 43 separate price-only rows. [PDF](../research/market_regime/actual_runs/20261125T231059Z-6fbd7372/report.pdf), [metrics](../research/market_regime/actual_runs/20261125T231059Z-6fbd7372/metrics.csv), [identities](../research/market_regime/actual_runs/20261125T231059Z-6fbd7372/identities.csv). Proposed research only |

## Open items

- **Detector owner decisions:** U1-U3 and RC1/RC3/RC8 approved; no remaining detector choice was silently substituted. Research coordination agreed native-vintage initialization, null/calendar treatment, staleness and G63 identities before labels.
- **Label gate:** closed. M5 accepted with limitations L1-L8 ([LABEL_REVIEW.md](LABEL_REVIEW.md) section 6): short in-sample window without 2008 (owner accepted the April 2011 start), 20 post-start undefined sessions that fragment episodes, reconstructed non-PIT history, relative (not CPI-level) inflation naming, chatter near thresholds, 8-16% sensitivity to threshold moves, and four sub-minimum cells. The older absence-of-evidence ledger there is historical.
- **Prior FX decision superseded by the owner:** own-line-currency excess is authorised under v1.3, with no FX conversion. Twelve new lines are verified; EQQQ/SEML/EEXF remain withheld for identity verification. The owner authorised partial 35 delivery; no additional owner decision blocks it.
- **Other limitations, not silently approved:** funded commodity/currency return definitions and investment/eToro eligibility remain unverified. Actual eToro prices are separately shown, not ranked. The measured-35 common window begins in 2024 and has insufficient cells; no missing holding was silently removed to improve it. Monthly integration is complete; unattended scheduling remains unconfigured.
- **Coverage limitations:** Brent's genuine archive prevents pre-April-2011 labels; 20 further sessions are undefined after the initial archive gap. Broad USD is unavailable before its genuine 2019 archive floor; HY OAS begins only in November 2023. No synthetic earlier releases or proxy replacements were introduced.
- **Risks:** reconstructed, non-PIT market history; provider-restated adjusted fund prices; futures roll gaps; conservative unexplained nulls; no ISM/Citi; realised vol for MOVE/OVX; short, in-sample design. Own-life histories differ and the Top-5 cutoff has a thin margin. No out-of-sample allocation strategy, costs, weights or investment suitability is established.

## Next

1. M5 reviewed and recorded: accepted with limitations (see Status).
2. Any detector/model correction requires an approved versioned revision and a new immutable run, never editing these labels; the verdict then lapses for the changed run.
3. Review the partial-35 actual PDF and limitations. Resolve the three withheld identities independently; funded index comparisons would require their own approved conventions. Do not alter sealed runs or tune detector thresholds against returns.
4. Monthly integration is now complete via `./monthly-report`; see the operational handoff above. No unattended scheduler is activated.

## Historical 23-USD one-page handoff - superseded by the partial-35 handoff above

Saved in the shared `main` worktree, not an alternate branch or worktree:

```text
/Users/yaosun/Desktop/Master Folder/Startup Ideas/Trading Macro Market
HEAD: 7e0f57054d00a18de6448cb39027ae6bca3fc108
actual run: research/market_regime/actual_runs/20261125T213359Z-93fc198f/
fixed delivery: research/market_regime/final_report/report_final.pdf
archived report: report.pdf inside the actual run
```

The fixed-name delivery PDF is byte-identical to the sealed archived report.
Supporting files remain in the immutable actual run linked below; the archive
was not moved or modified.

The **one-page A2 landscape PDF** was rendered and visually checked, including
the complete page and enlarged timeline/comparison/ranking panels. All 38 simple
exposure names remain on the page; 23 actual USD lines have measured cells and
15 explicitly show FX pending. No synthetic funds, proxy-history splicing or
invented index returns enter the final report. The HTML companion is an actual
rendered webpage, with a PDF embed and supporting table. Researcher review was
bounded to the page/summary, not a separate audit of every metric.

| Evidence | Relative to the actual run |
|---|---|
| Primary PDF and rendered HTML companion | `report.pdf`, `index.html` |
| Sharpe/Sortino, distributions, alpha availability, bootstrap intervals, counts and flags | `metrics.csv`, `metrics_lag1.csv` |
| Legal identity, ticker, ISIN, trading line, source/listing boundaries and caveats | `identities.csv`, `identity_review.json`, `source_metadata.json` |
| Native return/label/risk-free clocks, rejected intervals and episode drawdowns | `intervals.csv`, `coverage.csv`, `episode_drawdowns.csv`, plus `_lag1` counterparts |
| Own-life/common-window, calm/stressed and source-family sensitivities | `metrics*.csv`, `windows*.csv`, `ranking_own_life_stressed.csv`, `ranking_common_window_all.csv`, `circularity_record.json` |
| Fixed disjoint candidate lists, minimum-sample rule and tie-break | `rankings.csv`, `top_candidates.csv`, `bottom_candidates.csv`, `ranking_config.json` |
| Separate current assessment, freshness, prior state, original clocks and exclusions | `live_snapshot/summary.json`, `assessment.parquet`, `inputs.parquet`, `input_exclusions.parquet`, `prior_scores.parquet` inside `live_snapshot/` |
| Frozen actual fund/benchmark/bill/calendar inputs and accepted labels | `inputs/` |
| Central configuration, acquisition/quality evidence and real corporate actions | `central_configuration/`, `central_reports/`, `ingestion_outcomes.json`, `corporate_actions_audit.json` |
| Actual source/code/spec hashes, replay checks and read-only seal | `manifest.json`, `SEALED.json`, `primary_replay_verification.json`, `current_replay_verification.json`, `code/` |
| Current tests and genuine visual/research review | `acceptance_tests.txt`, `visual_review.json`, `visuals/`, `researcher_review.md` |
| Explicit unavailable indices and unresolved FX proposal | `unavailable_indices.csv`, `remaining_decisions.json` |

**Current assessment:** Early recession / stressed at
`2026-11-25T21:21:19.031846+00:00`; persisted state started `2026-11-19`.
G=-0.63, native 63-update G mean=0.09, I=-0.80, S=2.21; consumed observation
dates span `2026-11-17` to `2026-11-24`. This is a separately computed,
report-time assessment, not the historical 24 November label renamed current,
nor a before-open trading signal.

For **historical ingestion-only data**, availability is reconstructed using
the frozen source rule alone, retaining original source/ingestion timestamps
and `pit_reliable=False`; taking `max(ingestion, rule)` would wrongly block
historical labels. For the **live snapshot**, original first-seen ingestion,
genuine/rule availability and final-bar verification must all precede the
cutoff. Revisions first seen later are excluded before latest-version selection.
Genuine PIT releases are never moved earlier. Persistence initialization is
explicitly the accepted reconstructed/non-PIT history; unknown future monitoring
gaps reset state rather than pretending uninterrupted live observations.

The central acquisition at
`research/market_regime/actual_acquisition/20261125T205820Z/` completed 38/38
candidate tasks (281,308 new rows), 13/13 detector/bill/benchmark refresh tasks
(13 new rows), and a selected Silver rebuild of 85 series/388,185 rows, all
writers serial. These are batch figures, not a replacement for the earlier
whole-database totals. Coverage/quality reports and archived dividend audits
are retained. Verified listing starts exclude pre-listing vendor history;
SEMI is never extended before 2024-01-08, and R2US starts no earlier than
2014-07-02. Fund adjusted history embeds actual distributions without adding
them twice. London SPY alpha lacks exact UTC endpoints and is unavailable,
not shifted or interpolated.

**Validation:** 107 passed in 16.13s across actual-report/live/ranking,
performance, detector and central adapter/Bronze/Silver tests, with pandas
FutureWarnings treated as errors. Both execution-lag analyses were independently
replayed from saved actual inputs with 2,000 bootstrap draws: base metrics
byte-identical. The live state was replayed exactly during sealing. All 211
actual artifacts and the original 90 detector/67 synthetic artifacts verified;
the latter are preserved, not reused as empirical funds.

```text
actual manifest SHA-256:
f89e4758e10309dad25f24a183b6034111cc430af087e92934a5e000070c4879
primary PDF SHA-256:
2870a1450b75bf171232356005a3da5f7a73cebd2edf1e5733308a89b857b0a6
accepted detector manifest SHA-256 (unchanged):
69933d42eb7dcba3382bdddcf96174786be4a0ffd78c2392866347d9ca55d9d7
```

Verify the final run without downloads or database writes:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. python3 -m research.market_regime.actual_finalize \
  --seal research/market_regime/actual_runs/20261125T213359Z-93fc198f
```

An already sealed path is hash-verified, never overwritten. Exact replay uses
the saved inputs and code, not today's revised database. The complete producer
is `actual_acquisition.py` -> `actual_run.py` -> `actual_finalize.py`, with
`live_snapshot.py`, `ranking.py` and `one_page.py`. No commit was created.

## Current engineering handoff - 25 November 2026, M5 evidence delivered

Everything is saved in the shared workspace, **not an alternate worktree**:

```text
/Users/yaosun/Desktop/Master Folder/Startup Ideas/Trading Macro Market
branch: main
HEAD: 7e0f57054d00a18de6448cb39027ae6bca3fc108
run: research/market_regime/runs/20261125T165047Z-d6d97513/
```

No commit was created. Code, evidence and this handoff are shared-worktree changes;
unrelated existing work was not reverted. The run is sealed/read-only and contains
the exact uncommitted code and document snapshots used to produce it.

| Evidence | Saved path, relative to the run |
|---|---|
| Start/end, counts, timing checks, limitations, identities | `summary.json`, `REVIEW_HANDOFF.txt` |
| Frozen version/configuration and executable source | `specification/spec.json`, `specification/spec.py`, `code/` |
| Original/effective timestamps, PIT flags and reconstruction assumptions | `inputs.parquet`, `input_exclusions.parquet`, `bar_finality.parquet` |
| Exact decision schedule and complete calendar used for source-age counting | `xnys_schedule.parquet`, `xnys_age_dates.parquet`, `source_calendars.parquet` |
| Native features and per-session availability/statuses | `features.parquet`, `aligned_features.parquet` |
| Scores, blocks, raw/persisted labels, stress and active-input identities | `labels.csv`, `labels.parquet` |
| Yields, derived curve, USD, CPI-vintage diagnostics, Fed hiking and other context | `daily_panel.csv`, `context.parquet`, `context_details.parquet` |
| Decision/execution/next-return clocks, **no returns calculated** | `label_timing.csv` |
| Label/SPX/axis, context and occupancy/duration plots | `plots/labels_axes.png`, `plots/context.png`, `plots/occupancy_duration.png` |
| Occupancy, raw/persisted transitions, episodes, durations, undefined reasons, first-valid dates | `tables/` |
| Preset dead-band/stress sensitivities, reported without selection | `tables/sensitivity_*.csv` |
| 2008/2020/2022 daily drivers, old-VIX cross-tab and CPI agreement | `tables/case_review.csv`, `tables/old_vix_crosstab.csv`, `tables/cpi_agreement.csv` |
| Acceptance and acquisition evidence frozen into this run | `acceptance_tests.txt`, `acquisition/` |
| Artifact inventory/hashes and final seal | `manifest.json`, `SEALED.json` |

SHA-256 identities:

```text
manifest.json: 69933d42eb7dcba3382bdddcf96174786be4a0ffd78c2392866347d9ca55d9d7
spec.py:       87ff9f0abfa369270589e0cbba37058463cbf93d77ef0108dd5f21fe02f9f008
spec.json:     1e10252751bae811c48f2bd8b4610994286c2fcf1bba3d29eb2b34fedd162060
labels.csv:    d55fd3c62447ddbe1c2b251917f478c80e5bd701dbe20d8c5cb1735e92ed536d
```

The detector was recomputed from identical inputs and produced byte-identical
labels; a separate invocation verified the sealed manifest and all artifact
hashes. An [independent engineering verification](../research/market_regime/reviews/20261125T165047Z-d6d97513/engineering_verification.json)
also replayed the Parquet snapshots in a separate process with byte-identical
labels, truncated all releases after 2020-01-02 without changing earlier
labels/scores, independently recomputed every source clock and confirmed all
accepted Yahoo bars were final. Zero valid labels claim PIT reliability.
This is engineering evidence, not researcher acceptance.

The earlier sealed run `20261125T163658Z-83f79f21` is retained unchanged for
traceability, but is superseded by the run above, which includes the full replay
calendar and a focused context-native missing-window regression fix. Their label
CSV hashes are identical; no parameter or label was tuned.

The saved acceptance command was:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. python3 -m pytest -q -p no:cacheprovider \
  tests/test_market_regime.py tests/test_reference_and_bronze.py \
  tests/test_adapters.py tests/test_silver.py
```

Result: **70 passed in 8.27s**. Covers source timing, future perturbation and
truncation, boundary equalities, native warm-up, minimum-live counts, explicit
missing/stale and ended inputs, five-session persistence/reset, real revisions,
estimate exclusion, archived final-bar confirmation, outlier/adjusted-close
invariance, approved yield-change volatility versus forbidden level/context
features, deterministic serialization and frozen-spec/run tamper checks.

Reproduce a **new** run or verify the existing one:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. python3 -m research.market_regime --end 2026-11-24
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. python3 -m research.market_regime \
  --verify research/market_regime/runs/20261125T165047Z-d6d97513
```

The first command reads the central database and creates a new run directory;
it never overwrites a previous run. For exact original-input replay, use the
sealed input/calendar snapshots and saved package/code identities, not a
subsequently refreshed database.

### Acquisition and quality findings

Full B1/B2/B3 evidence: [DEPENDENCY_CLOSURE.txt](../research/market_regime/acquisition/20261125T160709Z/DEPENDENCY_CLOSURE.txt),
[live source checks](../research/market_regime/acquisition/20261125T160709Z/live_source_verification.csv),
[central coverage/quality](../research/market_regime/acquisition/20261125T160709Z/reports/report.md),
[effective availability](../research/market_regime/acquisition/20261125T160709Z/effective_availability.csv).
All database writers were serial. Latest rebuild
`20261125T162540-26947cce`: **291 central series, 3,360,088 Silver rows**.
The six successful ingestion/refresh batch ids and per-stage outcomes are in the
closure report and JSON files, including the final Yahoo corrective batch.

B1 exposed a genuine central Yahoo parser bug: the current fixed UTC offset
was applied to historical midnight futures/FX bars, shifting summer dates
backwards. The adapter now uses the source IANA timezone; catalog-backed Silver
normalization repairs old rows from their preserved UTC `observation_ts`,
without modifying Bronze dates or original timestamps. Regression tests cover
summer/winter dates and unchanged Bronze lineage. `SOURCE_DATE_NORMALIZED`
is informational. The fixed England/Wales source holiday calendar is also
explicit and hashed before labels.

After correction, DXY still has **36 unexplained XNYS gaps**, so it fails the
predeclared gate. **Broad USD is used as context**; the DXY/broad-USD daily
log-change correlation is **0.73736**, informational only. HG/GC fetched
successfully and remain the approved ratio inputs, with 15/16 unexplained
session gaps disclosed rather than filled.

Brent observations reach back to 1987, but its genuine vintage archive first
becomes usable **2011-04-07**. The first released backfilled curve initializes
native observation-window features then; it does not create earlier labels.
This interpretation was explicitly reconfirmed with the research counterpart
before freezing. NFCI is unavailable before 2011-05-26, broad USD before
2019-02-05, and HY OAS has only 2023-11-27 onward history; these are context,
not substitute label inputs. BAA remains the approved credit member.

The exported 6,765-session grid has **2,853 undefined sessions**: 2,833 before
the Brent archive and 20 afterwards. Post-start gaps and their input identities
are listed in `tables/undefined_periods.csv`; many follow Easter source nulls
not classified as nonpublication by the fixed US_BANK calendar. Those nulls
remain conservatively invalidating under the frozen rule; calendars were not
tuned after looking at labels. In 2020, 252/253 sessions are valid; in 2022,
250/251. 2008 is explicitly uncovered. These engineering checks were subsequently
reviewed in the recorded M5 acceptance with limitations; they did not substitute
for that researcher judgement.

**Historical boundary at this checkpoint:** M5 accepted with limitations;
M6 implementation/synthetic outputs were ready. Superseded by the actual-data
handoff above.

---

## Historical M6 engineering handoff - implemented, synthetic-only

Saved in the same shared workspace and `main` worktree shown above; no commit or
alternate worktree. Detector `spec.py`, `data.py`, `marketregime.py`, `run.py` and
the original diagnostic remain byte-unchanged. The April 2011 empirical start is
accepted; 2008 remains qualitative only.

| Implementation | Saved path |
|---|---|
| Separate configuration and manifest validation | `research/market_regime/performance_spec.py` (`performance-0.1`); `performance_universe.example.json` is deliberately empty/unapproved |
| Read-only central reader, native intervals, FX, distributions, bill and benchmark clocks | `research/market_regime/performance_data.py` |
| Pure metrics, bootstrap, episodes, counts, common window and exclusion reruns | `research/market_regime/analysis.py` |
| Own-life/common-window, all/stressed/calm and base/ex-own bubble panels | `research/market_regime/performance_plot.py` |
| Approval gates, immutable writer and CLI | `research/market_regime/performance_run.py` |
| Offline acceptance fixtures | `tests/test_market_performance.py` |

No current candidate prices were retrieved or ingested for M6. No superseded
ETF list was used. Fixtures generate two dummy fund lines, an ER index, a price
index, FX and a benchmark internally; no empirical observations or accepted
detector labels are used in the demonstration.

### Sealed demonstration and evidence

Historical development run (not the final report):
`research/market_regime/performance_runs/20261125T202014Z-5f887a9b/`.
Status: **SYNTHETIC_ONLY_NOT_EMPIRICAL**, zero real instruments analysed.

| Artifact | Relative to the performance run |
|---|---|
| Readable report and 24 charts | `report.html`, `plots/` |
| Metrics including Sortino, alpha/std, distributions, confidence intervals and eligibility | `metrics.csv`, `tables/metrics.csv`, `tables/metrics.parquet` |
| Per-episode drawdowns and incomplete-coverage flags | `tables/episode_drawdowns.csv` |
| Return/label/FX/rf clocks, rejection reasons and coverage | `tables/intervals.parquet`, `tables/coverage.csv` |
| Actual common windows and native/unique-label annual counts | `tables/windows.csv`, `tables/intervals_per_year.csv` |
| Original fixtures, calendars and full exclusion-label grids | `inputs/`, including `exclusions.json` |
| Frozen performance configuration, universe and exact source | `performance_spec.json`, `universe.json`, `code/`, `methodology_addendum.md` |
| Acceptance output, provenance hashes and seal | `acceptance_tests.txt`, `manifest.json`, `SEALED.json`, `summary.json` |

The default run uses **2,000 XNYS fixture sessions**, 2,000 bootstrap draws,
21-interval mean blocks, seed 1729 and 90% intervals. Both baseline and one-extra-
XNYS-execution-session results are retained, not selected; charts display the
baseline. Funded, futures-ER and non-funded price/spot definitions are separated.
`dataviz` is unavailable; standard matplotlib is the documented fallback.

```text
manifest SHA-256: a4eeb548387195c93f46dc2d053f083403101d165618ac2da53c9ace71757ecd
metrics SHA-256:  17c182a2358646e3486c9d47535d084cb16d922d3399876cd4ee645b53246d32
```

[Saved acceptance output](../research/market_regime/performance_validation/20261125T201519Z/acceptance_tests.txt):
**49 passed in 5.33s**, with pandas FutureWarnings treated as errors. Covers
native US/London/Tokyo ordering, holidays/DST/early closes, future-label shocks,
GBp and independent cashflow scales, inverse/missing/future FX, finality,
distributions, stale bills, funded/ER/spot conventions, OLS/self-benchmark alpha,
episode gaps/endpoints, unique-session guards, fixed bootstrap, circularity,
missing approved lines, approval gating, chart clipping and sealed-run tampering.

[Independent verification](../research/market_regime/performance_validation/20261125T201519Z/engineering_verification_20261125T202014Z-5f887a9b.json)
replays sealed code and input Parquets in a separate process with the full
bootstrap: byte-identical metrics for both lags, correct decision/execution/rf
clocks and sample guards. All 67 performance artifacts and all 90 original
diagnostic artifacts match their manifests. The earlier sealed synthetic run
`20261125T201823Z-3c1c905b` is retained, superseded only for clipped chart-footer
formatting; its metrics are identical.

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. python3 -m pytest -q -p no:cacheprovider \
  -W error::FutureWarning tests/test_market_performance.py tests/test_market_regime.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. python3 -m research.market_regime.performance_run --synthetic
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. python3 -m research.market_regime.performance_run \
  --verify research/market_regime/performance_runs/20261125T202014Z-5f887a9b
```

### Historical coded conventions and approval-gated investment path

A1 is a **research-agreed draft, not owner approval**. It preserves the detector
and extends only measurement. Native interval `(a,b)` holds the latest label
whose XNYS execution close is no later than `a`; later US closes inside that
interval do not invalidate it. Missing native bars invalidate both neighbouring
returns; holidays are not filled. Common windows cannot precede any approved
line's first usable native holding date. The 250-session guard counts **unique
governing XNYS labels**, not duplicated native intervals; three persisted
episodes are also required. Missing observations never create new episodes;
drawdowns include initial wealth and exclude episodes with missing endpoints
or holes, requiring at least 20 observed native intervals.

USD conversion requires explicit quote direction, independent price/cashflow
divisors, same-native-date FX no later than each endpoint and an approved
tolerance/fixing. Funded TR subtracts the prescribed bill once; futures ER
never adds/subtracts cash; spot/price changes have no investable risk ratios.
Non-US SPY alpha is unavailable without exact UTC endpoint prices. Source
timestamps, effective/finality clocks, backfill disclosure and input hashes
are retained. Adjusted prices and reconstructed detector history are not PIT.

For the separately approval-gated investment-universe path, approve the exact universe, verified fund eligibility,
line/FX/return identities, circularity exclusions and native-close mapping.
SEMI's London line must not be extended before 8 January 2024. No missing
approved holding may silently disappear; an all-missing holding disables the
common window. Eventual acquisitions must use the central catalog/adapters,
serial database writers, refreshed final bars, Silver and coverage reports.

**Outstanding method conflict:** the universe proposal C7 would subtract an
index TR's own collateral return, whereas coded A1/guide 9 subtracts the
prescribed USD bill. A versioned approval must pick one before that input can
be used; neither is silently approved. Proposed proxy-direct classifications
map to `direct` plus explicit exclusions only after approval. Index identity,
licensed data access, FX tolerances and per-line mappings remain pending.

The approval-gated `performance_run` entry point requires `--universe APPROVED.json --approvals APPROVALS.json`
and refuses pending/empty manifests before central price reads. The approval
record must contain:

| Record | Required evidence |
|---|---|
| `m5` | Accepted verdict, `approved_by`, `approved_at`, `diagnostic_manifest_sha256`, `evidence_path`, `evidence_sha256`; matching actual review verdict |
| `universe` | `approved: true`, named/dated approval and `universe_sha256` binding the exact manifest bytes |
| `methodology` | `status: approved`, `version: A1`, named/dated non-draft evidence and its hash, `performance_spec_sha256` binding **the Python specification source**, not the configuration JSON |

Approval is not inferred from candidate status or the owner's sample decision.
Direct empirical saves also revalidate the original approval/universe paths;
runtime parameter overrides require a versioned specification change.
The latest owner-authorised proposed-research delivery uses the explicit
`actual_run` path described above, records that narrower authorisation and
does not fabricate these investment/universe approvals.

---

The logs below preserve earlier audit-only checkpoints. Statements that code,
tests or labels were absent describe those earlier inspections and are
superseded by the current status and handoff above.

## PM verification log — 25 November 2026

- **Research handoff verified:** the implementation guide is now approved v1,
  superseding the proposal reviewed earlier. It specifies five states, a stress
  overlay, feature formulas, timing, persistence, the exact 50 ETFs and acceptance
  tests. U1–U3 remain explicitly recorded defaults, not newly confirmed owner decisions.
- **Engineering completion reported by owner; artifacts not located:** this
  checkout contains no `research/market_regime/`, `tests/test_market_regime.py`,
  diagnostic run or engineering handoff report. Git lists only `main` and this
  worktree. Engineering milestones remain unverified until the saved work is
  located; this does not establish that the engineer has not completed it elsewhere.
- **Availability issue for handoff review:** guide section 3.1 takes
  `max(Silver ts, spec rule)` for unreliable history. Silver marks non-PIT
  availability as `ingestion_only`; applying that maximum to historical data
  prevents historical labels before ingestion. The VIX loader instead retains
  original timestamps and explicitly reconstructs historical availability with
  `pit_reliable=False`. Researcher and engineer must reconcile the intended
  reconstruction contract before historical labels can pass acceptance. Do not
  silently replace genuine point-in-time timestamps or claim reconstructed data
  are point-in-time reliable.
- **Next checkpoint:** locate the engineer's handoff, inspect the frozen spec,
  ingestion/coverage evidence and timing implementation, run the detector tests,
  then prepare M5 label review. ETF performance remains after M5 sign-off.

## Engineering handoff correction - 25 November 2026

**Only the dependency audit was completed. No ingestion, detector, detector tests
or diagnostic labels were completed elsewhere.** The original audit was saved
outside the shared repository in the Copilot session folder, which explains why
the PM could not locate it. The engineering completion report in the PM log
above is superseded by this clarification; no missing implementation is claimed.

Shared workspace / sole worktree:

```text
/Users/yaosun/Desktop/Master Folder/Startup Ideas/Trading Macro Market
```

Branch: `main`. HEAD at publication:
`7e0f57054d00a18de6448cb39027ae6bca3fc108`. No new commit, alternate branch
or alternate worktree was created. The published artifacts and this status update
are uncommitted changes in the shared worktree; unrelated existing changes were
left intact.

Exact shared audit directory:

```text
/Users/yaosun/Desktop/Master Folder/Startup Ideas/Trading Macro Market/research/market_regime/audits/20261125T153936Z
```

Original session-only directory (now copied into the workspace):

```text
/Users/yaosun/.copilot/session-state/3c0f6baa-ef05-42aa-9d07-01c671dc605f/files/market-regime-audit-20261125T153936Z
```

| Artifact | Purpose |
|---|---|
| [AUDIT_V1.txt](../research/market_regime/audits/20261125T153936Z/AUDIT_V1.txt) | Current v1 dependency/quality/availability report and remaining work |
| [handoff.json](../research/market_regime/audits/20261125T153936Z/handoff.json) | Saved source/destination paths, branch/HEAD, milestone status, and original artifact SHA-256 identities |
| [publication_checks.json](../research/market_regime/audits/20261125T153936Z/publication_checks.json) | Publication check results, explicitly separate from absent detector/live-provider tests |
| [v1_detector_dependencies.csv](../research/market_regime/audits/20261125T153936Z/v1_detector_dependencies.csv) | Missing/present Tier 1-3 series |
| [candidate_etf_dependencies.csv](../research/market_regime/audits/20261125T153936Z/candidate_etf_dependencies.csv) | All 50 candidate ETFs, stored history and catalog fields |
| [coverage_non_estimated.csv](../research/market_regime/audits/20261125T153936Z/coverage_non_estimated.csv) | Latest coverage excluding stored estimates; `coverage.csv` is the central report including estimates |
| [availability.csv](../research/market_regime/audits/20261125T153936Z/availability.csv) | Observed Silver availability bases, reliability flags and date ranges |
| [recent_market_bar_finality.csv](../research/market_regime/audits/20261125T153936Z/recent_market_bar_finality.csv) | November 23 bars fetched before that session's close |
| [latest_quality_flags.csv](../research/market_regime/audits/20261125T153936Z/latest_quality_flags.csv) | Latest non-estimated row quality flags |
| [latest_ingestion_tasks.csv](../research/market_regime/audits/20261125T153936Z/latest_ingestion_tasks.csv) | Existing database provenance inspected by the audit, not new ingestion outcomes |

The directory also contains session-gap, stored-estimate and historical-ingestion
reports. `AUDIT.txt`, `candidate_detector_dependencies.csv` and
`audit_metadata.json` preserve the superseded v0 snapshot; use the v1-named
report/inventory/metadata for the current handoff. Source hashes describe the
documents at audit time, not subsequent PM edits or this publication.

**Results:** 17 original artifacts copied byte-for-byte with SHA-256 equality
verified; inventory checks confirmed 50 ETFs (11 present, 39 missing), five
missing Tier 1 and four missing Tier 2 inputs. The database audit found no
pending Bronze-to-Silver rows. Offline Yahoo request construction/parsing was
checked, but live Yahoo/FRED history checks were not run. No detector unit test
suite exists or was run, so there is no timing/invariance/persistence acceptance
result and no diagnostic run to approve.

## Historical availability correction - implemented in v1.2 / 1.2-S1

The audit found that all VIX historical rows have Silver availability
`2026-11-23 15:45:42` with `pit_reliable=False`. For `ingestion_only` rows,
`max(ingestion timestamp, historical rule)` would therefore block historical
labels. It is not a valid historical reconstruction.

The market-regime loader now implements the correction in
`research/market_regime/data.py::prepare_versions`. It preserves the original
Silver availability fields, `ingested_at`, source date and Bronze identity
beside effective clocks. This is separate from the central correction to
misdated Yahoo source sessions described above.

The following guide v1.2 contract is implemented and tested:

| Source timing | Effective `usable_ts` |
|---|---|
| Genuine PIT timestamp (`pit_reliable=True`) | `max(original_availability_ts, spec_rule_ts)`. Never move an actual release/vintage earlier |
| Ingestion-only history, with explicitly enabled reconstruction and an approved source rule | `spec_rule_ts`, **not** its maximum with ingestion time. Keep original timestamps separately and mark the result reconstructed and not PIT-reliable |
| No approved reconstruction rule / reconstruction disabled | Do not backdate the row. Fail clearly or mark the input unavailable under the frozen missing-data policy |

Preserve `original_availability_ts`, `original_availability_basis`,
`original_pit_reliable`, `ingested_at`, `observation_date` and `bronze_id`.
Export the separate effective `usable_ts`, `reconstructed=True`,
`pit_reliable=False`, a `reconstructed_<rule_id>` basis, the applied assumption
and specification version for reconstructed rows. Do not change original
Silver records to make historical queries appear PIT-reliable.

The applied source rules are those listed in guide section 3.2:
Yahoo closes at next midnight ET; daily rates/breakevens/credit/targets at
18:00 ET on the next XNYS session; Brent with its explicit seven-calendar-day
lag. Weekly/context rules must also be explicit. Only consume observations
with effective `usable_ts` strictly before the session open. Keep v1's separate
pairing of `L(t)` with the return of session `t+1`.

Reconstruction is permission to study restated market history with a disclosed
assumption, **not** permission to backdate CPI estimates or later macro revisions.
Preserve and select actual release vintages by availability; do not load only
latest revised CPI and shift it. Stored estimates must remain explicitly
identified and unavailable before their actual creation. Bars fetched before
their own final close need a central refresh or rejection, not a reconstructed
timestamp that makes an unfinished value look final.

Date-only genuine vintages use the next ET midnight after their recorded
release date conservatively; real published release clocks are never advanced.
All stored estimates are excluded in this diagnostic. The acceptance output
and sealed run above demonstrate the implemented timing and provenance;
reconstructed history is still explicitly **not PIT-reliable**.

## PM handoff verification — 25 November 2026

Read `AUDIT_V1.txt` and `handoff.json` in the published audit directory and
independently rechecked all 17 original artifact SHA-256 hashes: all match.
The engineering milestone completed is the dependency audit only. The earlier
artifact-location uncertainty is resolved. M1–M5 remain pending; a label-review
request can be prepared now but cannot be executed without diagnostic labels.

Next handoff: researcher reconciles guide section 3.1 with the reconstruction
contract and clarifies zero-variance handling, reset after undefined periods,
source-observation versus carried-session feature windows, and sample-end rules.
Engineer then performs live B1/B2 checks, central ingestion and final-bar refresh,
implements the frozen detector, passes its acceptance tests and supplies the M5
diagnostic run. No ETF performance gate has been passed.

Owner presentation preferences recorded: retain original 2Y/10Y yields and derive
2s10s; prefer an available USD strength index with a documented broad-dollar
alternative. These preferences do not supply a new classification rule. Requested
ETF visual: readable ticker/name rows, regime columns, positive green/negative red
performance colours and dot size showing within-regime return volatility. Exact
colour metric, dot-area scaling and own-life/common-window sampling must remain
explicit in the analysis specification rather than inferred from the visual.

## Latest PM review — guide v1.2 and M5 protocol

Research/specification progress verified on disk: owner decisions U1–U3 are
recorded as approved, the historical reconstruction contract is adopted, and
zero-variance handling, state reset, source-observation windows, sample end,
bar finality, outlier handling and close-versus-adjusted-close semantics are
specified. The bubble-heatmap encoding is also specified. M0 is complete at the
prose-specification level; the engineer still needs the executable frozen spec.

`docs/LABEL_REVIEW.md` now provides a review protocol and evidence checklist;
its verdict remains **AWAITING EVIDENCE**, not acceptance. Files currently under
`research/market_regime/` are audit artifacts only. No detector code, detector
test file or diagnostic run was found in this review. Live B1/B2 and implemented
B3 closure evidence remain outstanding.

One review-protocol inconsistency needs correction before M5: LABEL_REVIEW
section 3.1 M8 says labels use no 10Y yield, but guide 4.4 explicitly derives
rates volatility from the 10Y yield as a stress input. The exclusion test must
distinguish forbidden direct yield-level/curve/context features from this
approved derived stress feature; dropping the raw 10Y input cannot be required
to leave labels unchanged.

Next: engineer executes M1 and M3/M4 against v1.2 and delivers the immutable
diagnostic run; researcher then applies M5. M2 ETF ingestion may proceed as
specified, with serial database writes. M6 performance remains gated on M5.

Latest category/list revision: SWDA is developed-market equities (MSCI World);
EIMI is emerging markets; SSAC is an optional combined benchmark outside the main
list. USDV is US dividend growth/income across sectors. The main ETF list now has
38 candidates plus one optional benchmark; do not add a filler to force 50 rows.
ETF ownership eligibility and individual approvals remain pending.
