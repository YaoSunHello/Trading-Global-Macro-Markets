# Performance measurement record M1 (research counterpart, 25 Nov 2026)

Frozen BEFORE any ETF return was viewed. Bounded to the ETF delivery. Supplements `MARKET_REGIME_PERFORMANCE_ADDENDUM.md` (A1).
The owner authorises the 38 main candidates (SSAC optional) as a **proposed research scope**. This is not investment approval
or eligibility. Detector v1.2 / S1 and sealed run unchanged. Machine-readable copy: `PERFORMANCE_RANKING_CONFIG.json`.

## 1. Scope and labels
- Display labels are exactly those in `DISPLAY_LABELS.md`, keyed by ID ETF01..ETF39 (ticker small type). Identity from `INSTRUMENT_IDENTITY_TABLE.md`.
- Ranked set = ETF01-ETF06, ETF08-ETF39 (38 rows). **ETF07 SSAC is benchmark only: shown if wanted, never ranked.** SPY is not ranked.
- The 11 index rows are not ranked and need no index total-return choice. Show them only if data exist, in separate panels (ER: own return as excess; spot: descriptive).

## 2. A1 versus C7 (resolved for ETF delivery)
Funded ETF total return minus the prescribed USD bill (guide 9), subtracted once, per A1. C7 (index TR minus own collateral) is **not enabled**; unavailable or unapproved indices stay unranked.

## 3. Native clocks (`mapping_rule = native_hold` for every non-US line; `xnys_clock` for any US-listed line)
- All times in UTC from a versioned exchange-calendar library; record `close_time_source` and calendar version in the manifest. Honour early closes and DST.
- London (LSE): regular close 16:30 Europe/London (12:30 on early-close days). Xetra: 17:30 Europe/Berlin. Only the calendar's actual close is used, never a fixed UTC offset.
- Governing label at native start close `a`: latest XNYS session `s` with `xc(s) <= a`, held to next native close `b` (A1 section 1).
- Typical result: a London close on date d (16:30 UTC winter) uses the label of the previous XNYS session d-1 (since `xc(d)` is later). Report counts of native intervals versus unique label sessions.
- Each non-US line needs `mapping_approval_id`. Without it the line is unavailable.

## 4. Currency and FX (London / Xetra)
- **Trading-line currency and quote scale come from live Yahoo metadata for the exact ticker, cross-checked with the issuer trading-line currency. Never inferred from the fund/share-class currency.** Disagreement or missing metadata = line unavailable. `quote_scale` is a divisor (100 for GBp); a sudden 100x jump fails the run.
- Available fixing: daily Yahoo FX close (`GBPUSD=X`, `EURUSD=X`, or approved central equivalents), nominal timestamp 17:00 America/New_York of the bar date. The daily bar of the same local date as a European close is a **future quote** and is forbidden.
- **Status correction (25 Nov, later):** the prior-day 17:00 NY / 72 h rule below is a research **proposal only**, is not adopted, and differs from A1's same-date wording. No FX rule or tolerance is approved. A single owner FX decision is pending; non-USD lines stay unavailable until then.
- Alternative recommended as cleaner, **not approved**: ECB euro reference rates, published about 16:00 Europe/Berlin on the same date (USD per EUR; GBP via the EUR/GBP cross at the identical clock), about 1.5 h before London and Xetra closes, so no future quote. Same no-fill, missing = unavailable policy; tolerance and acceptance of a reference-rate fixing for a close-time conversion remain owner choices (`fx_approval_id`).
- Rule (proposal, superseded if the owner picks another): for a native close at time `t`, use the latest FX bar with nominal timestamp `< t` and bar date strictly earlier than the native local date. Maximum age `fx_max_age_seconds = 259200` (72 h; weekend gap is about 66.5 h). Older or absent = interval **unavailable**. No fill, no interpolation, no nearest quote.
- Disclosed limitation: FX is lagged about 18-19 h against the native close, so the converted return carries a one-day-shifted FX move. The tolerance (72 h) and this timing mismatch need the owner's final explicit approval (`fx_approval_id`); until recorded, non-USD lines stay unavailable. An intraday FX source would remove the lag and is not assumed.
- USD-quoted lines need no FX. Conversion formula per A1 section 2.

## 5. Ranking (frozen, deterministic)
1. Cell = the current persisted `regime` label (as-of snapshot), own-life, **all days** (not stress-split).
2. Row eligible only if: `return_kind` in {`fund_total_return`, `fund_distributions`}; at least **250 unique governing XNYS label sessions and 3 distinct persisted-label episodes**; Sharpe defined (non-zero variance); data final; the instrument is in the owner-authorised **proposed research scope** with a **verified source identity** (ISIN/exchange/ticker match) and **verified native clock** (`native_hold` mapping per section 3); USD-quoted lines need no FX. Per-instrument eToro or investment eligibility is **not** a ranking condition: it stays unverified and must be disclosed on the report. Non-USD lines additionally need an FX decision (section 4) and are otherwise unavailable, which never blocks the USD section. Otherwise excluded and listed with reason. No proxies or simulated values.
3. Metric: Sharpe from `fixed252` native intervals (assumption), excess over the prescribed USD bill.
4. Sort Sharpe descending; ties by display label (ascending, case-insensitive), then ISIN, then ticker.
5. Let `n` = eligible rows, `k = min(5, floor(n/2))`. **Top = first k, Bottom = last k (lowest Sharpe first)**; disjoint by construction, fewer than five if `n < 10`, middle row unused if `n` is odd. If `k = 0` show unavailable.
6. Secondary (never replacing the primary): stress-matched cell, and common-window rank (not before each line's first usable native holding date) with rank stability. Overlap flags from `DISPLAY_LABELS.md` print in the supporting data.
7. Interpretation: Top = favour/overweight candidates; Bottom = **avoid or underweight, not short**. Historical conditional ranks are not validated future allocations; no weights, costs or out-of-sample test implied.
8. Circularity re-runs for Direct rows follow guide 8.2 but do not alter the primary ranking. A classification needs approval before use.

## 6. Still pending (not decided here)
Individual instrument approval and eToro eligibility; FX tolerance final approval; per-line `mapping_approval_id`; live-metadata scales; circularity approvals; SEMI older history (no splice; London line only from 2024-01-08, so likely ineligible under 250 sessions in some cells); index definitions. No investment approvals issued.
