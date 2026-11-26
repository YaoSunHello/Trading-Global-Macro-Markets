# Market-regime performance-methodology addendum A1 (DRAFT, 25 Nov 2026)

Scope: conventions for mixed ETF / index / non-US-listed performance measurement only. It does **not** change detector v1.2,
semantics 1.2-S1, `spec.py` or sealed run `20261125T165047Z-d6d97513`. It cites guide sections 3.3, 8.1-8.2 and 9 as the base
and versions only the additions below. No returns were viewed or calculated and no instrument is approved by this document.

## Status key

| Tag | Meaning |
|---|---|
| **R-agreed** | Research recommendation for engineer and researcher to implement. It is not an owner approval |
| **GATED** | Implement, but the code must refuse to run it for any instrument without an explicit, recorded owner/researcher approval |
| **OWNER-PENDING** | Universe or parameter choice that nobody has made. Code must fail clearly or report `n/a` |

Final empirical runs additionally require: M5 acceptance verdict in `docs/LABEL_REVIEW.md` **and** an approved replacement
universe (empty approved universe fails). Candidate statuses stay separate from approved statuses.

## 1. Timing: XNYS label to native close (R-agreed, with GATED mapping)

Definitions, all as UTC timestamps from a versioned exchange-calendar source (record `close_time_source`; early closes and DST honoured):
`xc(s)` = XNYS close of session `s`; native closes `n_1 < n_2 < ...` of the instrument's own exchange.
Base convention (guide 3.3): `L(s)` is known before open of `s` and acted on at or after `xc(s)`.

- **Interval** = consecutive native closes `(a, b)` of the instrument. A return is a native close-to-close return.
- **Governing label** = `L(s*)` where `s* = max{ s : xc(s) <= a }`. This implies the XNYS open of `s*` is strictly before `a`
  and execution is no earlier than `xc(s*)`. If no such `s*` exists (before the first label), reject.
- **US-listed lines on the XNYS clock** give `a = xc(t)`, `b = xc(t+1)`: identical to guide 3.3. Weekends and holidays follow
  the XNYS grid.
- **Native-hold mapping (`mapping_rule = native_hold`; supersedes the earlier interior-execution rejection, which is NOT adopted):**
  a US label cannot be acted on inside the interval; the label held over `(a, b)` is `L(s*)` fixed at `a`, and later XNYS
  labels take effect only at the next native close. London therefore uses the previous US session's label for local close to
  next local close; Tokyo maps by UTC eligibility. Use UTC timestamps throughout.
- **Status:** `native_hold` is a research-agreed, pre-empirical extension of guide 3.3. It is **not** owner or universe approval.
  `mapping_rule` and `mapping_approval_id` are mandatory for any actual non-US use. USD FX endpoint tolerance (U-A) still needs final explicit approval.
- **Gate:** non-US `native_hold` is research-agreed methodology; its empirical use for any instrument still needs the recorded
  universe approval (`mapping_approval_id`). The code must refuse unmapped non-US lines and run explicit policies on synthetic data.
- **Duplicates and holidays:** several native intervals may share one label session (NY-only holidays, Tokyo/London gaps).
  Report per cell both `n_native_intervals` and `n_unique_label_sessions`. No zero-length intervals arise: intervals are
  consecutive native closes. If a native bar is missing on a native trading day (not a calendar holiday), reject both adjacent
  intervals (`native_bar_missing`); no forward fill of any asset or FX endpoint.
- **Reject only for:** no governing label, `UNDEFINED` label, missing or non-final native bar, missing FX endpoint.
- **Native close finality:** bars must be fetched after their native close (RC2 applied per exchange).

## 2. USD conversion and FX (R-agreed; one OWNER-PENDING parameter)

- Native total return `r_n` is computed first (section 3), then converted: `r_usd = (1 + r_n) * (FX_b / FX_a) - 1`,
  where FX is **USD per one unit of the trading currency**. Pairs quoted the other way (for example USDJPY) are inverted by an
  explicit `fx_quote_direction` field, never inferred from magnitude. USD-quoted lines need no conversion.
- **Currency scale:** prices quoted in pence (GBp / GBX) are divided by 100 before use. `quote_scale` is a manifest field
  (`1`, `100` for pence). Add a sanity test that fails on a 100x jump rather than auto-correcting.
- **Trading currency is not underlying exposure** (candidates doc). Convert the trading-line currency only. Do not claim the
  result is hedged or unhedged exposure.
- **Matching:** the FX observation must be the same local-date quote that goes with each native close, timestamp recorded.
  No forward fill, no backward fill, no nearest-neighbour beyond the tolerance. If FX is missing at either endpoint the
  interval is rejected (`fx_missing`). Daily FX closes rarely share the native close clock; record `fx_time_basis` and the
  signed timing gap in hours per observation and report it.
- **OWNER-PENDING U-A:** the maximum permitted FX-to-native-close timing gap (a numeric tolerance) and whether a daily FX series
  with a different fixing time is acceptable at all. Until set, the code uses `n/a` for any non-USD line. Proposed for
  discussion, not adopted: same local calendar date and a declared maximum hour gap printed in the manifest.

## 3. Distributions and return type (R-agreed)

- Return per instrument is classified by manifest `return_type`:
  `fund_tr_accumulating` (price return is already total return), `fund_tr_distributing`, `index_price`, `index_er`,
  `index_tr_collateralized`, `fx_spot`.
- **Distributing funds:** total return in native currency `(P_b + D) / P_a - 1` with the distribution `D` reinvested at the ex-date close,
  or provider `adj_close` where the provider supplies a full dividend and split history (guide 9). Compute in native currency,
  then convert (section 2). Record `distribution_source`, ex-date list hash and withholding assumption (none, stated).
- **Accumulating funds:** no distribution adjustment; never also apply `adj_close` dividends.
- Detector features keep using `close` (RC8). Performance uses total-return series only. Residual split/dividend restatement
  of provider history is disclosed via input hashes.

## 3a. Schema crosswalk (conceptual name to implemented config; engineering schema governs names)

| Addendum concept | Implemented field / value |
|---|---|
| `line_id` | `instrument_id` (must still encode ISIN + exchange + currency identity) |
| `trading_currency`, exchange calendar | `currency`, `calendar` |
| `return_type` | `return_kind`: `fund_total_return` (provider-adjusted level **or** accumulating total-return level), `fund_distributions` (split-adjusted price plus explicit ex-date cash flows), `index_total_return`, `index_excess_return`, `price_index`, `fx_spot`, `fx_total_return` |
| accumulation / distribution / withholding detail | `return_definition` (free-text detail preserved; no automatic dividend addition to accumulating or adjusted levels) |
| `quote_scale` | divisor (100 for GBp); `distribution_scale` is an independent divisor (1 for GBP distributions) |
| `fx_quote_direction`, FX series, timing tolerance, approval | `fx_direction`, `fx_series_id`, `fx_max_age_seconds`, `fx_approval_id` (tolerance value still needs approval, U-A) |
| `circularity_class`, `circularity_excludes` | `circularity`, `excluded_inputs` |
| `mapping_rule`, `mapping_approval_id`, `close_time_source` | same names; mandatory for actual non-US use |

Mapping of `return_kind` to the section 4 table: `fund_total_return`, `fund_distributions` and `index_total_return` are funded total
returns (subtract rf once; no extra collateral). `index_excess_return` uses its return as the excess and never subtracts or adds
rf. `price_index` and `fx_spot` are descriptive only. `fx_total_return` is allowed only for a documented carry-inclusive funded
convention, treated as funded total return; never synthesise it from spot plus cash.

## 4. Commodities, FX and excess return (R-agreed)

Never describe a price index or FX spot index as an investable total-return series.

| `return_type` | Meaning | Excess return used | Panel |
|---|---|---|---|
| `fund_tr_*` | Funded ETF total return | `r - rf` (guide 9) | A: funded |
| `index_tr_collateralized` | Futures index with collateral return included | `r - rf` | A (flag index, not investable) |
| `index_er` | Futures excess-return index (cash return excluded by construction) | `r` itself; **do not subtract rf** | B: excess-return |
| `index_price` | Commodity spot or price index, no carry or collateral | No excess defined; descriptive raw `r` only (no Sharpe, Sortino or alpha) | C: price/spot |
| `fx_spot` | Spot FX, no interest-rate differential | Descriptive raw `r` only | C |

- To avoid double counting: add `rf` back **only** if a collateralized total return is explicitly requested and the index
  methodology states T-bill collateral at the same rate. By default do not synthesise it.
- Cross-panel comparisons are not allowed (no common ranking, no shared colour scale claim). Show each panel with its own
  definition string. Bubble heatmap structure is unchanged inside a panel.
- **OWNER-PENDING U-B:** exact index identities and methodologies for the 11 commodity/currency slots (the researcher proposes
  with data-access evidence). No ETF/CFD substitute, no synthetic collateral return.

## 5. Annualization for mixed intervals (R-agreed)

**`fixed252` assumption (labelled):** each native interval counts as `1/252` year, so the guide 9 formulas apply unchanged
with the interval index as the time order (Sortino, bootstrap block mean 21 intervals; disclose). Report intervals per year per
instrument. `rf` per interval uses the guide 9 day-count over the calendar days actually spanned, subtracted once.
**Minimum cell (research-agreed with engineer, 25 Nov):** at least 250 **unique governing XNYS label sessions** and 3 distinct
persisted-label episodes. Store `n_days` / `native_interval_count` and `n_label_sessions` separately; duplicated labels
(NY-only holidays, native gaps) cannot inflate the evidence.

`alpha/std` against SPY uses exact UTC interval endpoints only: if SPY has no matched interval (non-US daily bars), alpha is `n/a`.
An asynchronous label-date benchmark needs a separate approval (OWNER-PENDING U-C); otherwise document the need for an intraday
central benchmark. Price/spot index changes are descriptive only: no Sharpe, Sortino or alpha.

## 6. Circularity mapping for replacements (R-agreed method; classification OWNER-PENDING per instrument)

Manifest per instrument: `circularity_class` in {`direct`, `indirect`, `none`}, `circularity_excludes` (detector input ids to
drop in the guide 8.2 re-run), `mapping_basis` (which index/commodity/series identity).
- **Direct** = tracks the same underlying index or commodity as a detector input (for example S&P 500 or Nasdaq-100 index,
  the XLY/XLP sector index, copper, gold, Brent, a Treasury CMT or breakeven series). The re-run excludes that input.
- **Indirect** = overlapping constituents or a systematic economic link without an identical series. Flag only (guide 8.2.4).
- The code refuses a missing classification. Wrong or missing mappings are a manifest defect, not a default. Exclusion
  re-runs follow guide 8.2.3 (including `n/a` and the `reduced` flag).

## 7. Line identity and SEMI (R-agreed)

- Key every series by `line_id` = ISIN + exchange + trading currency, with `share_class_inception` and `first_trading_date`.
  Never splice across lines, share classes or proxy ETFs, and never fill a history gap from another instrument.
- SEMI: ISIN `IE000I8KRLL9`, share class 2021-08-03, London line 2024-01-08. The performance series is the London line from
  its first trading date. Older same-fund exchange lines or official NAV history may be added only as **separate** series
  (`line_id` differs; NAV is a valuation-point series with its own timing rule) and only after evidence that the ISIN/share class
  matches. Not approved here.
- Own-life samples start at `first_trading_date`; the common-window panel uses the latest first date among approved lines.

## 8. Required manifest fields (per instrument and per run)

Instrument (conceptual names; the implemented config names are in the crosswalk below): `line_id`, `isin`, `exchange`, `trading_currency`, `quote_scale`, `fx_pair`, `fx_quote_direction`,
`fx_time_basis`, `return_type`, `distribution_source`, `price_source`, `first_trading_date`, `close_time_source`,
`mapping_rule` (`xnys_clock` or `native_hold`), `mapping_approval_id`, `circularity_class`, `circularity_excludes`, `mapping_basis`,
`panel`, `approval_status` (candidate / approved), `approval_ref`.
Run: spec and addendum version, hashes of spec, code, instrument manifest, exchange calendars, FX inputs, ex-date lists;
actual windows per instrument; counts of rejected intervals by reason (`fx_missing`,
`native_bar_missing`, `no_label`, `native_close_not_final`); duplicated-label counts; FX timing-gap summary; label run id; SPY benchmark flag.

## 9. Required tests (synthetic fixtures only)

Weekend and holiday grids; London/Xetra/Tokyo close ordering under `native_hold` (label identity at `a`, future US labels not applied inside the interval);
duplicated-label counts; DST and early-close shifts; GBp vs GBP 100x; inverted FX pair; missing-FX rejection with no fill;
distributing vs accumulating funds; ER/price/spot panels with no rf subtraction; mixed-interval Sharpe reducing to guide 9
for equal `d_i`; empty approved universe failure; unmapped circularity failure; SEMI no-splice test; determinism and hashes.

## 10. Unresolved choices

| ID | Choice | Status |
|---|---|---|
| U-A | FX timing tolerance and acceptable FX fixing | OWNER-PENDING |
| U-B | Exact index identities, history and return type for the 11 slots | OWNER-PENDING (researcher proposes) |
| U-C | Synchronous benchmark window for non-US alpha/std | OWNER-PENDING; default `n/a` |
| U-D | Enable `native_hold` for each non-US line (empirical use) | GATED, per-instrument approval |
| U-E | Approved replacement universe and per-instrument circularity classes | OWNER-PENDING |
| U-F | Any same-fund older history or NAV series for SEMI | OWNER-PENDING; no splice |
| U-G | M5 verdict | **Closed by the researcher's recorded verdict** (ACCEPTED WITH LIMITATIONS in `LABEL_REVIEW.md`), not by this consultation |

## 11. Relationship to the universe proposal (clarification, 25 Nov 2026)

The researcher's universe proposal is [PERFORMANCE_UNIVERSE_ADDENDUM.md](PERFORMANCE_UNIVERSE_ADDENDUM.md). I did not review or approve it.
Nothing below enables any choice empirically; each needs a versioned method approval first.

- **Collateral/rf difference (unresolved):** universe item C7 proposes an index total return minus the index's own collateral return.
  This addendum A1 (and guide 9) codes a funded total return minus the prescribed USD bill, once. A1/guide remains the coded DRAFT.
  Neither is empirically enabled until a versioned method approval picks one; do not mix them within a panel.
- **Circularity:** the proposal's proxy-direct classifications map to `circularity = direct` plus `excluded_inputs` only after
  explicit approval. None is approved silently.
- **Common-window bounds:** a common window cannot start before an approved line's first usable native holding date (first
  native interval start with a governing label), even when the governing prior US label date is earlier.
- **Drawdown episodes:** an episode with missing endpoints or holes in the native-interval series is ineligible. It is excluded and counted, never bridged.

Status of this addendum: methodology recommended by the research counterpart (**R-agreed** items above); not owner-approved.
