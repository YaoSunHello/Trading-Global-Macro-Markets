# eToro ETF shortlist — restart handoff

Last updated: 25 November 2026.

## Current decision

The owner wants to replace the original provisional 50-ETF performance universe
with a US-focused research universe. The owner confirmed a UK-registered eToro
account and prefers commodity and currency indices rather than ETFs. US-focused
means US market-regime framing and a USD reporting basis as a working assumption;
it does not automatically remove previously requested international exposures.
ETF candidates retain a separate UK eToro underlying-ownership eligibility check.
Research indices do not need to be purchasable on eToro. **No individual ticker has yet been selected or
approved for this replacement pool.** A UCITS candidate screen (38 main candidates + SSAC as an optional benchmark) is now
saved in [ETF_CANDIDATES.md](ETF_CANDIDATES.md), with issuer links, search tickers
and a supporting [identity inventory](ETF_CANDIDATE_INVENTORY.json). Every owner
decision and UK eToro underlying-eligibility check remains pending.
The table below is the proposed allocation
of 50 slots, not an approved ticker list. The original guide's 50 symbols are
historical candidates, not a verified eToro universe.

## Owner's screening requirements

- For ETF candidates: more than five years of actual live fund history. At this screening date,
  launch must be before 25 November 2021. Backtested index history does not count.
- For ETF candidates: buy as underlying securities on the owner's eToro account: no CFDs, no leverage.
  Exclude leveraged and inverse products from the shortlist. X1 alone does not
  prove that an eToro position is an underlying holding.
- Cover equity, government bonds, corporate bonds, commodities and currencies.
- Organise the selection into three visible columns: asset class, sub-asset class,
  selected ETF or index (ticker/identifier plus readable name). Overlapping categories are acceptable;
  store additional exposure tags in the supporting inventory.
- Five-year survival supplies a live record, not proof of tracking quality.
  Verify issuer inception and record data coverage, fees, tracking information
  and liquidity where available. Today's surviving-fund screen introduces
  survivorship bias into historical comparisons; disclose it.

## Proposed allocation — awaiting owner approval and availability checks

| Asset class | Sub-asset classes | Proposed slots |
|---|---|---:|
| Global equity — regional | US, Europe, emerging markets, Japan, global developed | 7 |
| Global equity — styles | Growth, value, high dividend, quality, momentum, minimum volatility | 6 |
| Global equity — sectors/industries | Technology, semiconductors, financials, healthcare, industrials, energy, materials, staples, discretionary, utilities, real estate | 11 |
| Government bonds | US short/intermediate/long duration, US inflation-linked, euro short/long duration, developed global, EM hard/local currency | 9 |
| Corporate bonds | USD investment grade, EUR investment grade, high yield, short duration, financial-sector debt, non-financial-sector debt | 6 |
| Commodity indices | Broad basket, gold, silver, industrial metals, energy, grains, softs, livestock | 8 |
| Currency indices | USD basket, EUR, JPY | 3 |
| **Total** | | **50** |

The owner specifically requested US/Europe/EM regional equity, growth/value/high
dividend and extensive sector coverage; US and developed/EM government duration;
corporate debt including industrials, financials and real estate; precious metals,
energy, soft commodities and livestock; and currency groups. The allocation above
is a starting proposal, not a requirement to force unavailable exposures into 50
slots. Corporate industrial/real-estate debt may need separate candidates or slot
reallocation after availability checks. Never substitute sector equities for debt.

Terminology: livestock covers cattle/hogs; soft commodities typically include
coffee, cocoa, sugar and cotton; grains form another group. Commodity and currency
products may be ETCs/ETPs rather than legally ETFs.

## Owner clarification — 25 November 2026, after restart

- Account jurisdiction: **UK**, explicitly confirmed by the owner.
- Research orientation: **US-based**, regardless of account jurisdiction.
- Commodities and currencies: prefer **indices rather than ETFs**. The proposed
  allocation therefore comprises 39 ETF slots and 11 index slots, still provisional.
- No index or ETF has yet been approved. Candidate ETF identities and inception
  dates have been screened against issuer evidence; data readiness and UK eToro
  eligibility remain unverified. UK account registration does
  not establish underlying ownership eligibility for an individual US-listed ETF.
- Working reporting convention: USD. Preserve previously requested international
  exposures until the owner changes that coverage; US focus does not by itself
  mean US exposures only.
- For indices, record provider, methodology, launch date, history start, backfilled
  periods, price/excess/total-return type and data availability. Do not apply fund
  inception or fund ownership tests to indices. Prefer live history over five
  years and flag backfilled history separately; the index history rule remains
  to be finalised when candidates are presented.
- Commodity price, futures excess-return and collateralised total-return indices
  are distinct series. Currency spot indices and carry-inclusive return indices
  are also distinct. Record the chosen definition before comparing returns or
  calculating Sharpe; avoid treating every index level as an investable return.

## Next steps for the next chat

**Current checkpoint:** owner is checking the 38 main candidates (SSAC is optional) in
[ETF_CANDIDATES.md](ETF_CANDIDATES.md). Record Approve—underlying, Disapprove,
CFD only, Not found or Unsure for each. eToro's official UK help explicitly says
US-listed ETFs are offered only as CFDs; use the UCITS search list for the
underlying-only mandate. Search identifiers are exchange tickers, not verified
eToro symbols. The list includes 38 London lines and one Xetra exception.

1. Read this file, `docs/MARKET_REGIME.md`, the latest implementation guide and
   `docs/LABEL_REVIEW.md`; inspect current artifacts because engineering may have
   progressed independently since this handoff.
2. Research US-focused ETF candidates and commodity/currency index families,
   selecting candidates without looking at regime performance. Verify ETF issuer
   information and UK eToro underlying eligibility separately; use index-provider
   methodology and data sources for the index sleeve.
3. Build the requested three-column shortlist. Keep a supporting verification
   inventory with ISIN, exchange, eToro ticker, provider/Yahoo mapping, currency,
   inception, first available data date, fund structure, replication, account
   eligibility evidence/date and source links. Currency of quotation is not
   necessarily currency exposure or currency hedging.
4. Present the candidates and coverage gaps for owner selection; then version the
   approved universe and revise guide section 8 and the circularity mapping.
5. Ingest the approved ETF/index pool centrally. Do not splice proxy fund history into an
   ETF's own live history. Recompute common-window dates for the selected pool.

**Engineering coordination:** the latest instruction in this chat is to hold
ingestion of the old performance ETF list while the replacement eToro pool is
selected. Detector-input acquisition, implementation and tests can continue.
This changes the performance universe, not the approved regime classifier.
If the old ETF list has already been ingested elsewhere, retain its data and
record it as prior candidate data rather than deleting it.

## Market-regime status at last review

Guide v1.2 and owner decisions were recorded as approved; the dependency audit
was complete. Only audit artifacts were found under `research/market_regime/`;
no detector modules, tests or diagnostic run were present at that review.
M5 in `docs/LABEL_REVIEW.md` was **AWAITING EVIDENCE**. Do not treat this as a
fresh verification on restart. Performance analysis remains after label acceptance.

One protocol issue was flagged: the 10Y yield's derived volatility is an approved
stress input, although direct yield levels/curve/USD remain context. The review's
forbidden-input check must reflect that distinction.

The desired eventual bubble heatmap uses regime columns and ticker/readable-name
rows; zero-centred red to teal-green colour for Sharpe; dot area for annualised
within-regime volatility; counts, dates, thin-cell flags and own-life/common-window
panels. See the implementation guide for exact approved analysis definitions.

## Sources consulted during preliminary screening

- [eToro ETF directory](https://www.etoro.com/discover/markets/etf)
- [eToro: what a position purchases](https://help.etoro.com/s/article/what-do-i-purchase-when-i-open-a-position-on-etoro?language=en_GB)
- [eToro: UK trading experience](https://help.etoro.com/s/article/What-is-the-eToro-trading-experience-for-UK-residents?language=en_GB)

These establish a discovery starting point and underlying-versus-CFD distinction,
not verified eligibility or inception evidence for any individual candidate.

Latest category/list revision: SWDA is developed-market equities (MSCI World);
EIMI is emerging markets; SSAC is an optional combined benchmark outside the main
list. USDV is US dividend growth/income across sectors. The main ETF list now has
38 candidates plus one optional benchmark; do not add a filler to force 50 rows.
ETF ownership eligibility and individual approvals remain pending.
