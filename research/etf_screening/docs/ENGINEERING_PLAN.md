# ETF universe screening engineering plan

Date: 1 December 2026. Recipient: Claude implementation agent. Status: engineering handoff; methodology calibration and research review pending.

## Intended result

Build a reproducible ETF screening study on MacroDB that produces a report explaining a broad selected ETF universe, with a complete scorecard and evidence trail for every selected ETF. This universe is a catalogue of vehicles eligible for consideration by a future rolling allocation process. Selection does not determine portfolio weights, timing, capital deployment or suitability for a particular investor.

The governing source is [ETF screening](ETF%20screening), preserved unchanged. This plan applies the owner's newer scope instruction over investor-specific provisions in that source. No investment mandate, capital amount, risk target, emergency reserve, platform restriction, account type, withdrawal plan or tax residence is implemented at this stage. Do not infer a mandate from earlier market-regime or eToro work.

The engineering work ends with a candidate report and review package. A selected ETF means it passes this study's vehicle-quality screen; `approved_research` is a separate human-reviewed publication status. Neither is authorization to trade.

## 1 Scope translation

Implement an explicit, versioned `research_universe_v1` screening profile with a rule applicability register. Preserve original rule IDs and record whether each is applied, adapted or deferred, with reason and source section. This profile is a screening specification, not an investment mandate.

| Source provisions | Treatment in this study |
| --- | --- |
| A, I: objectives, capital, reserve, minimum positions, portfolio capacity | Deferred entirely; never use these to reject candidates or limit universe size |
| C1, G HX-01/02/03/04: investor access, UK disclosures, reporting-fund status and account eligibility | Retain factual legal structure and access evidence where available; investor-dependent tests explicitly deferred, never labelled passed |
| UCITS and GBP preferences | Descriptive fields and optional views; no automatic global quality advantage or default exclusion of other ETF jurisdictions |
| No leveraged/inverse or path-dependent products | Apply as a product-screen rule for this initial universe; no automatic exception. Record as a screen design choice, not a claim about investor risk tolerance |
| C, D, E, F, G: transparency, issuer, structure, viability, exposure integrity | Apply objective vehicle-quality rules; replace mandate consistency with consistency against the published segment specification |
| HX-15 and M6: tradability at investor size | Apply observable liquidity and primary/underlying-market evidence; defer size-specific capacity acceptance until an order size exists |
| E: Fit against intended exposure | Apply against a neutral segment definition, declared before metrics/rankings; no portfolio role, allocation cap or investor preference |
| M: score architecture | Implement provisionally with calibration, conflict resolution and sensitivity evidence below |
| J, K: monitoring and annual review | Retain evidence refresh and re-screening; no orders, rebalance engine or automatic switching |

Final status must say `selected_for_research_universe`, with investor suitability and order-size capacity `not_assessed`. Deferred investor gates do not cause permanent Watchlist status for all funds, and do not silently become Pass. The report explains precisely which eligibility scope was tested.

Default product scope: globally listed index-tracking ETFs across broad and narrow equity, style/factor, sector, government bond, inflation-linked, corporate credit and money-market segments. Discover without a fixed number of slots. Classify active ETFs separately as deferred under this methodology. Identify ETCs, ETNs, commodity/currency debt instruments and non-fund ETPs accurately; place them in a separate scope register rather than mislabelling them ETFs or substituting sector equities. Extensions need their own approved profile. Reference indices may define exposure but are not selected ETF holdings.

## 2 Existing assets and reuse decisions

Inspected before proposing implementation: `research/studies.yaml`, `research/components.yaml`, `research/releases/README.md`, market-regime release manifests and reporting documentation, the three research templates, `config/catalog.yaml`, `config/providers.yaml`, MacroDB schema/provider/research/CLI code, shared research library, provenance and reporting modules, ETF candidate documents and identity inventory.

| Existing asset | Reuse or extension |
| --- | --- |
| `src/macrodb/` ingestion, HTTP, archive, registry, Bronze/Silver, read APIs | Own all collection, normalization and data persistence; no study-local downloader |
| `src/macrodb/research.py`, `catalog-report`, `assess-data` | Existing read-only scalar inventory/gap checks; extend visibility to structured ETF datasets without pretending scalar coverage proves completeness |
| `ref_instrument`, identifier attributes, calendars, provenance tables | Reuse IDs and source lineage; add explicit fund/share-class/listing relationships and temporal evidence contracts |
| `docs/ETF_CANDIDATE_INVENTORY.json`, `docs/ETF_CANDIDATES.md` | Seed identities and exposure tags only; verify against current evidence; not exhaustive or already approved |
| `docs/ETF_SHORTLIST.md` | Historical context only; do not import eToro, five-year minimum, 50-slot or capital constraints |
| `src/research_library/`, component registry | Resolve exact versions and register new reusable ETF metrics/gates/scoring contracts |
| `signal_backtest.provenance.FrozenRun`, frame hashes | Reuse freeze/hash primitives; extend manifest coverage to actual ETF source files and transitive code because existing code identity focuses on signal-backtest sources |
| `src/research_reporting/`, `yao_a4_report@1.0.0`, theme and local fonts | Reuse report rendering and styling, not historical ETF analytics or conclusions |
| `research/templates/`, study/release index | Record plan, gaps, validation and promotion; preserve all existing records |

No existing registered component supplies the ETF identity hierarchy, evidence-based structural ratings, matching NAV/benchmark tracking or screening score engine. These are justified additions; momentum rules, VIX signals and Treasury proxy returns are not substitutes. Do not copy code out of frozen releases or edit pinned monthly/regime code.

### Inventory performed

`planning/catalog_snapshot_20261201.csv` was generated with the existing read-only command against local MacroDB. A concrete probe finds `UCITS_ETF01.close` and `.adj_close` for CSPX.L, with 4,091 stored observations from 15 September 2010 to 25 November 2026, marked non-PIT. This is listing-price evidence, not NAV total-return evidence.

`planning/data_requirements.yaml` and `gap_assessment_20261201.json` record a deliberately small scalar probe, including explicit unregistered NAV/benchmark placeholders. They are not a complete universe input manifest. The implementation must enumerate real IDs after identity discovery. Structured-data gaps require the separate evidence inventory below. No data was fetched for this handoff. Coverage endpoints do not establish calendar completeness, freshness at publication or historical information availability.

## 3 Architecture and module ownership

```text
Source registry and verified product discovery
    -> MacroDB raw archive and ingestion provenance
    -> append-only scalar observations and structured evidence versions
    -> deterministic normalized ETF identity and evidence views
    -> read-only as-of study snapshot and input manifest
    -> segment Fit and hard gates
    -> metrics and human evidence ratings
    -> segment-relative scorecards and selection sensitivity
    -> candidate universe report and review package
    -> human promotion review and immutable release
```

Proposed implementation paths, not existing commands or components:

- `src/macrodb/etf/`: structured ingestion/import, temporal identity links, evidence and as-of reads; schema migrations under the central MacroDB package.
- `src/research_library/etf/`: reusable benchmark alignment, tracking, liquidity, gates and score calculations; pure functions with no HTTP or database writes.
- `research/etf_screening/`: importable runner, validation and report orchestration (Python package, no spaces in the path).
- `research/etf_screening/docs/`: source document, this plan, study specification and review documents, nested inside the package folder. Runners accept its path explicitly.
- `config/etf_screening/`: versioned segment definitions, screening profile, metric conventions, rating anchors, calibration choices and freshness policy. Provider and dataset registration remains in the central provider/catalog files.
- Unique candidate runs under `data/research/etf_screening/<run-id>/`; reviewed releases only under `research/releases/etf_screening/<version>/`.

The existing scalar adapter contract should remain compatible. Holdings and documents do not fit `RawObs` cleanly; add a central structured-data importer/adapter contract using the same raw archive and provenance principles. Do not force every holding or document into a fabricated scalar series. Use additive, explicit migrations with rollback/recovery notes; existing databases need migration, not just new `CREATE TABLE` statements.

## 4 Data contracts

Design typed central tables and normalized views for the following logical records. Final SQL names can follow repository conventions; semantics are required.

| Record | Required key and content |
| --- | --- |
| Issuer | Stable issuer ID; legal entities, governance, operations and segment capability evidence |
| Fund | Stable fund/subfund ID; issuer, objective, structure, domicile, benchmark relationship, replication, actual fund AUM |
| Share class | ISIN and fund relationship; inception, accumulation/distribution, hedging, class currency, OCF; retain class AUM separately |
| Listing | Exchange MIC, ticker and validity period, share class, quotation currency/unit, trading hours and calendars; handle GBp versus GBP explicitly |
| Segment and benchmark | Economic exposure specification, comparable peer rules, benchmark variants, tax basis, currency, hedging, methodology versions and material changes |
| Holdings snapshot | Fund/class scope, date, constituent identity and weights, cash/derivatives, country/sector, bond risk characteristics and weight coverage |
| Evidence version | Entity, field, value/unit, source response/document hash and page/table locator, source dates, confidence, status and collection time |
| Assessment | Scope, rule/dimension, outcome/rating, rationale, evidence links, reviewer, review date, methodology version and expiry |
| Change and escalation | Event, affected scope, materiality, owner, deadline, resolution evidence, status and re-entry conditions |
| Run and membership | Frozen inputs/config/code IDs; all candidate outcomes, selected membership and the decision explanation |

Every changing record needs observation date, valid-from/to, published/known-at when verified, ingested-at, source version and availability basis. Preserve revisions and ticker/benchmark transitions. Enforce entity relationships, currency/unit validity and uniqueness; issuer, fund and share-class AUM must not be interchanged. Numeric series continue through existing Bronze/Silver with proper canonical fields and units. Documents and structured rows retain raw-response lineage centrally.

Current selection may use current verified evidence plus restated history with disclosure. Historical replay additionally requires evidence knowable at the selection cutoff. Never backdate collection time to observation time or infer historical availability from today's factsheet. As-of queries must filter knowledge time and validity time, use deterministic source-priority/conflict handling, and keep rejected conflicting versions visible.

### Required coverage and acquisition decisions

| Input | Requirement and gap treatment |
| --- | --- |
| Product population | Date-stamped discovery lists from multiple verified issuer/exchange or licensed sources; count discovered, deduplicated, in-scope, assessed and selected by segment; document jurisdictions/issuers not covered |
| NAV and distributions | Exact share-class NAV total-return series, or validated NAV plus distributions with reinvestment convention. Prefer 5 years plus initial observation; 3-year primary, 1-year diagnostic. Do not splice index/proxy history before inception |
| Benchmark | Matched return type, tax treatment, currency, hedge treatment and valuation time over identical windows; licensed access decision required if unavailable |
| OCF and structure | Current source-dated fee, prospectus, annual report, derivatives, swap/collateral and lending evidence where applicable; record historical changes |
| Holdings | Latest sufficiently fresh complete snapshot and available historical snapshots; constituent count, weight sum, missing weights and derivatives treatment checked |
| Liquidity | Timestamped two-sided bid/ask and price, turnover, line/NAV timing, underlying liquidity and AP/market-maker support; target 12 months of representative observations and retained stress episodes where available |
| Viability and issuer | Fund/class AUM scope and history, flows where reliable, closure/merger notices, issuer incidents and governance evidence; distinguish no incident found from verified absence |

Freeze concrete start/end dates, minimum matched observations, acceptable gaps and dataset-specific freshness limits before scoring. Tracking needs the initial NAV/index observation before the return window, cash distributions and methodology-change history. Short history results in explicit limited evidence, not synthetic history. AUM trends need a defined minimum window (proposed 12 monthly observations; provisional). No universal staleness threshold across daily prices and annual audited disclosures.

Assess provider routes first. Existing Yahoo adjusted closes are price diagnostics, not a fallback for NAV; disabled providers remain disabled unless deliberately enabled with a recorded reason. New issuer/index/exchange/licensed routes require coverage, licensing, automation and revision-policy assessment before use. Support controlled offline imports of official exports with hashes, schema validation and documented source dates. Manual ratings use structured evidence imports and named reviewers, not automatic ratings from brand names or free text.

Refresh only identified providers/entities/series. Document initial backfills and full-history-only requests. Missing official benchmark or critical structural evidence blocks approval for the affected candidates; do not replace it silently or download data inside metric functions.

## 5 Segment design and universe breadth

Create exposure specifications before reviewing score outcomes. Initial taxonomy should cover global/developed/emerging and regional equity, size buckets, separate style/factor objectives, sectors/industries, government duration/currency buckets, inflation-linked markets, corporate credit/duration/quality and money market. The segment reference defines an economic exposure, not a required portfolio allocation.

Not every descriptive attribute is a peer partition. Benchmark family, replication label and accumulation/distribution do not automatically split economically equivalent products into tiny groups. Hedging, material factor differences, duration and credit do. Preserve exact benchmark normalization requirements when index families differ. Store classification tags separately from peer-equivalence rules.

Do not pick only one ETF per segment, force a target count, or eliminate overlap across distinct segments. Every candidate meeting gates, evidence requirements and calibrated quality thresholds can be retained. Identify equivalent alternatives and overlapping exposures so a later allocation study can avoid accidental duplication. Publish gaps where no candidate qualifies. Rank within comparable segments only; no global league table.

Fund-level selection links to qualifying share classes and documented listings. Class-dependent metrics get separate class scorecards; line-dependent liquidity gets a separate line panel. Do not average all listings together or award an issuer duplicate votes because one fund has many lines. Preserve a canonical economic product group and explicit alternative identifiers.

## 6 Metric and score specification

Start from Part M's provisional weights: efficiency 35%, tradability 25%, structure 20%, issuer/governance 20%. All effective parameters and applied rules must be frozen before the selection run. Calibration uses implementation/evidence distributions and robustness, never which ETFs had the best absolute returns or regime performance.

### Tracking and comparability

- TD is annualized NAV total return minus annualized matched benchmark return, computed from the same endpoints and day-count convention. Report units as basis points per year and disclose the sign convention.
- TE is the sample standard deviation of matched periodic simple-return differences times the square root of the configured annualization factor. Test weekly scoring versus daily diagnostics; record holiday, timezone, missing-observation and valuation-time handling. No forward-filled returns or interpolation across mismatches.
- Publish 1/3/5-year windows, matched observation count, coverage ratio, exact dates, benchmark identity and material methodology breaks. Three years is primary; insufficient evidence never creates a fabricated three-year value.
- Distinguish expected tax/lending effects and benchmark mismatch from unexplained positive TD; large unexplained outperformance is an investigation trigger, not an unconditional best score.

### Resolve source inconsistencies explicitly

Part M assigns OCF a separate weight even though TD already includes fees, while Parts B/F/L require one economic consequence to enter once. Implement two explicit calibration variants: source-faithful 50/30/20 TD/TE/OCF, and a proposed 62.5/37.5 TD/TE efficiency score with OCF disclosed as an explanatory diagnostic. Compare results and obtain a recorded methodology choice before final selection. Do not claim the source-faithful variant removes double counting.

Likewise, structural replication ratings must assess controls and appropriateness without scoring realized tracking again; issuer capability uses governance/operations evidence without adding the same fund TD a third time. Lending governance ownership must distinguish issuer-wide controls from fund-level terms. Maintain a variable-to-economic-consequence map and a redundancy review.

### Normalization and missing evidence

- Choose one scoring scale: components and composite 0–100. Map qualitative ratings with `25 * (rating - 1)`; show original 1–5 ratings too. Do not mix raw 1–5 averages with 0–100 components.
- Define percentile algorithm, ties, direction and frozen peer membership. Use source provisional peer minimum 10; for smaller groups use reviewed absolute/qualitative anchors. Without calibrated anchors, retain metrics but mark the score unavailable.
- A percentile winner in a poor peer group is not automatically good. Define minimum absolute quality/evidence floors as well as relative scores.
- Genuine NA removes the item's applicable weight. IE is a missing applicable item and is not removed as if NA, zero-filled or assigned a neutral rating. Keep total-score bounds by assigning missing items 0 and 100 solely for uncertainty bounds; show observed contribution and evidence coverage. Do not publish a definitive composite or select on an incomplete required score. Resolve evidence or explicitly revise the profile before selection.
- Quality and evidence confidence are separate. Define confidence aggregation from source quality, freshness, completeness and reviewer certainty; critical IE/stale evidence blocks selection regardless of score.
- Implement the source's structural applicable-dimension averaging and issuer subweights as configurable contracts. Qualitative anchors and component floors require review before use.

### Tradability without capital assumptions

Use observed median/stressed spread, underlying liquidity and primary-market resilience with the source's provisional 50/30/20 layer weights. Define submetric weights, quote sampling schedule, venues, bad/zero/crossed quote filters, market-hours overlap, sample count and freshness before scoring. EOD OHLCV cannot produce a measured bid/ask spread. Premium/discount must match price/NAV currency, time and units; non-overlapping markets require explicit qualification.

Report trade-capacity diagnostics or scenario curves only if supported, without assuming the owner's trade size. A selected line is screened on observable liquidity quality; it is not certified to support an arbitrary capital amount. Size-dependent HX-15 remains deferred. Insufficient evidence for the applicable liquidity score results in Watchlist.

### Gates and selection policy

Rules return Pass, Fail, Escalate or Deferred with the applicable scope and evidence. Apply definitive hard failures first; missing resolvable critical evidence escalates. Only applied rules enter gate logic. A global profile cannot fail an ETF merely for lacking a UK account check.

Selection requires applied eligibility Pass, segment Fit Pass (or explicitly accepted recorded differences), no applied hard failure, no unresolved material escalation, complete required score/evidence, calibrated composite cutoff and component floors. Candidate cutoffs 60/65/70/75 are calibration experiments, not approved defaults. Never select a fixed top N to fill coverage. Use deterministic ties and record all failed criteria. Selection-policy acceptance and release promotion are separate reviews.

## 7 Final report and scorecard contract

Generate English A4 PDF plus a searchable Markdown companion, machine-readable JSON/CSV scorecards and selected-universe membership. Reuse `yao_a4_report@1.0.0`, register licensed fonts before charts, and follow `docs/THEMED_MARKET_REPORTS.md` and `yao-secret-theme.md`. Keep the report understandable without opening code.

Report structure:

1. Scope, evidence cutoff, screening profile, candidate-source coverage and meaning of selection.
2. Universe map by asset class/segment, including empty segments and alternatives; no allocation weights or capital assumptions.
3. Methodology, gates, chosen weights/floors, calibration, evidence standards and decision counts.
4. Segment comparisons explaining why each selected ETF qualifies and how its alternatives differ.
5. One complete scorecard per selected ETF/share class, with linked trading-line panels.
6. Watchlist/exclusion summary with rule IDs, unresolved evidence and research priorities.
7. Sensitivity, limitations, source/evidence register and monitoring rules.

Each scorecard must include:

| Group | Required content |
| --- | --- |
| Identity | Fund and issuer, ISIN, economic product group, benchmark and segment, legal ETF structure, inception, domicile, class/distribution/hedging and line identifiers/currencies |
| Decision | Applied gate outcomes, selection status, differences/conditions, selection reason, eligible scope, deferred suitability/capacity checks |
| Scores | Four components, raw submetrics/ratings, effective weights, contributions, composite, floors/cutoff and within-segment rank with peer count |
| Tracking/cost | TD and TE windows, observations/coverage, fees, benchmark variant/currency/tax basis and history breaks |
| Liquidity | Line-specific spread and stress spread, quote dates/counts, turnover, premium/discount qualifications, underlying/AP evidence and size-capacity limitation |
| Structure/issuer | Replication, collateral/counterparties, lending, governance ratings and rationale |
| Evidence | Source links and locators, per-field as-of/retrieval dates, NA/IE/stale flags, confidence, reviewer and methodology version |
| Interpretation | Why selected, strengths, weaknesses, comparable alternatives, robustness and what would trigger reassessment |

Display actual scores only from retained input evidence; no illustrative ticker scores may look like real findings. Every displayed numerical cell must tie to a structured output record and evidence lineage. Include the full assessed population so the selected report is auditable.

## 8 Validation and release gates

Focused tests should cover meaningful failure modes:

- Identity: multiple listings/classes, ticker reuse, fund versus class AUM, GBp/GBP, class benchmark/hedging changes and duplicate peer votes.
- Temporal: revised evidence must not enter an earlier as-of snapshot; expired facts and future disclosures are excluded; current restated histories cannot masquerade as PIT.
- Metrics: analytically constructed NAV/distribution/benchmark fixtures, signed TD, TE, annualization, sample counts, FX/hedging mismatch and missing calendars.
- Rules: a cheap/liquid wrong-exposure ETF fails Fit; a high score cannot override a hard failure; investor-dependent Deferred gates do not imply Pass or block a global screen; critical IE blocks selection.
- Scoring: ties/small peers, monotonic direction, rating normalization, weights/NA/IE bounds, floors and complete contribution reconciliation.
- Pipeline: offline acquisition/import fixture -> central normalization -> frozen read-only snapshot -> reproducible scores/report data; idempotent import and revision retention; no network from research.
- Compatibility: existing MacroDB inventory/access/provenance tests and relevant study tests remain intact; no changes to pinned archive hashes.
- Report: selected membership matches scorecards exactly; numerical cells tie out; all pages rendered and checked for layout, font embedding and legibility; no invented scores or hidden missing evidence.

Calibration report must include weight perturbations (source example ±25% relative, renormalized), cutoff/floor sensitivity, peer minimum and definitions, daily/weekly tracking, TD/fee variants, rank correlations and selected-set churn, leave-one-issuer-out and source/evidence sensitivity where practical. Winsorizing before percentile ranking may only alter tail ties, so test its actual effect rather than claiming automatic robustness. Document failures and unstable membership; do not tune thresholds until a preferred ETF wins.

No expected-return, Sharpe-maximization or regime backtest is needed to validate vehicle quality. Current-survivor selection cannot establish historical selection success; historical validation is a later extension requiring failed/merged funds and historical evidence availability.

Freeze run configuration, source document/profile hashes, code and dependency identities, segment/peer membership, component versions, source-response/Bronze/evidence IDs, input-frame hashes and all manual ratings before outcomes. Use `FrozenRun` with supplemental ETF code/evidence manifests. Re-running or rendering from frozen inputs must require no network and reproduce memberships and numerical outputs.

Candidate outputs stay in unique run directories. Promotion uses `research/templates/release_manifest.yaml` and the existing documented named human review; preserve source licensing constraints and durable protected data references rather than copying restricted raw datasets into Git. Only then publish a new immutable release and update the study index. Never overwrite prior releases or self-approve research.

## 9 Implementation sequence and acceptance criteria

| Milestone | Concrete deliverables | Acceptance |
| --- | --- | --- |
| 1 Scope and reuse specification | Study entry/plan, rule applicability register, exposure taxonomy, source inventory and requirements | No implicit investor mandate; inherited restrictions listed explicitly; pre-study inventory retained |
| 2 Central data foundation | Additive identity/evidence schema and migrations, provider/import contracts, scalar/structured catalog and gap visibility | Source lineage, idempotence, temporal queries and old API compatibility demonstrated; no study downloader |
| 3 Representative pilot | At least broad equity, bond, hedged/distributing and sampled/synthetic cases where in scope; multiple equivalent peers and deliberately incomplete candidates | End-to-end real evidence works or precise blocking gaps reported; pilot is not called the broad universe |
| 4 Metrics and calibration | Shared versioned components, tests, score variants, reviewed anchors/floors/cutoff and missing-data policy | Formulas tie out; no double-counting claim without evidence; parameters frozen before selection |
| 5 Broad discovery and screen | Expand verified population beyond old seeds; central targeted collection, frozen evidence and all decisions | Coverage by segment/source disclosed; all selected pass complete applicable gates; no target-count filling |
| 6 Report and review package | PDF/Markdown, full scorecards, machine-readable universe, sensitivity/validation, reproducibility receipt and draft manifest | Every selected ETF explained and scored; report visually verified; no allocations or suitability claims |
| 7 Reviewed publication | Named human review, immutable release, study-index update | Existing promotion criteria met; pending review stays candidate |

Milestones are ordered by dependency; no estimate assumes paid source access. If required data cannot be obtained, finish the engineering and evidence-gap report while withholding affected selection claims. A working demo with placeholder data is not the final deliverable.

## 10 Suggested command contract for Claude

Existing inventory commands are usable now. The runner commands below are proposed interfaces to implement, not currently available:

```bash
PYTHONPATH=src:. python3 -m macrodb.cli catalog-report
PYTHONPATH=src:. python3 -m macrodb.cli assess-data 'research/etf_screening/docs/planning/data_requirements.yaml'

# Proposed read-only research workflow after central data ingestion
PYTHONPATH=src:. python3 -m research.etf_screening.run \
  --spec 'research/etf_screening/docs/study_plan.yaml' \
  --profile config/etf_screening/research_universe_v1.yaml \
  --as-of VERIFIED_UTC_CUTOFF --out data/research/etf_screening/UNIQUE_RUN
PYTHONPATH=src:. python3 -m research.etf_screening.validate --run UNIQUE_RUN
PYTHONPATH=src:. python3 -m research.etf_screening.report --run UNIQUE_RUN
```

Refresh/import is an explicit central data operation, separate from all three research commands. Reports read the sealed run, not mutable current database state. Register implemented shared components only after their code, tests and contracts exist; this handoff does not advertise planned components as working.

## Claude handoff instruction

Implement this plan in milestones, starting by rechecking current repository state and this folder's source/rule applicability. Preserve unrelated work, frozen research and credentials. Treat the owner's no-mandate, capital-independent scope as controlling. Deliver a broad evidence-backed ETF vehicle universe and a complete explanatory scorecard for each selected ETF, with candidate outputs and reproducibility/validation evidence ready for human research review. Do not implement portfolio allocation or live trading, and do not inherit the prior eToro shortlist as the final population.
