# M5 label review: market-regime detector

| | |
|---|---|
| **Verdict** | **ACCEPTED WITH LIMITATIONS** (researcher review, 25 Nov 2026; reasons in section 6). Labels may be used for the performance study only under the limitations listed there. No model change is required; none was made |
| Review date | 25 November 2026 |
| Specification supplied | [MARKET_REGIME_IMPLEMENTATION_GUIDE.md](MARKET_REGIME_IMPLEMENTATION_GUIDE.md) **v1.2 (errata 1)**, guide SHA-256 `d32459f76e763c89bf015126caa3797816635e7be464804a29670c6e0fabd61f`; frozen `spec.py` SHA-256 `87ff9f0abfa369270589e0cbba37058463cbf93d77ef0108dd5f21fe02f9f008` |
| Research rationale | [WILLER_RULE_CATALOG.md](WILLER_RULE_CATALOG.md), SHA-256 `c814f08d605eb7cb5f5c9780f2b8f7b72d56dee5ec121f213b97db9e3a9f2aff` |
| Diagnostic run | [20261125T165047Z-d6d97513](../research/market_regime/runs/20261125T165047Z-d6d97513/REVIEW_HANDOFF.txt); manifest SHA-256 `69933d42eb7dcba3382bdddcf96174786be4a0ffd78c2392866347d9ca55d9d7` |
| ETF performance viewed | **No.** None viewed before this verdict; none has been produced |

This document is the review protocol, historical evidence ledger, required corrections and the researcher's verdict (section 6).
Sections 1 and 5 describe the earlier awaiting-evidence state and are historical. The owner accepted the April 2011 start
on 25 Nov 2026; that decision removes the 2008-coverage objection only and was not treated as evidence that any other check passes.

## Engineering submission - 25 November 2026, 16:50 UTC

The shared workspace now contains the executable specification, central ingestion/quality
evidence, detector, acceptance tests and sealed diagnostic run. Exact paths, hashes,
commands and coverage limitations are in [MARKET_REGIME.md](MARKET_REGIME.md#current-engineering-handoff---25-november-2026-m5-evidence-delivered).

- [Run summary](../research/market_regime/runs/20261125T165047Z-d6d97513/summary.json), [label/axis plot](../research/market_regime/runs/20261125T165047Z-d6d97513/plots/labels_axes.png), [occupancy/transition/duration/undefined tables](../research/market_regime/runs/20261125T165047Z-d6d97513/tables/).
- [B1/B2/B3 closure evidence](../research/market_regime/runs/20261125T165047Z-d6d97513/acquisition/DEPENDENCY_CLOSURE.txt) and [70 passing targeted tests](../research/market_regime/runs/20261125T165047Z-d6d97513/acceptance_tests.txt).
- [Independent snapshot replay, future truncation, clock and finality verification](../research/market_regime/reviews/20261125T165047Z-d6d97513/engineering_verification.json).

**Review-critical limitations:** actual labels span **2011-04-07..2026-11-24**
(3,912 valid sessions), not the expected 2005 start. Genuine Brent vintages were
not backdated; 2008 is uncovered. Twenty additional post-start sessions are
undefined under the fixed null/calendar rules, including recurring source-holiday
null patterns. Broad USD is the predeclared coverage-check fallback and is
unavailable before its 2019 genuine archive floor. Reconstructed market history
is explicitly not PIT-reliable. Research-counterpart semantics coordination
preceded labels; **economic-coherence review and the human M5 verdict remain pending**.

The absence-of-artifact observations and open-item tables below describe the
earlier audit/pre-delivery checkpoint. They are retained as history, not a claim
that these artifacts are still absent. The sealed run stores the protocol's
pre-submission snapshot; it has not been edited to include this later handoff.

---

## 1. Evidence check (what exists on disk, 25 Nov 2026)

Checked by listing `research/market_regime/`, `tests/`, `git status` and the branch/worktree list
(single branch `main`, single worktree, HEAD `7e0f570`, all market-regime files uncommitted).

| # | Required evidence | Found | Status |
|---|---|---|---|
| 1 | Frozen specification (`spec.py` plus a versioned, hashed spec artifact) | Only the guide (prose). No `spec.py` | **Missing** |
| 2 | Input coverage and quality report for the detector's inputs | Only `audits/20261125T153936Z/` (read-only audit of what was already in the DB). Five Tier 1 inputs (`^IXIC`, `DCOILBRENTEU`, `BAA10Y`, `HG=F`, `GC=F`) and four Tier 2 inputs (`DX-Y.NYB`, `NFCI`, `BAMLH0A0HYM2`, `DTWEXBGS`) are not in the catalog or DB, so no coverage exists for them | **Partial / missing** |
| 3 | Availability treatment implemented | Not implemented. The audit confirms all Yahoo and daily FRED history is `ingestion_only`, `pit_reliable=false`, with Nov 2026 timestamps. Guide 3.1 contradicts itself on this (RC1) | **Missing, spec defect** |
| 4 | Passing detector tests (`tests/test_market_regime.py`, guide section 10) | File does not exist. `tests/test_vix_regime.py` covers another study. The audit's publication checks are not detector tests | **Missing** |
| 5 | Daily features, scores, labels, overlays and live-input identities | None | **Missing** |
| 6 | Immutable diagnostic run with manifest, hashes, plots, occupancy, transitions, durations | None | **Missing** |
| 7 | B1 live Yahoo symbol check | Offline request construction only (`^IXIC`, `DX-Y.NYB`, `HG=F`, `GC=F` build correctly); no live response | **Open** |
| 8 | B2 live FRED history coverage | None | **Open** |
| 9 | B3 Silver availability flags for the new series | Existing series verified (`ingestion_only`); new series do not exist; reconstruction contract unresolved | **Open** |

Provenance of the audit (handoff.json, publication_checks.json): only the dependency audit was completed;
no ingestion, detector, tests or labels exist elsewhere.

### What the engineer must deliver before M5 can start

1. `research/market_regime/spec.py` implementing guide **v1.2**, and a spec artifact whose SHA-256 appears in the run manifest.
2. Ingestion of Tier 1 and Tier 2 inputs through the central catalog and adapters, `build-silver`, and a coverage and quality report that lists, per input: first/last date, row count, gaps vs XNYS sessions and source holidays, non-positive values, outlier flags, `availability_basis`, `pit_reliable`.
3. A central refresh of recent bars (RC2) so the run's input cutoff is a completed session with final bars.
4. `data.py` implementing the availability contract (RC1) with `original_availability_ts`, `usable_ts`, `reconstructed`, `rule_id` per observation.
5. `marketregime.py` and `tests/test_market_regime.py` with guide section 10 tests 1-8 passing, plus the RC3 and RC4 tests below. Attach the test output.
6. One immutable run directory containing: spec and hash, code version, input snapshot hashes, coverage report, daily panel with features, z-scores, blocks, `G`, `I`, `S`, axis states, `regime_raw`, `regime`, `stressed`, `fed_hiking`, `UNDEFINED` flags and live-input identities, context columns (2Y, 10Y, 2s10s, USD), plots (labels over SPX; `G`, `I`, `S` with thresholds), occupancy, transition, duration and undefined-period tables.
7. The run must contain **no ETF returns or performance figures** (they are produced only after acceptance).

---

## 2. Owner clarifications incorporated (guide v1.1, no detector change)

| Clarification | Where | Effect |
|---|---|---|
| Load original 2Y and 10Y yields; `2s10s = 10Y - 2Y`; context unless a separately approved spec revision gives a classification role | Guide 4.5 | Already in DB (`US.TREASURY.CMT.2Y` from 1976-06-01, `10Y` from 1962-01-02). Derive, never store a new series. Yields and slope stay out of labels |
| USD: prefer a directly available index; verify `DX-Y.NYB`; broad trade-weighted dollar as the documented alternative; USD stays context | Guide 1, 7, 14 (B1) | `DX-Y.NYB` preferred if it passes the pre-set verification list; else `DTWEXBGS`. Choice is made by data checks, never by results. Neither is in the DB yet |
| Bubble heatmap: five regime columns, ticker + readable name rows, zero-centred red to teal-green Sharpe, dot area proportional to annualised within-regime volatility, size legend, counts, dates, grey insufficient cells, own-life and common-window panels | Guide 9.1 | Presentation only. Fixed colour limits +/-2.0, set a priori. `etf_universe.csv` gains a `name` column |

Also corrected in the guide: the Fed target series are already stored (`US.FED_FUNDS.TARGET.UPPER` and `.SINGLE`) and are no longer in the ingestion list.

---

## 3. Review protocol, to be applied when the run exists

Order is fixed. No step looks at ETF performance. A finding changes the **specification** (versioned) and
triggers a new diagnostic run; labels are never edited, and no threshold is moved to produce a nicer chart or a
returns pattern.

### 3.1 Mechanical checks (pass/fail)

| # | Check | Pass criterion |
|---|---|---|
| M1 | Causal availability | For every input and every session, the observation used has effective `usable_ts` strictly before the session open (recomputed independently of the loader). Reconstructed rows are flagged `reconstructed=True`, `pit_reliable=False` with the rule id; genuine PIT rows were never moved earlier |
| M2 | Label-to-return timing | `L(t)` pairs with the return of `t+1`; a one-session shock to any input on `t` changes no label dated `<= t` (future perturbation test, plus a pairing test) |
| M3 | Warm-up | First valid date per block, per axis and for the label equals the date implied by the series start plus lookback plus 504-session z minimum (inflation expected near Oct 2005; the run reports the actual date). No label earlier |
| M4 | Stale inputs | An input older than `max_stale` is dropped, not carried. Brent weekly batches do not falsely trigger staleness. Staleness counts shown per input |
| M5 | Minimum live blocks | Growth 2 of 3, inflation 2 of 2, stress 3 of 4 enforced; below minimum the label is `UNDEFINED`. Undefined count and periods listed with the missing input named |
| M6 | Persistence | A 1-4 session raw change never moves `regime`; 5 does. Stress ON immediate, OFF after 5 sessions at or below 2. State machines reinitialise after `UNDEFINED` (RC3) |
| M7 | Determinism and hashes | Re-running gives a byte-identical label file; manifest hashes match inputs |
| M8 | Forbidden vs approved inputs | **Approved:** realised volatility of daily 10Y yield changes (a stress member). **Forbidden as classification features:** the 2Y or 10Y yield *level*, 2s10s, USD, NFCI, HY OAS, CPI, NBER dates, ETF returns. Checked three ways: (a) dropping every forbidden column leaves labels identical; (b) adding a constant to the 10Y yield level series leaves labels identical (volatility of changes is level-invariant), while a perturbation of its daily changes can change `S`; (c) the stress live-member list names 10Y yield vol and no yield level |
| M9 | Outliers | No filtering by Silver's full-history outlier flags inside the detector (RC4) |

### 3.2 Diagnostic review (judgement, written up with evidence)

1. **Plots:** SPX (log) with regime bands; `G`, `I`, `S` with the +/-0.25 and `S = 2` lines; context panel with 2s10s, 10Y and USD. Recession dates shaded as **retrospective context only**.
2. **Tables:** occupancy by regime and by stressed flag; transition matrix (raw and persisted); duration distribution (median, min, max); number of episodes; undefined periods; flips suppressed by persistence.
3. **Case reviews, where coverage permits:** 2008 (Sep-Dec stress, spring oil rally), 2020 (Feb-Apr crash, summer recovery), 2022 (inflation and tightening). For each, state what the detector said, which inputs drove it, and whether the time-ordering of axes is plausible. Include a data-coverage note (for example, the 2000-02 episode is outside the sample).
4. **Economic coherence questions** (hypotheses written before the run, not acceptance targets): Is stress ON in the weeks of the largest equity drawdowns? Does inflation `high` track oil and breakeven moves rather than noise? Do early-recession days precede late-recession days within recessionary episodes rather than alternate? Does the regime flicker near trend? Compare with the old VIX/VIX3M regime by cross-tab, not as a target.
5. **Book expectations** (catalog D2: early recession worst for equities, late best) are noted as hypotheses for M6. They are **not** checked at M5 and no label is adjusted toward them.
6. **Limitations to state:** about 21-year sample, 2000-02 uncovered, no ISM/Citi inputs, realised vol for MOVE/OVX, reconstructed (not PIT) market history, restated Yahoo adjusted prices, in-sample composition.

### 3.3 Verdict rules

| Verdict | Condition |
|---|---|
| **Accepted** | Section 1 evidence complete; all 3.1 checks pass; diagnostics show no unexplained behaviour |
| **Accepted with limitations** | Checks pass; diagnostics show limitations that are documented and do not undermine ETF analysis (listed with their effect on M6) |
| **Changes required** | Any 3.1 check fails, or a diagnostic shows a defect (for example, label flicker, a dead axis, an input driving a state through a data error). The review names the failed check, the evidence and the specification clause to revise |

ETF analysis (M6) starts only after Accepted or Accepted with limitations.

---

## 4. Required corrections found now (before any run)

**Status 25 Nov 2026: owner approved RC1, RC3 and RC8 and U1-U3; they are written into guide v1.2 (sections 3, 4.1, 11, 12).
RC2, RC4-RC6 are specified there too. All remain to be implemented and tested by the engineer; none is verified yet.**
**RC8 (new):** detector features use `close` (not dividend-adjusted), returns use `adj_close`, so Yahoo's dividend restatement
cannot change old features.


| # | Correction | Why | Needed by | Who |
|---|---|---|---|---|
| **RC1** | **Availability contract (guide 3.1) is self-contradictory for history.** `usable_ts = max(Silver ts, spec rule)` blocks every historical label, because all Yahoo/FRED history has Nov 2026 `ingestion_only` timestamps. Recommend adopting the contract proposed in MARKET_REGIME.md: (a) genuine PIT row: `max(original ts, rule ts)`; (b) ingestion-only row with an approved rule: `rule ts` (not the maximum), keep original fields, mark `reconstructed=True`, `pit_reliable=False`, basis `reconstructed_<rule_id>`; (c) no approved rule: do not backdate, mark unavailable. Alternative: keep strict availability and accept no historical study | Without it no label before Nov 2026 exists | Spec freeze (v1.2) | Owner approves; engineer implements |
| **RC2** | **Unfinished bars.** Nov 23 closes for SPY, IEF, XAR, XLP, XLV, XLY, XOP, VIX and VIX3M were fetched about 15:45 UTC, before the 21:00 UTC close, yet are marked ok. Refresh centrally and set the run cutoff to a completed session | An unfinished bar made to look final is a data-integrity defect | M1 | Engineer |
| **RC3** | **Semantics missing from the guide**, to freeze in `spec.py`. Recommended defaults: (a) zero standard deviation makes the feature not live (never divide by zero or emit 0); (b) after `UNDEFINED`, axis states, persistence counters and stress state reinitialise by the initial-state rules; (c) rolling windows (21-day vol, trends) count **original source observations**, not as-of carried session values, so Brent weekly batches do not create fake zero-change days; (d) section 3.4 says the sample ends at the earliest end of any required input, but min-live tolerates missing blocks. Replace with: sample ends at the last session on which every axis meets its minimum | Otherwise two engineers produce different labels | Spec freeze | Owner/researcher |
| **RC4** | Silver outlier flags use full stored history, not a causal window. The detector must not filter on them; z-clipping at +/-4 is the only outlier control. Add a test | Filtering would breach future-data invariance | M4 | Engineer |
| **RC5** | CPI: stored estimates (Oct 2025) must stay identified and unusable before creation; use vintages by availability, not latest-plus-shift. CPI is diagnostic only, so this cannot affect labels, but the diagnostic agreement column must obey it | Avoid look-ahead in the CPI agreement diagnostic | M5 | Engineer |
| **RC6** | Tier 2 fallback wording in guide 3.2 ("Silver `availability_ts`; if not `pit_reliable`, obs + 1 week/1 business day") must be aligned with RC1 so context series follow the same reconstruction rule | Consistency | v1.2 | Researcher |
| **RC7** | Fed target series are already stored under `US.FED_FUNDS.TARGET.*`; guide ingestion list corrected in v1.1 | Avoid duplicate ingestion | Done | PM |

RC1, RC3 and RC8 changed timing and state semantics, hence v1.2; the diagnostic run must cite that version and the `spec.py` hash.

---

## 5. B1-B3 closure evidence (all open)

An engineering check closes only with a saved output in the run directory or the coverage report. Assumptions
and offline request construction do not count.

| Blocker | Evidence required to close |
|---|---|
| **B1: Yahoo symbols** | For each of `^IXIC`, `DX-Y.NYB`, `HG=F`, `GC=F`: a live fetch and a successful central ingestion; first and last date, row count, non-positive values, missing XNYS sessions beyond source holidays, whether the latest bar is final, and how daily timestamps map to exchange sessions (futures and FX are not on the XNYS clock). For `DX-Y.NYB`, the verification list in guide 7 and the daily-log-change correlation with `DTWEXBGS`. Outcome recorded as `DX-Y.NYB` used, or `DTWEXBGS` used, with the reason. If `=F` fails: copper/gold falls back to CPER/GLD (live only from about 2013) and the block is marked as such |
| **B2: FRED coverage** | For `DCOILBRENTEU`, `BAA10Y`, `NFCI`, `DTWEXBGS` (and optionally `BAMLH0A0HYM2`, `WRESBAL`): ingestion outcome, first and last date, row count, gaps, vintage vs current-only fallback. For `BAMLH0A0HYM2`: the actual history length against the 2003 test in U2. If `BAA10Y` or Brent is short or missing, the spec revision and its effect on sample start are written up before any run |
| **B3: Silver flags** | After `build-silver`, a table per new series of `availability_basis`, `pit_reliable`, `dq_status`, flag counts; proof that the RC1 contract is applied on top without editing Silver records; the effective `usable_ts` for a sample of rows per source rule (Yahoo midnight, 18:00 next session, Brent +7 days) |

---

## 5a. Review log

**25 Nov 2026, update 1 (preparation).**

- **M8 / test 15 corrected** in this document and in the guide (errata 1, wording only, model unchanged): 10Y yield *volatility* is an approved stress member; yield levels, 2s10s, USD, NFCI, HY OAS, CPI, NBER dates and ETF returns are forbidden as classification features. The check now has three parts (section 3.1, M8).
- **New artifacts observed**, `research/market_regime/acquisition/20261125T160709Z/`: `b1_first_ixic.json`, `b1_remaining.json`, `refresh_bars.json`, `yahoo_outcomes.json`. They report batch ids, task counts and new-row totals only:

  | Stage | Batch | Tasks ok / total | New rows |
  |---|---|---|---|
  | b1_first_ixic | `20261125T160903-824b6e22` | 1 / 1 | 14,070 |
  | b1_remaining | `20261125T160905-ef48ef33` | 3 / 3 | 30,658 |
  | refresh_bars | `20261125T160909-4f9d25df` | 11 / 11 | 39,374 |

  The catalog (`config/catalog.yaml`) now has entries for `IXIC`, `DX-Y.NYB`, `HG=F`, `GC=F`, Brent, `BAA10Y`, `NFCI` and `DTWEXBGS`.
- **What these do not show:** which symbols were in each batch, first/last dates, per-series row counts, non-positive values, session gaps, final-bar status, `DX-Y.NYB` vs `DTWEXBGS` verification, FRED ingestion, Silver flags, or any reconstruction. B1 is therefore **not closed** (the batches ran without errors, but the required per-symbol evidence is absent); B2 and B3 have **no evidence**.
- **Database not inspected.** At review time another process (PID 77716, started about a minute earlier) held the DuckDB write lock, so my read-only check could not open it. I did not interrupt it. I will not rely on database state until the lock is released and the engineer's report exists.
- **Still absent:** `spec.py`, `data.py`, `marketregime.py`, `tests/test_market_regime.py`, daily labels, any diagnostic run or manifest.

Verdict unchanged: **AWAITING EVIDENCE.**

---

## 6. Researcher M5 verdict: Accepted with limitations

Reviewer: researcher role. Run `20261125T165047Z-d6d97513`, specification v1.2 (errata 1), semantics `1.2-S1`,
`spec.py` SHA-256 `87ff9f0a...f008`, manifest SHA-256 `69933d42...55d9d7`, labels SHA-256 `d55fd3c6...2ed536d`.
Labels were reviewed before any ETF performance was opened; the run contains none. No label or parameter was changed.

### 6.1 Evidence I checked myself (on the sealed run)

| Check (section 3.1) | What I did | Result |
|---|---|---|
| Integrity | Recomputed SHA-256 of all 90 manifest artifacts and the manifest | 90 of 90 match, none missing |
| Detector tests | Ran `tests/test_market_regime.py` | 24 passed (includes the yield-level invariance test of corrected M8, future perturbation, dwell, reset, equality boundaries, minimum-live) |
| M2 timing | Compared `label_timing.csv` with the sealed XNYS schedule for all 6,765 dates | Decision time = US open; execution = close of `t`; return window = close `t` to close of the next XNYS session (early closes included); all end times strictly later than start |
| M1 availability | Checked all 3,912 labels: `input_usable_cutoff` is before the decision open (minimum 9.5 hours before); every label carries `contains_reconstructed_inputs=True` and `pit_reliable=False`. I did not recompute source clocks from raw rows; I rely on the engineering verification (independent recomputation of source clocks, final bars, zero stored estimates used) and on the PM's byte-for-byte replay | Pass, with the PIT limitation below |
| M3 warm-up | First live dates by feature (`first_valid.csv`): breakeven 2005-10-25; Brent features 2011-04-07; first label 2011-04-07. The label start is set by the first genuine Brent archive release, not by the guide's expected 2005 date | Consistent with semantics 1.2-S1; owner accepted the start |
| M5 minimum live | Minimum live blocks across valid labels: growth 2, inflation 2, stress members 3; no `reduced` labels | Pass |
| Aggregation | Recomputed `S` (maximum of live member z-scores), `I`, `g_equity`, `G` from the exported member columns; checked clipping at +/-4 | 0 mismatches |
| M6 states and persistence | Reimplemented the Schmitt dead-band (+/-0.25), the five-state map including `G` vs its 63-session mean, the 5-session dwell and the stress ON/OFF rule, with reset after every undefined run (19 segments) | 0 mismatches in growth state, inflation state, `regime`, `stressed`; 0 mismatches in `regime_raw` |
| M8 forbidden inputs | `labels.csv` carries no yield-level, curve, USD, NFCI, HY OAS or CPI columns; the 10Y yield enters only as realised volatility (`s_rates`) | Pass (yield-level invariance by the passing test) |
| Undefined sessions | 2,833 before the first label; 20 after it (list in 6.3) | Explained, see limitation L2 |

### 6.2 Chronology and drivers

Regime names describe market-implied direction relative to each series' own history; they are not official recession
declarations or CPI-level statements. NBER dates are used here as retrospective context only.

**2020** (252 of 253 sessions labelled): the sequence is plausible and ordered correctly in time.
- January: `OVERHEATING` with small positive scores (`G` 0.37, `I` 0.38); 3 February to 18 February `STAGFLATION` and then `GOLDILOCKS` as the dead-band and 5-session rule held states near zero.
- **Stress turns ON on 25 February** (`S` mean 5.5 over the following months), before the regime moved. The regime became `EARLY_RECESSION` on 2 March and stayed so to 23 April (37 sessions; `G` -2.14, `I` -2.95, `S` 5.7). Equities had peaked on 19 February, so the five-session rule delays the regime label by about one to two weeks relative to the stress flag. That is the cost of persistence, not a defect.
- 24 April to 13 May `LATE_RECESSION` (growth recovering through its 3-month mean), then `GOLDILOCKS` (stress ends 4 June), then from 29 July `OVERHEATING` to year-end (`G` 0.93, `I` 0.93).
- Driver of the second half of 2020: inflation `high` came from oil and breakevens rebounding from their lows. Headline CPI in October 2020 was about 1.4%. This is a reflation impulse, not high inflation (see L4).

**2022** (250 of 251 labelled):
- 3 January to 21 July: `STAGFLATION` throughout (`G` -0.4 to -2.0 as equities, cyclicals and copper/gold fell; `I` +0.3 to +1.2 as oil and breakevens rose). Stress ON for most of 14 February to 21 July (S about 2 to 3), with several short interruptions.
- 22 July onward `LATE_RECESSION` then from 30 September `EARLY_RECESSION`: the inflation axis flips negative (`I` -0.4 to -1.5) as Brent and breakevens fell from their peaks, while growth stays below zero. Headline CPI was about 8.5% in mid-2022. The label says "market-implied inflation impulse fading", not "inflation low".
- December: `LATE_RECESSION` (15 to 21 December, 5 sessions) then `EARLY_RECESSION` (from 22 December): the early/late split flips on a small move around the 63-session mean, which shows its noise level.
- Stress toggled 15 times in 2022 (85 times in the whole sample, 43 stress episodes; stressed share 25%).

**2008 (qualitative context only; not measured, not validated).** The detector has no five-state labels before 7 April 2011 because the
Brent archive starts then, and nothing here backfills them. For context, from this run's own stored inputs (SPX, VIX, Fed target)
and the retrospective NBER monthly flag: the S&P 500 closed at its pre-crisis peak of 1,565.15 on 9 October 2007 and its trough of 676.53
on 9 March 2009; it fell from 1,251.70 to 1,192.70 on 12 to 15 September 2008 (Lehman filing on 15 September); the VIX closed at its
high of 80.86 on 20 November 2008; the Fed funds target was 1.00% on 15 December 2008 before moving to a 0 to 0.25% range;
the NBER monthly recession flag is 1 from January 2008 to June 2009. External event context (Lehman, TARP, the Fed's December 2008 action)
should be sourced to NBER, the Federal Reserve and Cboe publications before it is quoted. Do not use this paragraph as evidence of detector performance.

### 6.3 Missing sessions, episode counts and sensitivities

- **Undefined after the start (20 sessions):** 2011-04-26, 2012-11-01, 2012-12-20, 2012-12-26, 2013-03-26, 2013-03-27, 2013-04-02, 2013-12-16, 2014-04-22, 2016-03-29, 2017-04-18, 2018-04-03, 2018-12-07, 2019-01-07, 2019-01-08, 2019-04-23, 2020-04-14, 2022-04-19, 2024-04-02, 2025-04-22. Two causes, read from the exported feature status: (a) breakeven, 10Y-yield vol and Baa spread are all explicitly missing on the same day (13 dates: 11 are the Tuesday after Easter Monday, the other two are 2012-11-01, after the Hurricane Sandy closure, and 2018-12-07, after the 5 December 2018 day of mourning); (b) Brent (oil trend and oil vol) is explicitly missing on 7 dates (December 2012, March 2013, December 2013, January 2019). In every case the label is correctly `UNDEFINED`, nothing was filled, and no label was tuned to them. Exact upstream reasons for the null dates were not investigated.
- **Episodes** (valid, contiguous runs): Early recession 25 (13 at least 20 sessions), Goldilocks 22 (19), Late recession 19 (6), Overheating 27 (19), Stagflation 27 (14). Seven runs are shorter than 5 sessions; all seven touch an undefined session or the end of the sample (for example 2018-04-02, a single session before the 3 April undefined day). They are truncations by the undefined reset, not violations of the 5-session rule.
- **Minimum-cell implication (guide 9: 250 sessions and 3 episodes):** pass: Early recession (calm 346, stressed 286), Goldilocks calm (953), Overheating calm (1,060), Stagflation (calm 348, stressed 291). **Fail:** Goldilocks stressed (165), Late recession calm (210) and stressed (125), Overheating stressed (128). Late recession passes only as an all-days column (335 sessions).
- **Persistence effect:** the dwell rule suppresses about a third of raw changes (the engineer reports 201 raw and 138 persisted; I count 170 and 106 between consecutive valid sessions).
- **Sensitivities (not selected, not robustness evidence):** dead-band 0.15 changes 393 regime sessions (10.0% of 3,912), 0.35 changes 318 (8.1%); stress threshold 1.5 changes 477 stress flags (12.2%), 3.0 changes 609 (15.6%). Roughly one session in ten sits close enough to a threshold to change class with a +/-0.1 band move.
- **Diagnostics (not targets):** agreement of the `I` state with CPI above thresholds is 48% (core above 2.5%) and 54% (headline above 3%): close to chance. Transitions are sensible: no direct `OVERHEATING` to either recession state; `EARLY` to `LATE` 15 times and `LATE` to `GOLDILOCKS` 13 times.

### 6.4 Limitations

| # | Limitation | Consequence |
|---|---|---|
| L1 | Sample is 7 Apr 2011 to 24 Nov 2026 (3,912 sessions). No 2008 measurement; one full inflation cycle (2021-23), COVID and 2011/2015/2018 episodes. In-sample design | Findings describe this period only. Do not claim crisis validation |
| L2 | 20 source-null sessions after the start fragment episodes; 7 runs under 5 sessions | Per-episode drawdown and episode counts depend on how undefined days are treated. M6 must define episode handling before results (for example, never bridge) and say so. No change to labels |
| L3 | Market history is reconstructed, not point-in-time reliable (all 3,912 labels). Brent's pre-2011 history is known only from its 2011 release | Disclose in every output; do not call the study point-in-time |
| L4 | Axes are relative to each series' own expanding history, so `OVERHEATING`/`STAGFLATION` do not mean high CPI. Example: `I` is high in October 2020 (CPI 1.4%) and only modestly positive in mid-2022 (CPI about 8.5%); CPI agreement is near chance | Read names as market-implied direction vs trend. Put a note on the heatmap. Do not interpret stagflation columns as the 1970s |
| L5 | Early/late recession split and the stress flag chatter near their thresholds (stress toggled 85 times; 15 in 2022) | Several recession episodes are short (Late recession median 14 sessions; 13 of 19 at least 10). Thin cells are greyed by rule |
| L6 | About 8 to 16% of sessions change class under the reported sensitivities | Report the sensitivity next to the heatmap; no selected alternative |
| L7 | Realised volatility replaces MOVE/OVX; copper/gold futures have roll gaps; Yahoo close is split-restated; DXY failed its predeclared check so context USD is the broad index | Disclosed in the run; USD is context only |
| L8 | Four cells fail the minimum-cell rule (6.3) | They will print grey. Late recession is only reliable as an all-days column |

### 6.5 Why this verdict

- **Not "Accepted":** the limitations above are material (short sample without 2008, relative naming, thin cells, reconstructed availability) and must travel with the results.
- **Not "Changes required":** every mechanical check I could reproduce passed, the labels follow the written specification exactly, timing is conservative and implementable, the chronology in the two crisis years is coherent in order and cause, and none of the limitations requires a model change to be handled. They are analysis and disclosure items.
- Any change to the detector requires a new versioned specification and a new sealed run. The performance study (M6) may start once the owner approves the universe; it must cite this run id, this verdict and the limitations above.

---

## 7. Gate status after this verdict

- **M5:** accepted with limitations (section 6), for run `20261125T165047Z-d6d97513`.
- **M6 / performance:** requires the owner's final universe approval as well; individual ETF and index approvals are pending ([PERFORMANCE_UNIVERSE_ADDENDUM.md](PERFORMANCE_UNIVERSE_ADDENDUM.md)). No performance has been produced.
- Any detector change: new versioned specification and new sealed run; this verdict then lapses for that run.
