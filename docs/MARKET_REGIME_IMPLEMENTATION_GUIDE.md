# Market-regime detector: engineering specification v1.2

**Status: v1.2, approved by the project owner on 25 Nov 2026, including U1-U3 (section 12) and corrections RC1, RC3 and RC8
(section 3). v1.2 changes detector timing and state semantics relative to v1; every diagnostic run must cite v1.2 and
the hash of the frozen `spec.py`. Review protocol and verdict: [LABEL_REVIEW.md](LABEL_REVIEW.md).**
Supersedes the v0 proposal. Research rationale: [WILLER_RULE_CATALOG.md](WILLER_RULE_CATALOG.md) (rule IDs such as G10, S1).
Project status and scope summary: [MARKET_REGIME.md](MARKET_REGIME.md).
Study layout follows `research/vix_regime/`.

### Revision history

| Version | Date | Change | Detector model |
|---|---|---|---|
| v1 | 25 Nov 2026 | Approved specification | Defined |
| v1.1 | 25 Nov 2026 | (a) 2Y and 10Y yields loaded as original series, `2s10s = 10Y - 2Y` derived by us, context only. (b) USD: directly available index `DX-Y.NYB` is the preferred context series, verified under B1; broad trade-weighted dollar `DTWEXBGS` is the documented alternative; USD stays context. (c) ETF results shown as bubble heatmaps (section 9.1). (d) `etf_universe.csv` gains a readable `name` column | Unchanged |
| v1.2 | 25 Nov 2026 | Owner approval of U1-U3. RC1 reconstructed availability for market history (3.1, 3.2). RC2 bar finality (3.4). RC3 semantics: zero variance, reset after `UNDEFINED`, observation-count windows, sample end (3.4, 4.1). RC4 no Silver outlier filtering (3.4). RC5 CPI diagnostics by vintage (4.3). RC6 context-series rule aligned (3.2). RC8 detector features use `close`, performance uses `adj_close` (4.1). Decision log D32-D39 | **Changed**: timing and state semantics |
| v1.2 errata 1 | 25 Nov 2026 | Test 15 wording corrected: 10Y yield volatility is approved; yield levels, curve and USD are not classification features. Wording only; detector model unchanged | Unchanged |

Nothing in this guide is built yet. `spec.py` must implement v1.2 and be hashed in every run. Sample dates marked "expected" are computed from the DB where stated;
the code must report the actual dates.

Conventions: **[BOOK]** = number or rule taken from the book. **[OURS]** = our design choice, made before
looking at any ETF performance, with the rationale in section 11. No parameter may be changed after
seeing heatmap results. Sensitivity runs are reported, never selected from.

---

## 1. Scope

| Item | v1 decision |
|---|---|
| Axes | Three: growth, inflation, stress |
| States | Five growth-inflation states: `GOLDILOCKS`, `OVERHEATING`, `STAGFLATION`, `EARLY_RECESSION`, `LATE_RECESSION` |
| Stress | A binary overlay `stressed`, independent of the five states. Every labelled session carries `(regime, stressed)`. It is not a sixth state |
| Attribute | `fed_hiking` (analysis split for stagflation; not used in labelling) |
| Undefined | `UNDEFINED` when an axis fails its minimum-live-input rule. Excluded from analysis and counted |
| Analysis | Buy-and-hold conditional returns of 50 ETFs by regime and by stress overlay. Descriptive, not a trading strategy |

Role of each input the owner named originally:

| Input | Role in v1 labels |
|---|---|
| Nasdaq | Growth (equity block) |
| TIPS / breakevens | Inflation (5Y breakeven). Real yields are context |
| Oil, copper, gold | Inflation (Brent); growth (copper/gold) |
| High yield | Stress, via `BAA10Y` as the labelling series. HY OAS and HYG are context (see U2) |
| 2s10s curve | **Context column only** (see U1) |
| USD | **Context column only** (see U1). Series: `DX-Y.NYB` if B1 verifies it, otherwise `DTWEXBGS` |

---

## 2. Files

```
research/market_regime/
  spec.py            frozen dataclasses: series ids, windows, thresholds, rules (this guide, in code)
  data.py            load_data(): aligned daily panel + usable_ts per observation
  marketregime.py    features -> axis scores -> labels (pure functions, no I/O)
  analysis.py        regime x ETF metrics
  run.py             study(out, ...): immutable runs/<timestamp>-<id>/
  __main__.py        CLI
  etf_universe.csv   section 8
  market_regime.ipynb
tests/test_market_regime.py
config/catalog.yaml  new instruments
```

`marketregime.py` is a pure function of a panel that already contains only usable data. `spec.py` is
versioned; every run directory stores it plus a hash.

---

## 3. Information availability and timing

### 3.1 Definitions

- `obs_date`: the date an observation describes.
- `usable_ts`: the effective earliest time we may act on an observation, by the contract below (RC1).
  Silver records are never edited; the effective value is derived in `data.py`.
- Session grid: XNYS sessions. Value on session `t` = the last observation with `usable_ts` before the
  open of `t` (as-of join; never backward fill; never use an observation that would not have existed).

**Availability contract (RC1) [OURS]:**

| Row type | Effective `usable_ts` |
|---|---|
| Genuine point-in-time (`pit_reliable=True`, for example an ALFRED vintage or a real release clock) | `max(original_availability_ts, spec rule ts)`. Never earlier than the real release |
| Ingestion-only history (`pit_reliable=False`) of a source with an approved rule in 3.2 | `spec rule ts`, **not** its maximum with the ingestion time. Mark `reconstructed=True`, `pit_reliable=False`, basis `reconstructed_<rule_id>`, spec version |
| Ingestion-only row with no approved rule, or any stored estimate before its real creation time | Not used. The input is unavailable under 3.4. No backdating |

Keep `original_availability_ts`, `original_availability_basis`, `original_pit_reliable`, `ingested_at`, `observation_date`
and `bronze_id` beside the effective fields. Reconstruction is permitted **only** for the market prices and rates listed in 3.2.
It is never permitted for revised macro data (CPI, payrolls, GDP, NFCI): those use actual vintages by availability, or are
unavailable. Reconstructed history is a disclosed assumption, not point-in-time truth; every output says so.

### 3.2 Spec rules for `usable_ts` **[OURS]**

These are the only sources approved for reconstruction.

| Source | Rule | Consequence |
|---|---|---|
| Yahoo daily close (SPX, IXIC, VIX, ETFs, futures) | Next midnight ET after `obs_date` (the VIX template convention) | Label on `t` sees closes through `t-1` |
| Treasury CMT, FRED breakevens/real yields, `BAA10Y`, T-bill, Fed target | 18:00 ET on the next XNYS session after `obs_date` (H.15 is released after the close the next day) | Label on `t` sees these through `t-2` |
| FRED `DCOILBRENTEU` (EIA spot) | `obs_date` + 7 calendar days, rolled to the next midnight | Conservative: the EIA/FRED lag is not recorded in our archive. Revisit if archive timestamps show otherwise |
| HY OAS, `DX-Y.NYB`, `DTWEXBGS` (market series) | Same rule as their source type above (Yahoo midnight; FRED daily 18:00 next session) | Context only; cannot affect labels |
| NFCI, CPI and other revised series | **No reconstruction.** Use ALFRED vintages by availability if stored; otherwise unavailable in history | Context or diagnostic only |

### 3.3 Label-to-return pairing

- Label `L(t)` uses only observations usable before the open of session `t`.
- The label is acted on at the **close of `t`** (conservative one-session execution lag; book P8 says 1-2 days).
- Therefore **the return of session `t+1` (close `t` to close `t+1`) is assigned to `L(t)`.**
  The same rule holds for every metric.
- Robustness run (reported, never selected): one extra session of lag, `ret(t+2)` paired with `L(t)`.
- The overnight gap from close `t-1` to open `t` is never paired with a label that was unknown then.

### 3.4 Missing and stale data **[OURS]**

- A series is **stale** when its last usable observation is more than `max_stale` sessions old:
  5 for market closes and daily rates; 12 for Brent (it arrives in weekly batches).
  A stale series counts as missing; do not carry it further.
- Distinguish **pre-inception NaN** from **gap NaN** in the output (`input_status`).
- A block with no live member is missing. An axis with fewer live blocks than its minimum (section 4) is
  undefined and the session label is `UNDEFINED`. Do not carry the previous label across an undefined session.
- **Sample end (RC3):** the label sample ends at the last session on which every axis meets its minimum live blocks.
  A series that ends early only shortens the sample if its loss drops an axis below its minimum. Report the label end date
  and the input that ended it.
- **Bar finality (RC2):** a market bar is accepted only if it was fetched after its session's close (compare `ingested_at` with
  the XNYS close). Otherwise refresh centrally or reject. The run cutoff is the last completed session whose bars are final.
- **Zero variance (RC3):** if the std of a window is zero (or below 1e-12), the feature is not live. This applies to
  degenerate windows only (constant or stale series); low but non-zero variance, for example a quiet VIX, is information and stays.
- **Reset (RC3):** after an `UNDEFINED` session, axis states, persistence counters and the stress state reinitialise by their
  initial-state rules (5.1, 5.3, 4.4).
- Holidays: FRED/Treasury dates that are not XNYS sessions are absorbed by the as-of join.
- Outliers: z-scores clipped to ±4 before block averaging **[OURS]**. The max-z stress gauge is not clipped.
  Silver's outlier flags use full-history statistics and are **never** used to filter detector inputs (RC4); that would break
  future-data invariance.

---

## 4. Inputs and features

### 4.1 Building blocks

```
trend_p(x, n)  = ln(x / mean(x, n))        price-type series (prices, ratios)
trend_r(x, n)  = x - mean(x, n)            rate-type series (breakeven, in percentage points)
z(f)           = (f - mean(f)) / std(f)    past-only. Window: expanding, minimum 504 sessions,
                                           then rolling 1260 sessions (5 years)  [book: 5y; minimum is OURS]
ret21(x)       = standard deviation of the last 21 daily changes
```

**Windows count original source observations (RC3):** every lookback (MA 200 and 55, `ret21`, `63`, `252`, `504`, `1260`) counts
observations of the underlying series on its own dates (ratios: dates where both legs exist), never session values carried forward
by the as-of join. The as-of join is applied after features are computed. Brent's weekly delivery therefore creates no fake
zero-change days.

**Detector price inputs use `close` (RC8):** `close` is split-adjusted but not dividend-adjusted, so history is not restated at
each dividend. This applies to XLY, XLP and any ETF leg. Indices and futures have one price. `adj_close` is used only for
performance returns (section 9).

`mean` and `std` at time `s` use observations through `s` only, within the window above. Sample std,
ddof = 1. A feature needs its full lookback before it is live; its z-score then needs 504 live feature values.

### 4.2 Growth axis `G` (rules G1, G10, G11, G12)

Three equal-weight blocks **[OURS: block weights]**; block value = mean of its live member z-scores.

| Block | Members (sign +) | Trend window |
|---|---|---|
| `g_equity` | `z(trend_p(SPX, 200))`, `z(trend_p(IXIC, 200))` | 200 **[BOOK]** |
| `g_cycdef` | `z(trend_p(XLY / XLP, 55))` | 55 **[BOOK, G10]** |
| `g_cugold` | `z(trend_p(HG=F / GC=F, 55))` | 55 **[OURS]** (book gives no window) |

`G = mean of live blocks`. **Minimum live blocks: 2 of 3 [OURS]**, so the label survives loss of the
futures block. Labelling uses unadjusted futures only inside ratios (roll gaps give small blips; see risk R4).

Not in `G`: labour data (book P4), ISM and Citi indices (not in DB), credit spreads (stress only, so no
series feeds two axes), the 2s10s curve (sign is ambiguous; see U1).

### 4.3 Inflation axis `I` (rules I1, I3, I4)

Two equal-weight blocks. **Minimum live blocks: 2 of 2 [OURS]**.

| Block | Member (sign +) | Window |
|---|---|---|
| `i_breakeven` | `z(trend_r(US.BREAKEVEN.5Y, 200))` | 200 **[BOOK convention]** |
| `i_oil` | `z(trend_p(DCOILBRENTEU, 200))` | 200 **[BOOK convention]** |

Brent, not WTI: WTI traded at a negative price in April 2020, which breaks logs and returns.
Gaps in Brent (non-trading days) use the last prior observation for the trend, not the return.
5Y5Y forward breakeven, 10Y breakeven and real yields are context columns.

CPI diagnostics (RC5) use actual vintages by availability, never the latest series shifted, and never the stored estimates
(October 2025 is missing officially) before their real creation time. Slow confirmation (diagnostic only): core CPI above 2.5% [BOOK, I5] and headline CPI above 3% [BOOK, I6],
from `availability_ts`. Report agreement with the market-based state; do not use in labels.

### 4.4 Stress gauge `S` (rules S1, S6; S3 as confirmation)

```
S = max over four members of z_252(member)       [BOOK: max of 1-year z-scores; 252 sessions, minimum 252]
```

| Member | Definition | Book analogue |
|---|---|---|
| VIX | `VIX.close` level | equity implied vol |
| Rates vol | `ret21` of daily changes in `US.TREASURY.CMT.10Y` (bp) | MOVE (not in DB; realised, not implied) |
| Oil vol | `ret21` of daily log changes in `DCOILBRENTEU` | OVX (not in DB; realised, not implied) |
| Credit | `BAA10Y` level (Moody's Baa yield minus 10y) | HY spread (see U2) |

**Minimum live members: 3 of 4 [OURS]** (a missing member would otherwise bias the max downward).
Not clipped. Stressed state machine **[BOOK threshold; OURS persistence]**:

```
stressed turns ON  at the first session with S > 2
stressed turns OFF after S <= 2 for 5 consecutive sessions
```

Initial state: `stressed = (S > 2)`. Sensitivity at 1.5 and 3 is reported, not selected.
Confirmation columns (not gates): NFCI in its top quintile (S3, rolling 5y), HY OAS z-score, 2s10s.

### 4.5 Context columns (never in labels)

Yields, the 2s10s slope and USD have no classification role in v1 or v1.1. A role requires a separately approved
specification revision and a new diagnostic run.

Original `US.TREASURY.CMT.2Y` and `US.TREASURY.CMT.10Y` yields, and `2s10s = 10Y - 2Y` (percentage points, derived by us, never loaded as a separate series); 3m10y slope and inversion flag (G5); 10y real yield; 5Y5Y breakeven; DXY trend and level
(`DX-Y.NYB`, 55 and 200-day, X3); NFCI; HY OAS; `fed_hiking`.

`fed_hiking` **[OURS, backward-looking]**: `target(t) - target(t - 63 sessions) >= 0.25` percentage points,
where `target` = `DFEDTARU` from its start (Dec 2008) and `DFEDTAR` before it. The book labels cycles with a
forward quarter; that is look-ahead and is not used.

---

## 5. State machine

All steps are causal.

### 5.1 Axis states (Schmitt trigger) **[OURS]**

```
growth_state    : strong if G > +0.25; weak if G < -0.25; otherwise keep previous
inflation_state : high   if I > +0.25; low  if I < -0.25; otherwise keep previous
first valid session: strong/high if the score >= 0, else weak/low (no dead-band)
```

Rationale: the book says quadrants misclassify near trend (P3). Sensitivity at 0.15 and 0.35 reported only.

### 5.2 Five-state map

| growth_state | inflation_state | `G` vs `mean(G, 63)` | `regime_raw` |
|---|---|---|---|
| strong | low | any | GOLDILOCKS |
| strong | high | any | OVERHEATING |
| weak | high | any | STAGFLATION |
| weak | low | `G < mean(G, 63)` | EARLY_RECESSION |
| weak | low | `G >= mean(G, 63)` | LATE_RECESSION |

`63` sessions = the book's 3-month moving average **[BOOK]**; below its average and below its 3mma = early,
above its 3mma = late.

### 5.3 Persistence **[OURS]**

`regime` equals the previous `regime` unless `regime_raw` has held the same new value for 5 consecutive
sessions. The first valid session takes `regime_raw`. Both `regime_raw` and `regime` are output; analysis uses
`regime`. The dead-band and the 5-session rule are the only smoothing. Do not add more.

---

## 6. Sample and warm-up

Binding constraint: `US.BREAKEVEN.5Y` begins **2003-01-02** (verified in the DB). Its 200-session trend
and a 504-session z-score minimum give **first valid label expected about October 2005**. Growth and
stress are valid much earlier (SPX 1970, IXIC 1971, XLY/XLP Dec 1998, VIX Jan 1990, `BAA10Y` 1986,
Brent May 1987). `mean(G, 63)` is not binding.

| Expectation | Detail |
|---|---|
| Label sample | about 2005-10 to the earliest input end (about 21 years) |
| Episodes covered | 2008, 2011, 2015-16, 2018, 2020, 2022, 2025. **Not covered:** 2000-02 bubble and the 2001 recession |
| Thin regimes | Stagflation and early recession will have few episodes; the minimum-cell rule (section 9) greys them |

The code reports the exact first valid date per axis and per label. If a required series is missing from
the DB, the label sample starts later and this table is revised, not worked around.

Optional extension (separate, not part of M0-M7): a **stress-only** study from 1991 on (VIX, rates vol, Brent
vol and `BAA10Y` are available), for ETFs with enough history. It covers 1998 and 2000-02 without needing
breakevens. Raise it at M8.

---

## 7. Data: what to ingest

Rules: central catalog and adapters only; no external fill. Database writers run serially. After ingestion
run `build-silver` and write a coverage report (first/last date, row count, gaps).

```
PYTHONPATH=src python3 -m macrodb.cli ingest --provider yahoo --full --series <ids>
PYTHONPATH=src python3 -m macrodb.cli ingest --provider fred  --full --series <ids>
PYTHONPATH=src python3 -m macrodb.cli build-silver
```

### Tier 1: required for labels

| Series | Provider id | Used in |
|---|---|---|
| Nasdaq Composite | Yahoo `^IXIC` | `g_equity` |
| Brent spot | FRED `DCOILBRENTEU` | `i_oil`, oil vol |
| Baa minus 10y spread | FRED `BAA10Y` | credit stress |
| Copper future | Yahoo `HG=F` | `g_cugold` (optional: label survives without it) |
| Gold future | Yahoo `GC=F` | `g_cugold` (optional) |
| Fed target (upper) / pre-2008 | **Already in the DB, do not re-ingest:** `US.FED_FUNDS.TARGET.UPPER` (2008-12-16 on) and `US.FED_FUNDS.TARGET.SINGLE` (1994-02-01 to 2008-12-15); current values only, not a publication clock | `fed_hiking` attribute |

Already in the DB and used: `SPX`, `VIX`, `US.TREASURY.CMT.2Y/10Y`, `US.BREAKEVEN.5Y`, `US.TBILL.3M.DISCOUNT`,
SPY, XLY, XLP.

### Tier 2: context and diagnostics

USD strength: Yahoo `DX-Y.NYB` (preferred, a directly quoted index) with FRED `DTWEXBGS` (broad trade-weighted dollar,
2006 start) as the documented alternative. Choose by the pre-set B1 verification below, never by results.
Verification for `DX-Y.NYB`: live fetch succeeds; first date and row count recorded; no non-positive values; no missing XNYS
sessions beyond source holidays; latest bar is final (fetched after the session close); report the correlation of daily log
changes with `DTWEXBGS` over the overlap as information, not a gate. If any check fails, use `DTWEXBGS` and say so in the run
manifest. Other Tier 2: FRED `NFCI`, `BAMLH0A0HYM2` (HY OAS; check history length first, see B2); existing `US.BREAKEVEN.5Y5Y_FWD`, `US.BREAKEVEN.10Y`, `US.TIPS.REAL.CMT.5Y/10Y`, `US.CPI.*`.

### Tier 3: optional

FRED `WRESBAL` (bank reserves, E5).

### Performance assets

The 50 ETFs in section 8 (39 not yet in the DB). Ingest `adj_close` (total-return proxy).

### Not in the DB and not substituted

ISM, Citi CESI/ERI/POLLS, MOVE, OVX, FX implied vol, earnings revisions, SLOOS. Realised vol of the 10y yield
and of Brent stand in for MOVE and OVX **only inside the stress gauge**; realised vol lags implied vol.

---

## 8. ETF universe (exact 50)

Inception months are approximate; the first row Yahoo returns governs and goes in `etf_universe.csv`, which also carries
a readable `name` column (issuer fund name) used in the bubble heatmap row labels.
`Direct` = the ETF tracks a detector input and is re-run with that input removed (section 8.2).
`Indirect` = correlated with an input family; flagged only.

| # | Ticker | Group | Approx. start | Circularity | Dropped input in the ex-own run |
|---|---|---|---|---|---|
| 1 | SPY | US equity | 1993-01 | Direct | SPX in `g_equity` |
| 2 | QQQ | US equity | 1999-03 | Direct | IXIC in `g_equity` |
| 3 | IWM | US equity | 2000-05 | Indirect | |
| 4 | MDY | US equity | 1995-05 | Indirect | |
| 5 | DIA | US equity | 1998-01 | Indirect | |
| 6 | MTUM | Factor | 2013-04 | | |
| 7 | QUAL | Factor | 2013-07 | | |
| 8 | USMV | Factor | 2011-10 | | |
| 9 | VLUE | Factor | 2013-04 | | |
| 10 | XLY | Sector | 1998-12 | Direct | `g_cycdef` block |
| 11 | XLP | Sector | 1998-12 | Direct | `g_cycdef` block |
| 12 | XLE | Sector | 1998-12 | Indirect (oil) | |
| 13 | XLF | Sector | 1998-12 | | |
| 14 | XLV | Sector | 1998-12 | | |
| 15 | XLI | Sector | 1998-12 | | |
| 16 | XLB | Sector | 1998-12 | | |
| 17 | XLK | Sector | 1998-12 | Indirect (Nasdaq) | |
| 18 | XLU | Sector | 1998-12 | | |
| 19 | XOP | Industry | 2006-06 | Indirect (oil) | |
| 20 | XAR | Industry | 2011-09 | | |
| 21 | KRE | Industry | 2006-06 | | |
| 22 | SMH | Industry | 2000-05 | Indirect (Nasdaq) | |
| 23 | GDX | Industry | 2006-05 | Indirect (gold) | |
| 24 | XHB | Industry | 2006-02 | | |
| 25 | EFA | International | 2001-08 | | |
| 26 | EEM | International | 2003-04 | | |
| 27 | EWJ | International | 1996-03 | | |
| 28 | EWG | International | 1996-03 | | |
| 29 | EWU | International | 1996-03 | | |
| 30 | FXI | International | 2004-10 | | |
| 31 | EWZ | International | 2000-07 | | |
| 32 | EWH | International | 1996-03 | | |
| 33 | SHY | Treasury/credit | 2002-07 | Indirect (rates) | |
| 34 | IEF | Treasury/credit | 2002-07 | Direct | 10y rates vol in `S` |
| 35 | TLT | Treasury/credit | 2002-07 | Direct | 10y rates vol in `S` |
| 36 | TIP | Treasury/credit | 2003-12 | Direct | `i_breakeven` block |
| 37 | LQD | Treasury/credit | 2002-07 | Direct | `BAA10Y` in `S` |
| 38 | HYG | Treasury/credit | 2007-04 | Direct | `BAA10Y` in `S` |
| 39 | EMB | Treasury/credit | 2007-12 | Indirect (credit) | |
| 40 | AGG | Treasury/credit | 2003-09 | Indirect (rates) | |
| 41 | MUB | Treasury/credit | 2007-09 | | |
| 42 | GLD | Commodity | 2004-11 | Direct | `g_cugold` block |
| 43 | SLV | Commodity | 2006-04 | Indirect (gold) | |
| 44 | USO | Commodity | 2006-04 | Direct | Brent in `i_oil` and oil vol |
| 45 | DBC | Commodity | 2006-02 | Indirect (oil) | |
| 46 | CPER | Commodity | 2011-11 | Direct | `g_cugold` block |
| 47 | UUP | FX | 2007-02 | None (USD is context only) | |
| 48 | FXE | FX | 2005-12 | | |
| 49 | FXY | FX | 2007-02 | | |
| 50 | VNQ | Real estate | 2004-09 | | |

Already in the DB: SPY, XLY, XLP, XLI, XLV, XLU, XLB, XOP, XAR, IEF, TLT (11). The other 39 are ingested.
Excluded on purpose: crypto ETFs (history too short), XLRE and XLC (post-2015), GOVT (duplicates IEF/TLT).

### 8.1 Samples

- **Own-life** (primary): each ETF over its full life inside the label sample.
- **Common window**: first session on which all 50 ETFs exist (expected about July 2013, set by QUAL) to the
  label end. Reported as a second panel.
- Every heatmap cell prints its sample start date.

### 8.2 Circularity treatment

1. The heatmap marks `Direct` and `Indirect` rows.
2. For each Direct ETF, `marketregime.py` re-labels with `exclude=[...]` (the dropped input in the table)
   and the ETF is re-measured against that labelling. Both versions are shown.
3. If an axis then falls below its minimum live blocks, that cell is `n/a`. Inflation has only two blocks, so
   the `i_breakeven` and `i_oil` exclusions leave one live block; for these two runs only, the minimum is
   relaxed to 1 and the label is marked `reduced`.
4. Indirect ETFs are flagged and not re-run.

Equity ETFs are partly classified by their own trend; the ex-own run reduces but does not remove this. State it.

---

## 9. Performance definitions

All metrics are conditional on the label with the pairing in 3.3. Day-level, descriptive, pandas.

| Item | Definition |
|---|---|
| Return | Daily `adj_close` return |
| Risk-free | `US.TBILL.3M.DISCOUNT` `d` (decimal): money-market yield `y = 365d / (360 - 91d)`; daily rf = `y x days_since_prev_session / 365`; use the value usable at the prior session; carry at most 5 stale sessions, then flag |
| Excess return | Return minus rf |
| Sharpe (primary) | `mean(excess) / std(excess) x sqrt(252)`, sample std, over days in the cell |
| Sortino | `mean(excess) x 252 / (sqrt(mean(min(excess, 0)^2)) x sqrt(252))`, target 0, over all days in the cell |
| alpha/std | Regress cell excess return on SPY excess return: `alpha x 252 / (residual std x sqrt(252))`. n/a for SPY. SPY is the benchmark and also a detector input; flag it |
| Max drawdown | **Per episode.** Episode = maximal run of consecutive sessions with the same `regime` (and the same `stressed` for stress cells). Compute peak-to-trough on that run's cumulative return. Report worst and median over episodes of at least 20 sessions. Never join separate episodes into one curve |
| Sharpe interval | Stationary bootstrap on the cell's days in time order, mean block 21 sessions, 2000 draws, fixed seed, 90% interval. An approximation (days are concatenated); label it so |
| Minimum cell | At least **250 sessions and 3 episodes** (episodes counted after persistence). Below it the cell prints in grey and is excluded from rankings and from the book check |
| Counts | Every cell stores `n_days`, `n_episodes`, `first_date`, `last_date` |

### 9.1 Bubble heatmap **[v1.1 presentation spec]**

One figure per panel, one row per ETF, five regime columns in the order Goldilocks, Overheating, Stagflation,
Early recession, Late recession.

- **Rows:** ticker plus readable name (for example `SPY  SPDR S&P 500`), grouped by `etf_universe.csv` group with group headers; `Direct` and `Indirect` circularity markers beside the ticker.
- **Colour = Sharpe:** diverging red to teal-green, centred on 0 (zero is a neutral colour). Fixed symmetric limits +/-2.0, set a priori and the same on every panel; values beyond are clipped and marked. Use a colour-blind-safe pair and print the Sharpe value in each bubble.
- **Dot area = annualised within-regime volatility** (`std(excess) x sqrt(252)` over the cell's days; the Sharpe denominator). Area, not radius, is proportional to volatility; one scale for the whole figure.
- **Size legend:** at least three reference volatilities (for example 5%, 15%, 30%) drawn at the same scale.
- **Counts and dates:** each cell shows `n_days` and `n_episodes` in small text; a side column shows the ETF's sample start; the footer shows label first and last dates and the specification version and run id.
- **Insufficient sample (section 9 minimum cell):** grey, hollow, no colour fill, still showing counts; excluded from rankings.
- **Panels retained:** own-life and common-window (section 8.1). Stressed-day and calm-day versions (below) use the same encoding.
- Sortino, alpha/std and drawdown are table or heatmap panels without the size encoding.
- Load the `dataviz` skill before writing chart code at M6.

Panels: (A) five regimes, all days; (B) the same five regimes on `stressed` days only, plus an
"all stressed" column; (C) five regimes on calm days only. Panels D-F repeat Sortino, alpha/std and drawdown.
Common-window versions follow.

Book check: SPY, IEF/TLT, HYG, a commodity ETF and EEM Sharpe by regime against catalog D2 (Fig 3.1,
chart-read, about +/-0.1). Report agreement and differences. Do not adjust the detector to match.

---

## 10. Tests and gates

`tests/test_market_regime.py` (all must pass before M5):

1. **Future perturbation:** changing inputs after `T` leaves labels on or before `T` unchanged.
2. **Availability:** an observation is never used before its `usable_ts` (assert per input, including the 7-day Brent rule and the 18:00 rule).
3. **Pairing:** a shock on session `t` cannot change `L(t)` or any label paired with returns of sessions `<= t`.
4. **Boundaries:** scores at exactly `+/-0.25`, `S = 2`, and `G = mean(G, 63)` follow section 5 equalities (`>=` late, `>` stress ON, `<=` stress OFF).
5. **Persistence:** a one-to-four session raw flip does not change `regime`; five does; the stress OFF rule needs five sessions.
6. **Warm-up and minimum live:** no label before the first valid date; an axis below its minimum live blocks gives `UNDEFINED`; a stale input is dropped after `max_stale`.
7. **Exclude:** `exclude=` removes only the named input and relabels deterministically.
8. **Determinism:** same inputs and spec give a byte-identical label file.
9. **Availability contract (RC1):** a reconstructed row never has `usable_ts` before its rule time; a genuine PIT row is never moved earlier; a row with no approved rule is not used; stored estimates are unusable before creation.
10. **Bar finality (RC2):** a bar fetched before its session close is rejected or refreshed.
11. **Zero variance (RC3):** a constant window gives a not-live feature; a low but non-zero variance window stays live.
12. **Reset (RC3):** after an `UNDEFINED` session, states reinitialise by the initial-state rules.
13. **Observation windows (RC3):** a weekly-batched series gives the same features as the same observations delivered daily.
14. **No outlier filtering (RC4)** and **`close` not `adj_close` (RC8):** altering Silver outlier flags or `adj_close` leaves labels unchanged.
15. **Forbidden vs approved inputs:** realised volatility of daily 10Y yield changes is an approved stress member. Dropping the yield *levels*, 2s10s, USD, NFCI, HY OAS, CPI and ETF returns leaves labels identical; adding a constant to the 10Y level series leaves labels identical; perturbing the daily changes of the 10Y yield can change `S`.

Human gate (M5): labels over SPX; state occupancy, transitions, durations; 2008, 2020 and 2022 case reviews;
recession dates (NBER) shown as context only and never used by the detector; cross-tab against the old
VIX/VIX3M regime as a comparison, not a target. The researcher signs off before `analysis.py`.

---

## 11. Decision log

Status key: B = from the book; O = our design; X = engineering constraint; U = owner decision pending
(default applied). All O choices were made before any ETF result existed.

| # | Decision | Status | Rationale |
|---|---|---|---|
| D1 | Three axes; five states | Owner, 25 Nov | Risk focus; book splits recession early/late (P2) |
| D2 | Stress is a flag over the five states, not a sixth state | O | Book's stress clusters overlap growth-inflation states in time; a flag keeps five states interpretable and lets the heatmap show stressed vs calm for every state. Alternative: literal 3-D grid (rejected: 20+ thin cells) |
| D3 | Growth from market prices only | B (P4) | Markets lead data; labour data lag |
| D4 | Growth blocks: equity (SPX, IXIC), cyc/def, copper/gold; equal block weights | O (windows B for 200/55) | Prevents equities from taking three of four equal slots; one series feeds one axis |
| D5 | Credit spread in stress only, not growth | O | Removes v0 double counting |
| D6 | Inflation = 5Y breakeven + Brent | B (I1, I3) | Oil leads CPI; breakevens are the market's expectation. Real yields and 5Y5Y are context |
| D7 | Brent spot, not WTI or `CL=F` | X | WTI negative in Apr 2020; futures have roll gaps and shorter history |
| D8 | Brent usable 7 days after `obs_date` | X/O | EIA/FRED lag is unrecorded; conservative until archive timestamps prove otherwise |
| D9 | CMT, FRED daily rates usable at 18:00 on the next session | O | H.15 is published after the close the next day |
| D10 | Label on `t` is paired with the return of `t+1` | O | Info through `t-1`, act at close `t`; implementable, matches the book's 1-2 day lag |
| D11 | z-score: expanding, minimum 504 sessions, then rolling 1260 | B window, O minimum | Book uses 5y; a 5y minimum would put the first label in 2008 and lose the crisis; 2y is the compromise |
| D12 | z clipped at +/-4 before block averaging; stress max not clipped | O | Outlier control (Apr 2020 oil) without muting the 2-sigma trigger |
| D13 | Trend windows 200 (levels) and 55 (ratios) | B | Catalog section B |
| D14 | Copper/gold window 55 | O | Book gives none; follows the ratio convention |
| D15 | Minimum live blocks: growth 2 of 3, inflation 2 of 2, stress 3 of 4 | O | Growth survives loss of futures; inflation is only meaningful with both; max-z is biased downward when members drop |
| D16 | Schmitt dead-band +/-0.25 on `G` and `I`; initial state by sign | O | Addresses near-trend misclassification (P3); 0.25 set a priori as a quarter of a standardised unit; 0.15/0.35 reported only |
| D17 | Early vs late: `G` vs its 63-session mean | B | Ch3.1 |
| D18 | 5-session persistence on `regime` (not on axis states) | O | One smoothing layer on the label; v0 had two overlapping layers |
| D19 | Stress ON at `S > 2` immediately; OFF after 5 sessions at or below 2 | B threshold, O persistence | Book restores below 2 with no persistence, which chatters. Risk user prefers fast ON, slow OFF |
| D20 | Stress members: VIX, 10y yield realised vol, Brent realised vol, `BAA10Y` | O | MOVE and OVX not in DB; `BAA10Y` has history back to 1986 where HY OAS history is uncertain |
| D21 | USD and 2s10s are context only | O (U1) | Book gives sign-ambiguous roles (USD smirk; curve moves by cycle phase) |
| D22 | `fed_hiking`: 63-session change >= 0.25pp, backward-looking | O | Book's cycle labels use a forward quarter (look-ahead) |
| D23 | CPI thresholds are diagnostics only | B thresholds | Release lags and revisions make them poor daily inputs |
| D24 | ETF detector inputs differ from performance ETFs | O | HYG, UUP, CPER start 2007-2011; indices, futures and FRED series start earlier and cut circularity |
| D25 | Circularity: ex-own re-run for Direct ETFs; flag Indirect | O | Equity ETFs cannot be fully de-circularised; disclosed |
| D26 | Exact 50 ETFs as in section 8 | O (owner approved list intent) | Spread across equity, factor, sector, international, bond, commodity, FX, REIT; each with at least 2013-07 common window |
| D27 | Primary sample: own-life; second panel: common window | O (U3) | Keeps 2008 for old ETFs; the common window gives comparability |
| D28 | Drawdown per episode; minimum cell 250 sessions and 3 episodes | O | Concatenated drawdown is not an implementable strategy; thin cells otherwise print noise |
| D29 | Sharpe interval by stationary bootstrap, mean block 21 | O | Cheap uncertainty for small samples |
| D30 | No parameter selection by ETF performance; sensitivities reported only | Owner | Avoids data snooping in-sample |
| D31 | Rule-based detector first; k-means on seven variables after M7 | B (P3) | Transparent baseline before the book's preferred cluster model |
| D32 | Reconstructed availability allowed for market prices and rates only (RC1) | Owner, 25 Nov | All stored history is stamped with its 2026 ingestion time, so the `max` rule would remove every historical label. Revised macro data never reconstructed |
| D33 | Bars must be fetched after their session close (RC2) | X | Nov 23 bars were fetched before the close but marked ok |
| D34 | Zero-variance windows make a feature not live; low variance stays (RC3) | Owner | Avoids dividing by zero without discarding calm periods |
| D35 | Reset states after `UNDEFINED` (RC3) | O | Stale state must not bridge a gap |
| D36 | Windows count original observations (RC3) | O | Avoids carried-forward values creating fake zero changes |
| D37 | Sample ends when an axis falls below its minimum, not at the earliest input end (RC3) | O | Consistent with minimum-live rules |
| D38 | No filtering on Silver outlier flags (RC4) | X | Flags use full-history statistics |
| D39 | Detector features use `close`; returns use `adj_close` (RC8) | Owner | Dividend restatement would change old prices after the fact |

---

## 12. Owner decisions (U1-U3 approved 25 Nov 2026, as recommended)

**U1. Curve and USD in the labels?**
- Recommended (applied): context columns only. The book gives no unambiguous sign for either: the 2s10s steepens in
  both early cuts (recession) and recoveries, and USD strengthens on risk aversion and on strong US growth.
- Alternative A: add USD trend (negative sign) to the stress members. Cheap, but treats USD strength as stress.
- Alternative B: add a `g_curve` block of the 63-session change in 2s10s with a + sign. Treats re-steepening as improving growth, but steepening also accompanies Fed easing into recessions (bull steepening, R3), so the sign is unreliable.
- Cost of changing: a spec revision and a full re-label.

**U2. Credit series for the stress gauge?**
- Recommended (applied): `BAA10Y`, daily since 1986, not licence-restricted. It is investment grade, not high yield.
- Alternative: `BAMLH0A0HYM2` (true HY OAS) if the coverage check (B2) shows history before 2003; then the gauge is cleaner but the sample may shrink.
- Alternative: HYG/IEF price ratio (2007 start): shortens the sample to 2010.

**U3. Primary heatmap sample?**
- Recommended (applied): own-life per ETF, with the common-window panel beside it.
- Alternative: common window only (about July 2013 to end): cleaner comparison, but drops 2008 and leaves stagflation with essentially 2021-22.

---

## 13. Work plan and gates

| # | Milestone | Owner | Needs | Acceptance |
|---|---|---|---|---|
| M0 | Researcher approves this guide (and U1-U3 or overrides) | Researcher | | Signed version tag |
| M1 | Tier 1 and 2 ingestion + coverage report | Engineer | B1 test | Tasks `ok`; coverage table; first/last dates match section 6 |
| M2 | 39 ETF ingestion; `etf_universe.csv` | Engineer + Researcher | M1 | 50 rows with actual first sessions |
| M3 | `spec.py`, `data.py` with `usable_ts` | Engineer | M1 | Tests 2, 3 on the panel |
| M4 | `marketregime.py`, `exclude=` support | Engineer | M0, M3 | Tests 1-8 pass |
| M5 | **Label review gate** | Researcher | M4 | Sign-off |
| M6 | `analysis.py`, heatmaps, book check | Engineer | M5, M2 | Section 9 outputs |
| M7 | `run.py`, immutable run dir, notebook, findings | Engineer + Researcher | M6 | Limitations written |
| M8 | Retrospective; k-means pass; optional stress-only extension | PM | M7 | One page |

M1 and M2 can start before M0 completes (series list is fixed). Database writers run serially.
Run directory contents: spec and hash, code version, input snapshot hashes, coverage, labels, features,
metrics, counts, charts, findings.

## 14. Blockers and risks

| # | Item | Needed by | Owner |
|---|---|---|---|
| B1 | **Yahoo adapter symbol test**: does `source_series_id` accept `^IXIC`, `DX-Y.NYB`, `HG=F`, `GC=F` (URL encoding)? Ingest one first. Evidence required: live responses, first dates, row counts, and the `DX-Y.NYB` verification list in section 7. If `=F` fails, the copper/gold block comes from ETFs CPER (from about 2011-11) and GLD (2004-11); the label survives (2 of 3 blocks), but the block is live only from about 2013 | M1 | Engineer |
| B2 | **FRED history check** for `BAMLH0A0HYM2` (ICE licence limits) and confirm `BAA10Y`, `DCOILBRENTEU`, `NFCI`, `DTWEXBGS` exist and return the full history (the Fed target series are already stored) | M1 | Engineer |
| B3 | Silver treatment of FRED daily series without vintages (`pit_reliable`, `availability_basis`); confirm the section 3.2 rules are applied on top | M3 | Engineer |
| B4 | Owner decisions U1-U3 or acceptance of defaults | M0 | Project owner |
| R1 | Short sample (about 21 years); stagflation and early recession may be greyed | M6 | Researcher |
| R2 | No ISM or Citi data: our regimes will only partly match the book's; the book check is a hypothesis check, not a replication | M6 | Researcher |
| R3 | In-sample design; thresholds are the book's or fixed a priori, but composition was chosen by reading history | M7 | Researcher |
| R4 | Unadjusted futures: roll gaps affect the copper/gold ratio trend only slightly; never use futures returns | M3 | Engineer |
| R5 | Yahoo restates adjusted prices; keep input hashes so reruns are comparable | M7 | Engineer |
| R6 | Realised vol (rates, oil) stands in for MOVE/OVX and lags implied vol | M5 | Researcher |
