# Performance convention v1 and frozen ranking rules (researcher, 25 Nov 2026)

Replaces, for implementation, the conflicting parts of `PERFORMANCE_UNIVERSE_ADDENDUM.md` (section 4, C1–C9) and `MARKET_REGIME_PERFORMANCE_ADDENDUM.md` (A1). Both stay as drafts. Scope: documentation only; no detector change; no performance was viewed (none exists for real instruments).

**Status: researcher-recommended and internally consistent. NOT owner-approved. Items marked ESCALATE need the owner. Items marked ADOPTED are routine technical choices resolved within the approved scope; the engineer implements them or reports a defect.** Instrument approvals are all pending.

## v1.1 owner decisions (25 Nov 2026, after v1) — these supersede the conflicting v1 rows below

Owner statement: "use the etf list i come up with. commodity data should from etoro index. forget about uk or us fund, just use the usd currency for all the analysis. spot currency is fine, use the return against usd."

| # | Owner decision | How it is applied |
|---|---|---|
| O1 | Use the owner's ETF list | Read as the 38 main candidates plus SSAC as benchmark (no other list exists in the repository; every inventory row still says `pending`). Please correct me if you meant a different list. This is the research scope only: it is not an investment approval |
| O2 | Fund domicile and UK/US listing do not matter; analyse in USD | UK eToro availability and CFD-versus-underlying status are **dropped** as study filters and flags. Every return is in USD. Where an ETF has a USD-quoted line under the same ISIN, that line is preferred (no FX). A GBP or EUR line is converted with the A2/A3 fixing. Timing still follows A4 (a London close happens before the US close, so label timing must be correct whatever the currency). Hedged or unhedged exposure is not claimed |
| O3 | Commodity data come from eToro instruments | The eToro commodity instruments replace the Bloomberg indices (section C is retired for this study). Their return type is `price_index`: a rolled-contract price series with no collateral return and an unstated roll treatment. They are shown in a separate panel, **not** in the funded-asset ranking |
| O4 | Spot currency is fine; use return against USD | USD, EUR and JPY slots are spot returns expressed as the value of the currency in USD (for JPY, the inverse of USD/JPY). Reported in the separate descriptive panel |

**Commodity and currency panels show:** mean return, annualised volatility, hit rate, and "return/vol (no cash adjustment)" per regime. That ratio is **not** called a Sharpe ratio and is not ranked against funded ETFs, because no cash rate or collateral return is subtracted.

**eToro commodity route: what is and is not verified (25 Nov 2026).** eToro's public Market Data API documents daily candles (`candlesCount` up to 1000, interval `OneDay`), instrument-type and instrument-search endpoints, and requires authentication with an OAuth token or an `x-api-key` plus `x-user-key` pair, with a shared limit of 120 requests per 60 seconds. **Not stated** in the pages I could read: how far back daily history goes, whether prices are adjusted or how contracts are rolled, which instrument IDs are commodities or indices, and any data-use or storage terms. The candle-reference page returned 404. So these are **unverified**, and I cannot test them without the owner's own eToro API credentials (private; I have not asked for or used any). Until a probe shows the depth and basis, commodity rows are "unverified, not yet available". The eight slots map to eToro instruments by name, declared before any return is viewed: if the slot has no eToro instrument (a broad commodity basket is the likely gap), it is unavailable. Gold, silver and Brent-type instruments are Direct or Proxy-direct for the detector (`GC=F`, `HG=F` and Brent inputs), so they take the circularity marker.

**Open conflict to reconcile:** `PERFORMANCE_MEASUREMENT_RECORD.md` (M1) specifies Yahoo daily FX (`GBPUSD=X`, `EURUSD=X`, 17:00 New York bar from the previous date, 72 h maximum age). A2/A3 below specify the Fed noon rate with a ±2 h tolerance. Only one can be in force. A2/A3 is closer to the native close, but M1 uses data already in the database, and with USD lines preferred (O2) few lines are affected. I recommend M1 adopt A2/A3 if the `DEXUSEU`/`DEXUSUK` ingestion is cheap, otherwise keep M1 and print its 18-hour lag limitation. That choice is routine; I have not changed M1 myself.

## v1.2 data sources and history length (owner, 25 Nov 2026)

Owner statement: every ETF has its own issuer website and at least five years of traceable performance; if eToro charts cannot be found, the issuer's website is the source.

**Source order, one source per instrument for the whole sample, never mixed or spliced:**
1. Exchange-close series for the exact line already in the central database (the route the engineer's audit reads).
2. eToro price history, if the owner's API access shows it is an exchange-based series with known depth.
3. Issuer NAV history as a **separate series type** (`fund_nav`), with these rules: record the valuation point per fund (the time the NAV is struck, which follows the underlying markets, not the ETF's exchange close) and pair intervals with labels using those timestamps under A4; reinvest distributions at the ex-date NAV from the issuer's own distribution table; record download date, file hash and the issuer's terms; a file the owner exports by hand is acceptable, automated scraping is not used until the terms are checked. NAV is not a tradable price, so the report marks these rows "NAV-based".
4. Otherwise the row is unavailable. No proxy, no simulated values, no cross-source fill.

**What I could and could not confirm about issuer sites.** The iShares and SPDR product pages I could reach show the latest NAV, a performance chart with a calendar-year table, and (iShares) a distributions table with ex-dates. I could not confirm a downloadable daily NAV history on either, so a machine-readable daily series from the issuer is **unverified**. Issuer performance tables are annual or monthly figures, which cannot support daily conditional Sharpe.

**Five years is too short for the full table (label counts only, no returns).** Distinct labelled sessions and persisted episodes per current-regime cell:

| Window start | Early recession | Goldilocks | Late recession | Overheating | Stagflation |
|---|---|---|---|---|---|
| 25 Nov 2021 (5 years) | 236 / 9 | 451 / 8 | 97 / 6 | 188 / 8 | 279 / 7 |
| 7 Jul 2015 (SPDR sector lines) | 453 / 16 | 690 / 15 | 221 / 14 | 952 / 19 | 538 / 19 |
| 7 Apr 2011 (full labels) | 632 / 21 | 1,118 / 21 | 335 / 19 | 1,188 / 23 | 639 / 23 |

With only five years, the 250-session rule leaves **three of five regimes unrankable** (early recession, late recession, overheating); the 2015 window still fails late recession (221). So the report needs each fund's full own-life history from its inception or first trading date, not the last five years. Many funds have it (CSPX from 2010); the ones launched in 2014–2015 or later will be thin in late recession. The 250-session minimum is not relaxed to fit the data.

## v1.3 own-currency basis for the 15 non-USD lines (owner, 25 Nov 2026)

Owner statement: "i would rather use their own currency. or use the index hedged to usd."

**Decision applied.** Each GBP- or EUR-quoted line is measured in its own line currency, with its excess return taken over that currency's cash rate. No FX conversion is used for these rows, so A2/A3 (FX fixing and tolerance) and the 17:00 New York FX bar of M1 are not needed for them. USD lines are unchanged.

**Why this is comparable with the USD rows.** By covered interest parity, a foreign asset fully hedged into USD earns its local return plus the interest-rate gap, so its excess return over the USD bill is approximately its local excess return over the local cash rate. The own-currency Sharpe is therefore approximately the USD-hedged Sharpe, which is why the two options you gave are close to the same thing. Approximation errors: hedging costs and basis, and overnight versus 3-month tenor. The report labels these rows "own-currency excess (approximates USD-hedged)", not "USD return".

**Local cash rates (verified obtainable 25 Nov 2026, none in the database yet):**
- GBP: SONIA, FRED `IUDSOIA`, daily from 1997 to 23 Nov 2026.
- EUR: EONIA from the ECB (`EON/D.EONIA_TO.RATE`), daily 3 Jan 2011 to 31 Dec 2021; then the euro short-term rate (€STR), ECB `EST/B.EU000A2X2A25.WT` or FRED `ECBESTRVOLWGTTRMDMNRT`, from 1 Oct 2019. Use EONIA through 2021 and €STR from 2022 (the official EONIA-to-€STR transition). Overnight rates are used, compared with the USD 3-month bill: the tenor mismatch is disclosed.

**Not used: a USD-hedged index.** No hedged index series is available in the database or from a free source. A USD-hedged share class of a fund is a different fund (different ISIN, later start), so it would need its own approval and is not substituted.

**What changes in the published ranking.** The 23-fund page is unchanged. Adding the 15 lines changes the ranked set, so the top and bottom lists can move. That is expected and is reported as a version change, not a tuning step. The ranking rule itself (M1: conditional Sharpe, 250 sessions, 3 episodes, k = min(5, floor(n/2))) is unchanged.

## A. One convention

| # | Topic | Convention (v1) | Status |
|---|---|---|---|
| A1 | Reporting currency | USD (working assumption since the owner's 25 Nov clarification). Quote-currency is converted; underlying currency exposure is not hedged away or claimed | ADOPTED as the working assumption |
| A2 | FX source | **Fed H.10 noon New York buying rates**, daily: `DEXUSEU` (USD per EUR), `DEXUSUK` (USD per GBP), `DEXJPUS` (JPY per USD, inverted by an explicit direction field). Read-only probe on 25 Nov 2026: all three return daily data (`DEXUSEU` from 1999, `DEXUSUK` and `DEXJPUS` from 1971). They are **not yet in the central database**. The ECB 14:15 CET reference is **not** used for conversion: it is 3.25–4.25 h before the London/Xetra close, versus 0.5–1.5 h after it for H.10 | ADOPTED. Ingestion of the three series is required |
| A3 | FX tolerance | Same calendar date as the native close, and \|FX fixing − native close\| ≤ 2 h (London and Xetra closes sit at 11:30 ET most of the year, 12:30 or 10:30 ET during the 2–4 weeks of mismatched daylight-saving changes, so the gap is −0.5 h to +1.5 h). Record the signed gap per observation. Missing or out-of-tolerance FX at either interval endpoint rejects the interval; no fill. USD-quoted lines need no FX. Pence quotes (GBp) ÷100 with a 100× jump test | ADOPTED. Limitation printed: FX is a fixing near, not at, the close |
| A4 | Non-US timing | Native-hold rule of the engineering draft, which is **identical** to the research C3 rule: label L(s) is acted on at the first native close at or after the XNYS close of s. For London and Xetra that is the local close of s+1; the return runs from that close to the next native close. Governing session s* = max{s : XNYS close(s) ≤ interval start}. Reject if there is no label, an undefined label or a non-final bar. Report duplicated label sessions | ADOPTED; per-instrument `mapping_approval_id` is recorded as `native_hold-v1` once the universe is approved |
| A5 | Distributions | Accumulating funds: price is the total return. Distributing funds: native-currency total return with reinvestment at the ex-date close from a **verified** distribution series, then converted. A distributing line with no verified distribution series is ineligible and is listed as "distribution data unverified"; it is never ranked on price return | ADOPTED. Source verification is a data task |
| A6 | Risk-free for funded rows | Guide section 9: the 3-month bill (`DTB3`) converted to a money-market yield, subtracted once per interval over the calendar days spanned, in USD terms | ADOPTED (unchanged) |
| A7 | Commodity collateral (**superseded by O3**: eToro price series, no collateral) | ~~Futures excess-return indices only~~ (Bloomberg Commodity family, section C). No risk-free subtraction, no collateral add-back. Total-return and SOFR-parallel indices are **out of scope**: the collateral rate changed (3-month T-bill historically; SOFR-parallel series from 3 Feb 2025), so a single subtraction rule would be wrong for part of the sample. This removes the disagreement between C7 (own collateral rate) and A1 (prescribed bill) | Superseded: commodity rows are eToro `price_index` series in a separate panel |
| A8 | Spot FX and price indices | Descriptive statistics only (mean, volatility, hit rate per regime). No Sharpe, no rank, no excess-return claim. Carry-inclusive FX is not built | ADOPTED |
| A9 | Benchmark / alpha | Alpha and standard error against SPY only for XNYS-clock lines. London-line rows may use CSPX's USD London line as benchmark (same exchange, same endpoints, same currency) only if CSPX is approved and its data exists. Otherwise alpha is `n/a`. Xetra: `n/a`. Alpha plays no part in ranking | ADOPTED |
| A10 | Cell evidence | 250 distinct governing label sessions and 3 distinct persisted episodes per instrument and cell. Report native intervals and distinct sessions separately | ADOPTED (matches the guide and the engineer) |
| A11 | Line identity | Key = ISIN + exchange + trading currency. No splicing across lines, share classes or proxies | ADOPTED |

## B. Frozen ranking rules (frozen before any real result is viewed)

Frozen at the time this file was saved. After any real result is viewed, a change needs a new version number, a stated reason and disclosure in the report.

1. **Ranked set.** Approved instruments whose return is a funded total return (`fund_total_return`, `fund_distributions`). Excluded: unapproved or pending rows, SSAC (benchmark only), commodity excess-return indices, spot FX, price indices, and rows with an unresolved data defect (reason shown).
2. **Primary statistic.** Conditional Sharpe ratio in the **current persisted regime** (all-stress column), own-life window, base labels, execution lag 0 (the approved timing), excess over the risk-free of A6, annualised with 252 intervals per year.
3. **Eligibility.** The instrument's cell for the current regime meets A10. Otherwise the row is "insufficient evidence" and unranked.
4. **List size.** E = number of eligible rows. If E ≥ 10, show the 5 highest (Top) and the 5 lowest (Bottom). If 2 ≤ E < 10, show floor(E/2) each. If E < 2, show neither and say so. A row can never appear in both lists. No filling with proxies, simulated data or weaker rows.
5. **Deterministic order.** Sort by Sharpe rounded to 3 decimals (half-even), then more distinct label sessions, then more episodes, then ticker alphabetically. Top is descending; Bottom is the same key ascending in Sharpe with the same secondary keys.
6. **Circularity.** Rows classified Direct or Proxy-direct keep their base-label rank and carry a † marker. Such a row is allowed into Top or Bottom only if its ex-own-input Sharpe lies on the same side of the median of all eligible ex-own Sharpes as its base Sharpe; otherwise it is named in a note as "circularity-sensitive" and skipped, and the next eligible row takes its place.
7. **Sensitivities (displayed, never substituted).**
   - Common-window Sharpe and rank for rows that share a common window; a row whose rank moves by more than 5 places, or whose Sharpe changes sign, is flagged "unstable".
   - Current-stress sensitivity: the cell for (current regime × current stress flag), shown only when it meets A10; otherwise "thin, not shown".
   - Bootstrap interval from the guide; a row whose interval includes 0 is labelled "not distinguishable from zero".
   - Execution lag 1 is reported, not selected.
8. **Overlap.** Overlapping exposures may both appear (for example CSPX and SWDA); the report names the overlap and does not treat them as independent evidence.
9. **Wording.** "Historical conditional allocation candidates and avoid-candidates under the current rule-based regime. Not optimal weights, not a forecast, not a short instruction." Tested allocation (costs, turnover, out-of-sample) is not done.
10. **Current regime claim.** The label used for ranking is the persisted regime on the saved as-of snapshot. If no fresh eligible snapshot exists, the report shows the last valid regime with its date and "stale" status and does not call it current.

## C. Bloomberg index identities — RETIRED for this study by O3 (kept as verified reference)

Source: Bloomberg Commodity Subindices sheet of 30 Oct 2026 and the BCOM methodology of Feb 2026 (Table A).

| Slot | Excess-return ticker | Total-return ticker | Live from | Pre-launch history |
|---|---|---|---|---|
| Broad | BCOM (headline; its ER ticker is not printed in the extracted text) | BCOMTR | 14 Jul 1998 | Back-calculated from 31 Dec 1990 (base 100) |
| Gold | BCOMGC | BCOMGCTR | 1 Feb 2006 | Back-calculated |
| Silver | BCOMSI | BCOMSITR | 1 Feb 2006 | Back-calculated |
| Industrial metals | BCOMIN | BCOMINTR | 15 Nov 2001 | Back-calculated |
| Energy | BCOMEN | BCOMENTR | 15 Nov 2001 | Back-calculated |
| Grains | BCOMGR | BCOMGRTR | 15 Nov 2001 | Back-calculated |
| Softs | BCOMSO | BCOMSOTR | 15 Nov 2001 | Back-calculated; cocoa carried zero weight until its re-entry at the January 2026 reweighting, so the Softs composition changes inside the sample |
| Livestock | BCOMLI | BCOMLITR | 15 Nov 2001 | Back-calculated |

The whole empirical sample (from April 2011) is live history for all eight. **Data access is the blocker:** no BCOM series is in the central database; Yahoo returns no data for `^BCOM`, `^BCOMTR` or `^BCTR`; FRED does not carry them; no licence-clear free source was found. A Yahoo `^SPGSCI` series exists, but its return type is unverified and the S&P GSCI sector tickers return one observation each, so it is not used. These eight slots are **unavailable** until a licensed export exists. No ETF or simulated substitute is used.

Currency slots: USD = `DTWEXBGS` (in the database, `USD.BROAD.INDEX`); EUR = `DEXUSEU` and JPY = `DEXJPUS` (both to be ingested). All three are spot, descriptive only.

## D. Decisions that need the owner (consolidated, each with a recommendation)

| # | Decision | Recommendation |
|---|---|---|
| ~~E1~~ | Research selection per ETF and eToro availability | **Resolved by O1/O2**: the owner's list is the scope; eToro availability is not a study filter |
| E2 (new) | **eToro commodity data**: the owner's own eToro API credentials (or an exported file of daily closes) are needed to learn history depth, adjustment and roll basis, and the instrument list | Provide credentials or an export; until then commodity rows stay "unverified, not available". No Bloomberg, GSCI, ETF or simulated substitute |
| E3 | **SEMI**: its London line starts 8 Jan 2024; including it moves the common window to 2024 | Own-life only for SEMI; exclude it from the common-window panel |
| E4 | **Circularity classes** (Direct, Proxy-direct, Indirect as in `PERFORMANCE_UNIVERSE_ADDENDUM.md` section 2) and ranking rule B6 | Accept as listed |
| ~~E5~~ | Currency panel | **Resolved by O4** |

Everything else in sections A and B is resolved here and needs no owner input. Individual ETF approvals are not implied by any statement in this file.

## E. Checks 4 and 5: status

- **Current-regime explanation (check 4): not performed.** No saved as-of snapshot, as-of inputs or live-evaluation output exists in the repository. The only labels are the sealed historical run (last label 24 Nov 2026, reconstructed, not PIT). When the engineer's snapshot exists, I will check: (1) each input's observation date, first-seen/release clock and ingestion time are before the stated cutoff; (2) every Yahoo/FRED market row used is marked reconstructed or genuine according to RC1, never both; (3) minimum-live counts (growth ≥2, inflation 2, stress ≥3) and staleness; (4) a re-run of the frozen rules on the saved inputs reproduces the printed scores, thresholds and regime; (5) the persistence state's initialisation is labelled.
- **Actual performance review (check 5): not performed.** No real instrument has been analysed: both performance runs are synthetic (`real_instruments_analyzed: 0`), the universe is not approved and the data are not ingested. I will not comment on any ranking before these rules were frozen and the universe is approved.
- **Dated regime timeline: checked.** `performance_report.timeline_figure` reproduces my independently derived reference tables exactly: 120 of 120 regime segments and 101 of 101 stress segments, with undefined days not bridged. Rows, year axis and stress strip are as specified. Two cosmetic notes: the early-recession row and the stressed strip share one red; undefined gaps of 1–2 sessions are hard to see at page scale.
