# Display labels — FINAL research mapping (25 Nov 2026)

Labels name the **exposure**, not the product. Legal names, ISINs, share-class currency and benchmark detail live in the supporting [INSTRUMENT_IDENTITY_TABLE.md](INSTRUMENT_IDENTITY_TABLE.md). Using a label does not approve an instrument.

Rules: geography first, then segment, then maturity or credit quality. A currency appears only where it describes the **bond denomination** (USD or euro). **USD denomination does not mean US-only issuers**: LQDE, IHYU, SDIG and IEMB can hold non-US issuers that borrow in dollars. A factor label never claims a pure factor.

## ETF rows (ticker is small type under the label)

| ID | Ticker | Display label | Group |
|---|---|---|---|
| ETF01 | CSPX | US large-cap equities | Regional equity |
| ETF02 | R2US | US small-cap equities | Regional equity |
| ETF03 | IMEU | European equities | Regional equity |
| ETF04 | EIMI | Emerging-market equities | Regional equity |
| ETF05 | IJPA | Japan equities | Regional equity |
| ETF06 | SWDA | Developed-market equities | Regional equity |
| ETF07 | SSAC | Global equities (benchmark only) | Regional equity |
| ETF08 | EQQQ | Nasdaq-100 equities | Equity style |
| ETF09 | IWVL | Developed-market value equities | Equity style |
| ETF10 | USDV | US dividend-growth equities | Equity style |
| ETF11 | IWQU | Developed-market quality equities | Equity style |
| ETF12 | IWMO | Developed-market momentum equities | Equity style |
| ETF13 | MVOL | Developed-market low-volatility equities | Equity style |
| ETF14 | SXLK | US technology equities | Sector |
| ETF15 | SEMI | Global semiconductor equities | Sector |
| ETF16 | SXLF | US financial equities | Sector |
| ETF17 | SXLV | US health-care equities | Sector |
| ETF18 | SXLI | US industrial equities | Sector |
| ETF19 | SXLE | US energy equities | Sector |
| ETF20 | SXLB | US materials equities | Sector |
| ETF21 | SXLP | US consumer-staples equities | Sector |
| ETF22 | SXLY | US consumer-discretionary equities | Sector |
| ETF23 | SXLU | US utility equities | Sector |
| ETF24 | IUSP | US property equities | Sector |
| ETF25 | IBTS | US 1–3yr Treasuries | Government bonds |
| ETF26 | IBTM | US 7–10yr Treasuries | Government bonds |
| ETF27 | IDTL | US long-term Treasuries | Government bonds |
| ETF28 | ITPS | US inflation-linked Treasuries | Government bonds |
| ETF29 | IBGS | Euro government bonds, 1–3yr | Government bonds |
| ETF30 | IBGL | Euro government bonds, 15–30yr | Government bonds |
| ETF31 | IGLO | G7 government bonds | Government bonds |
| ETF32 | IEMB | EM government bonds, USD-denominated | Government bonds |
| ETF33 | SEML | EM government bonds, local-currency | Government bonds |
| ETF34 | LQDE | USD investment-grade corporate bonds | Corporate bonds |
| ETF36 | IHYU | USD high-yield corporate bonds | Corporate bonds |
| ETF37 | SDIG | USD short-duration corporate bonds | Corporate bonds |
| ETF35 | IEAC | Euro investment-grade corporate bonds | Corporate bonds |
| ETF38 | IS3B | Euro financial corporate bonds | Corporate bonds |
| ETF39 | EEXF | Euro non-financial corporate bonds | Corporate bonds |

Cautions that stay with the labels (print in the supporting table, not the page): EQQQ is an index-based equity exposure, not a pure growth factor. IUSP is property equity, not property debt. SXLE and SXLB are equities, not commodity prices. IMEU is Europe including the UK and Switzerland. SEML carries emerging-market currency risk although its share class is in USD. EEXF includes utilities and is not a pure industrials exposure.

## Index rows (separate panels)

| Slot | Display label | Panel (return definition) |
|---|---|---|
| Broad commodities | Broad commodity futures | Futures excess return |
| Gold | Gold futures | Futures excess return |
| Silver | Silver futures | Futures excess return |
| Industrial metals | Industrial-metal futures | Futures excess return |
| Energy | Energy futures | Futures excess return |
| Grains | Grain futures | Futures excess return |
| Softs | Soft-commodity futures | Futures excess return |
| Livestock | Livestock futures | Futures excess return |
| USD | US dollar vs broad basket | Spot, descriptive only |
| EUR | Euro vs US dollar | Spot, descriptive only |
| JPY | Yen vs US dollar | Spot, descriptive only |

## Overlap flags the report must print

- CSPX overlaps SWDA and SSAC (it is inside both). EIMI overlaps SSAC but **not** SWDA or CSPX. SSAC is approximately SWDA plus EIMI.
- EQQQ, SXLK and SEMI overlap in mega-cap technology; EQQQ also overlaps CSPX.
- IWVL, IWQU, IWMO and MVOL overlap SWDA and each other.
- IBTM and IDTL share Treasury duration risk. LQDE, IHYU and SDIG share US-dollar credit risk. IEAC, IS3B and EEXF overlap each other.
- The Treasury, TIPS and credit rows overlap detector inputs (see the circularity map).
- Non-USD lines (IMEU, IJPA, SEML, the euro bond rows) carry currency exposure in a USD report.
