# Distribution, cash and identity record (final implementation record)

Status: research measurement record aligned to the owner's decision "Proceed with the partial 35-ETF report". It is not an investment approval. It changes no rank, price or label, and it adds no new metric. Method: frozen v1.1 to v1.3 plus M1 only, with none of the B filters or ties.

## 1. Distribution check (event comparison only; details in `DISTRIBUTION_VERIFICATION_V1.json`)
| ID | Line | Result |
|---|---|---|
| ETF27 | IDTL | 23 of 23 events match |
| ETF31 | IGLO | 27 match; 1 amount differs (2014-05-21, Yahoo +7.8%) |
| ETF32 | IEMB | **Event mismatch**: 79 of 166 Yahoo amounts are 0.70 to 0.84 of the issuer amount, 2017-07-13 to 2024-05-16 |
| ETF34 | LQDE | 54 match; 1 date shift |
| ETF36 | IHYU | 29 match; 1 date shift |
| ETF37 | SDIG | 51 match; 1 date shift |

- Issuer amounts are USD. The one-day Yahoo date shifts fall on US holidays.
- Yahoo's dividend history for LQDE, IHYU, IGLO and IEMB starts in 2013. The issuer tables go back further.
- **IEMB warning (event-only):** the size of the ratios is similar to 1/GBPUSD, so the event currency may differ. That is an untested inference. I did not test it, and I draw no conclusion about the direction or size of any effect on adjusted close.
- This check compares dividend events only. It verifies no adjustment arithmetic. No price or rank was altered and nothing is re-ranked.

## 2. Cash series: final implementation record
Original ingestion and availability are retained. Historical availability reconstructed from them is non-PIT. A genuine release time is the later of the original actual release and the conservative rule below, never earlier.

| Currency | Series | Raw rows imported | Day count | Conservative availability |
|---|---|---|---|---|
| GBP | SONIA (FRED `IUDSOIA`) | 7,798 | ACT/365 | **Second London business day, noon.** The BoE publishes SONIA at 09:00 on the next London business day. The free public database has it from 10:00 on the following working day. |
| EUR to 2021-12-31 | EONIA (ECB) | 5,890 | ACT/360 | **Next TARGET business day, noon Berlin** |
| EUR from 2022-01-01 | €STR (ECB) | 1,832 | ACT/360 | **Next TARGET business day, noon Berlin** |

- The next-ET-midnight rule is not used for these series. Over a weekend it could pre-date the Monday €STR publication.
- At each native interval start use the latest fixing strictly before that start. Use only quotes already available at that start.
- An interval that crosses a new year is split, with calendar-day accrual by day. EONIA applies through 2021-12-31 and €STR from 2022-01-01. Use only the quotes known at the interval start (the late-2021 €STR warm history is retained).
- Cash currency follows the line's quote currency (Yahoo metadata). IEAC.L (EUR on the LSE) takes EUR. IBGS.L and IBGL.L (euro funds on GBP lines) take GBP. IS3B.DE takes EUR.
- Disclose the EONIA step (+8.5bp over €STR from 2019-10-02) and the overnight versus 3-month-bill tenor mismatch.

## 3. Identities and the measured set
**Owner decision: partial 35-ETF report.** 35 verified measured lines: the original 23 USD lines plus 12 verified non-USD lines. Ranking eligibility remains cell-specific under M1 (250 unique governing label sessions plus 3 episodes), so not all 35 are ranked in every cell. EQQQ (ETF08), SEML (ETF33) and EEXF (ETF39) are withheld and unranked, because their issuer identity was not verified (see `ACTUAL_SOURCE_IDENTITY_REVIEW.json`).

Verified non-USD lines (issuer ISIN, exchange, ticker and line currency checked): IMEU, SWDA, SEMI, IUSP, IBTS, IBTM, ITPS, IBGS, IBGL, IEAC, IS3B and USDV.
- **USDV** is `verified_line_listing_start_null`. It counts as a verified identity, but its London listing start stays null and is never inferred from fund inception or Yahoo's first-trade date.
- Verified listing starts: IMEU 2007-07-09; SWDA 2009-09-28; SEMI 2024-01-08; IUSP 2006-11-03; IBTS 2006-06-02; IBTM and ITPS 2006-12-11; IBGS 2006-06-05; IBGL 2006-12-08; IEAC 2009-03-09; IS3B 2013-07-29.
- Raw rows before the listing start are dropped for SWDA, SEMI, IEAC and IS3B. The effective start is the later of the verified listing start and the first real source row. Yahoo's `firstTradeDate` is not a listing date.
- Unit scales come from Yahoo metadata (GBp divisor 100 for IMEU, SWDA, IUSP). Unrelated sibling lines (IWDA, IDUP, ISEU, UDVD and similar) are not used.
- SEMI is a short history (line from 2024-01-08), so under the 250-session rule it will leave several regime cells unranked.

## 4. Circularity record (eight ETFs, one record)
Supporting sensitivities only, shown with a dagger. They never filter or re-order the primary M1 ranking.
- **Direct:** ETF01, ETF21 and ETF22.
- **Proxy-direct:** ETF08, ETF26, ETF27, ETF34 and ETF36.
- ETF28 stays indirect and has no dagger.
- ETF08 (EQQQ) is withheld and unranked, so its class is recorded but unused in this report.
- The owner mandated ETF21 and ETF22 as direct. Earlier I called them indirect on a line-identity view, and I defer to the owner.
