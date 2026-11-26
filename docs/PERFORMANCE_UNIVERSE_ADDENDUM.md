# Performance-universe addendum (draft for owner and engineer)

Date: 25 November 2026. Status: **proposal; nothing here is approved.** Prepared without viewing any returns.
Supersedes guide section 8 (the former 50-ETF pool) as the working description once the owner approves a universe;
the guide text and its circularity table are unchanged until then. Do not ingest or analyse the former pool by default.

Inputs: [ETF_CANDIDATES.md](ETF_CANDIDATES.md), [ETF_CANDIDATE_INVENTORY.json](ETF_CANDIDATE_INVENTORY.json),
[ETF_SHORTLIST.md](ETF_SHORTLIST.md), [LABEL_REVIEW.md](LABEL_REVIEW.md) (M5: accepted with limitations),
guide v1.2 sections 3.3, 8.2 and 9.

The inventory JSON has `approved_universe` empty and every `owner_decision`, UK eToro eligibility, data mapping and
first-data date still `pending`/`unverified`. The owner's April 2011 sample decision approves no instrument.

---

## 1. Current categories (38 main candidates + 1 optional benchmark + 11 index slots)

| Asset class | Sub-asset classes | ETF candidates | Count |
|---|---|---|---:|
| Regional equity | US large, US small, Europe, EM, Japan, MSCI World | CSPX, R2US, IMEU, EIMI, IJPA, SWDA | 6 |
| Equity styles | Nasdaq-100 growth proxy, global value, US dividend growth, global quality, global momentum, global minimum volatility | EQQQ, IWVL, USDV, IWQU, IWMO, MVOL | 6 |
| Sectors / industries | Technology, semiconductors, financials, health care, industrials, energy, materials, staples, discretionary, utilities, US property equity | SXLK, SEMI, SXLF, SXLV, SXLI, SXLE, SXLB, SXLP, SXLY, SXLU, IUSP | 11 |
| Government bonds | US 1-3y, 7-10y, 20y+, TIPS; euro 1-3y, 15-30y; global G7; EM USD; EM local | IBTS, IBTM, IDTL, ITPS, IBGS, IBGL, IGLO, IEMB, SEML | 9 |
| Corporate bonds | USD IG, EUR IG, USD high yield, short-duration USD IG, EUR financials, EUR non-financials | LQDE, IEAC, IHYU, SDIG, IS3B, EEXF | 6 |
| **ETF main list** | | | **38** |
| Optional benchmark | MSCI ACWI (overlaps SWDA and EIMI) | SSAC | (1) |
| Commodity indices | Broad, gold, silver, industrial metals, energy, grains, softs, livestock | proposed in section 3 | 8 slots |
| Currency indices | USD, EUR, JPY | proposed in section 3 | 3 slots |

Notes carried from the candidate documents: IS3B is the Xetra line (EUR), the other 37 are London lines; EQQQ is Nasdaq-100,
not a growth factor; EEXF is non-financial, not industrial-only; IUSP is property equity, not real-estate debt; today's survivors
introduce survivorship bias; SEMI's London line began 8 Jan 2024 although the share class launched 3 Aug 2021 (never splice other
history into it). SPY stays outside the owner's holdings as an **analytical benchmark** only (guide 9: alpha/std vs SPY) and must be
labelled as such. Six share classes have EUR as the fund currency (IMEU, IBGS, IBGL, IEAC, IS3B, EEXF); the quote currency of every
London line is not yet recorded (inventory field empty).

---

## 2. Circularity mapping for this universe

Detector inputs (v1.2): SPX and Nasdaq Composite trend; XLY/XLP ratio; copper/gold futures ratio; 5Y breakeven; Brent trend;
VIX; 10Y yield realised volatility; Baa-minus-10Y spread. USD, yield levels and 2s10s are context only.

Classes (definition added here; owner to confirm):
- **Direct:** same underlying index or same market leg as a detector input. Re-labelled without that input and re-measured (guide 8.2).
- **Proxy-direct:** different index but near-identical exposure, or return mechanically driven by an input. Same re-run.
- **Indirect:** correlated with an input family. Flagged only, not re-run.

| Candidate | Class | Linked detector input | Dropped in the ex-own run |
|---|---|---|---|
| CSPX | Direct | SPX | SPX in `g_equity` |
| EQQQ | Proxy-direct | Nasdaq Composite (Nasdaq-100 is a different index, heavy overlap) | IXIC in `g_equity` |
| SXLY, SXLP | Direct | XLY and XLP track the same S&P Select Sector indices | `g_cycdef` block |
| IBTM, IDTL | Proxy-direct | 10Y yield volatility (price return = minus duration times yield change) | `s_rates` in `S` |
| ITPS | Proxy-direct | 5Y breakeven (nominal minus real yield) | `i_breakeven` block (inflation then one block, "reduced") |
| LQDE, IHYU | Proxy-direct | Baa-minus-10Y credit spread | `s_credit` in `S` |
| SXLE | Indirect | Brent (energy equities) | |
| R2US, IMEU, EIMI, IJPA, SWDA, SSAC | Indirect | Equity trend (SWDA is US-heavy) | |
| SXLK, SEMI | Indirect | Nasdaq | |
| SXLF, SXLV, SXLI, SXLB, SXLU, IUSP, IWVL, USDV, IWQU, IWMO, MVOL | Indirect | Equity trend | |
| IBTS, IBGS, IBGL, IGLO, IEMB, SEML | Indirect | Rates and credit | |
| SDIG, IEAC, IS3B, EEXF | Indirect | Credit spread | |
| BCOM-type Energy index | Proxy-direct | Brent trend and oil vol | `i_oil` and `s_oil` (inflation reduced to breakeven only) |
| Gold index | Proxy-direct | Gold leg of copper/gold | `g_cugold` block |
| Industrial metals index | Proxy-direct | Copper leg (partial: index also holds other metals) | `g_cugold` block |
| Broad commodity, silver | Indirect | Energy weight; gold | |
| Grains, softs, livestock | None identified | | |
| USD, EUR, JPY indices | None (USD context only, not a label input) | | |

Minimum-live rule still applies: if an exclusion leaves an axis below its minimum, the cell is `n/a` (guide 8.2).
Equity trend is three of the growth inputs; equity ETFs cannot be fully separated from it, and this must be stated on the heatmap.

---

## 3. Commodity and currency index slots

Evidence level key: **V** verified from a cited page this session; **S** secondary source only; **U** not verified.
Data access for every index below is **U**: no commodity or currency index series other than the ones noted is in the central
database, and no free, programmatic, licence-clear source has been shown. Approval needs a data-access proof first.

### 3.1 Commodity slots (8): proposal A, one family with all eight slots

Proposed identities: **Bloomberg Commodity Index (BCOM) and its sub-indices**: broad (BCOM), Gold, Silver, Industrial Metals,
Energy, Grains, Softs, Livestock. Rationale: one provider and one methodology cover all eight slots, so slots are comparable.
Alternative B: S&P GSCI and its sub-indices (published as excess return, total return and spot; launched 1991 per a secondary copy of the S&P factsheet);
whether separate Grains and Softs sub-indices exist was not confirmed here, so B may not fill all eight slots.

| Item | Status |
|---|---|
| BCOM is calculated on an excess-return basis; a total-return version for a fully collateralised investment exists ([Bloomberg commodity indices](https://professional.content.cirrus.bloomberg.com/professional2023/products/indices/commodities/), search results) | V (family level) |
| Sub-index list, exact index tickers and each sub-index's launch date and backfill start | **U** (the methodology PDF at WisdomTree returned HTTP 404; no replacement read) |
| Collateral rate behind the total-return index: Bloomberg publishes "BCOM SOFR parallel" indices (Aug and Oct 2025 documents), so the collateral basis may differ by date | **U**, must be checked per date before any total-return use |
| Live versus backfilled history per sub-index | **U** (BCOM/GSCI parents have back-calculated history before launch; sub-index dates unknown) |
| GSCI: launch 11 April 1991; values before launch are back-tested ([Scribd copy of S&P factsheet](https://www.scribd.com/document/543174311/fs-sp-gsci-sgd-tr), a weak source); excess return "is NOT the return above cash" ([Goldman Sachs GSCI page](https://www.goldmansachs.com/what-we-do/FICC-and-equities/business-groups/sts-folder/gsci/components-weights-index-levels.html)) | S |

**Return definitions (proposed):**

| Series type | Use in Sharpe | Rule |
|---|---|---|
| Excess-return index (futures return, uncollateralised) | Daily return of the index; **do not subtract the T-bill again** | It already excludes collateral interest. Label "ER Sharpe" |
| Total-return index (ER plus collateral yield) | Subtract the same collateral rate that the index credits (not necessarily the 3m bill) | Needs the exact collateral series; otherwise do not use |
| Spot or price index | Report as "price return"; no risk-free subtraction | Not investable; separate panel |

No commodity price or continuous futures series (for example `HG=F`, `GC=F`) may be treated as an investable return.
Default: use ER indices and report them in a **separate index panel**, not on the ETF colour scale.

### 3.2 Currency slots (3)

| Slot | Proposed series | Return type | Evidence |
|---|---|---|---|
| USD basket | **Federal Reserve nominal broad dollar index** (`DTWEXBGS`, H.10, base Jan 2006 = 100) | Spot index (no interest differential) | Already in the central DB as `USD.BROAD.INDEX` and used as context in the sealed run; methodology document from the Fed **U** (broker summary only) |
| USD basket (alternative) | ICE US Dollar Index (DXY): six currencies, trade-weighted geometric mean, midpoint quotes ([ICE FX Indexes Methodology](https://www.ice.com/publicdocs/data/ICE_FX_Indexes_Methodology.pdf)) | Spot index | V (method). Yahoo `DX-Y.NYB` **failed the predeclared positivity/gap check** in the sealed run, so no usable central series |
| EUR | EUR/USD ECB reference rate (`FX.EURUSD.ECB_REF`, already stored) | Spot rate | In DB (found earlier; 14:15 CET fixing) |
| JPY | USD/JPY from ECB references (EUR/JPY and EUR/USD cross, same fixing time) or Fed H.10 `DEXJPUS` | Spot rate | **U**: neither is in the DB |

Currency spot series exclude the interest differential. A funded long-EUR position earns spot change plus the EUR deposit rate,
and its excess over the USD bill equals spot plus (EUR rate minus USD rate). EUR and JPY deposit rates are not in the DB, so a
carry-inclusive excess return **cannot** be built. Report spot "price return" only, in the separate index panel, and never subtract the
USD bill from a spot series.

### 3.3 Unverified items blocking index approval

1. Exact BCOM (or GSCI) sub-index identities, tickers, return types, launch and backfill dates.
2. A licence-clear data source and a central-ingestion route for each (provider file, adapter, or paid feed). Not shown.
3. Collateral rate history for total-return indices.
4. Fed methodology document for the broad dollar index; JPY series route.

No substitute ETF or CFD is proposed.

---

## 4. Mixed ETF / index conventions: decisions to settle before final runs

Each item has a recommendation; none is applied.

| # | Question | Recommendation | Alternative |
|---|---|---|---|
| C1 | **Currency of analysis** | USD reporting (working assumption). Convert EUR and GBP lines to USD with one declared FX series per line | Local-currency returns for the six EUR classes, shown separately |
| C2 | **FX series and clock** | One convention for all conversions. Prefer an FX rate at or near the local closing time; the ECB reference (14:15 CET) precedes the London close (16:30 UK) by about three hours and the Xetra close (17:30 CET) by about three hours, creating a small non-synchronous error. State it | Fed H.10 noon rates (also non-synchronous); intraday WM 16:00 London fix (needs a licensed source) |
| C3 | **Label to return on non-US calendars** (keeps the approved one-session convention) | Label `L(t)` is known before the US open of `t` and is acted on at the **first local close at or after the US decision close** (US close `t`, 16:00 ET). London and Xetra close earlier than 16:00 ET, so that is the local close of `t+1`; the paired return runs from that close to the following local close. Document that this is one local session later than a US line. Versioned specification note required | Pair `L(t)` with the local close of `t` (earlier, more favourable to the label, conflicts with the approved timing); needs explicit owner approval and a new spec version |
| C4 | **Common dates** | A ticker's return day exists only when the local exchange is open and an FX rate is available; otherwise skip and record. Recompute the common window for the final universe (SEMI's own London history starts 8 Jan 2024; fund dates are given in the inventory) | |
| C5 | **Distributions** | Total return with reinvestment. Acc funds have none; Dist funds (including all bond funds on the list) need a verified distribution-adjusted series from the data source; do not use a price series. Record the source and ex-dates | Exclude Dist funds without a verified adjusted series |
| C6 | **Risk-free** | ETFs: excess over the prescribed USD bill conversion (guide 9) in USD terms; no hedging assumed unless the fund is a hedged share class | Local rate for EUR classes when reported in local currency |
| C7 | **Cash and collateral in indices** | ER index: no further subtraction; TR index: subtract its own collateral rate; spot/price: none (section 3). Never apply a single rule across all indices | |
| C8 | **Panels** | ETF panel (excess Sharpe) and a separate index panel with its return type printed on every row. Do not share one colour scale across incompatible definitions | One panel with a type marker (not recommended) |
| C9 | **No splicing** | A fund's own history only; no US proxy ETF or index spliced into a UCITS fund | |

---

## 5. Unresolved decisions (owner, engineer, researcher)

**Owner:** per-instrument decisions (all 38 ETFs, SSAC optional); selection of the commodity family (BCOM recommended) and the
currency series; acceptance of the circularity classes (Direct, Proxy-direct, Indirect); C3 timing note; reporting currency (C1).

**Engineer / data:** quote currency, ISIN-level mapping and first-data date for each line; a verified distribution-adjusted source for Dist funds; ingestion route
and licence for any index; USD/JPY series; FX conversion implementation and tests; early-close and non-US calendar alignment in the pairing code.

**Researcher:** the owner's decisions once given; update guide section 8 and the circularity table; keep results separate where definitions differ.

Nothing here changes the detector or its sealed run. Approval of the universe and a versioned analysis specification are
required before M6 final runs.
