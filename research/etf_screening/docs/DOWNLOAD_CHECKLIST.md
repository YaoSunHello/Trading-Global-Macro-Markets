# ETF screening: manual download checklist (51 ETFs)

Prepared 1 December 2026. Folders are under `data/etf_screening/inbox/<ISIN>_<ticker>/`.
`data/` is not tracked by Git, so back the files up separately and do not redistribute them.

## What to save for each ETF

Keep the original file names. The folder identifies the ETF.

| Priority | File | Supplies |
| --- | --- | --- |
| 1 | Latest factsheet (PDF) | Fee, fund size, benchmark, inception, reported fund and benchmark returns |
| 1 | NAV and distribution history (XLS or CSV), longest available | Tracking |
| 1 | Benchmark history, if the site offers it (often a column in the same file) | Tracking |
| 1 | Full holdings (CSV or XLS) | Fit and concentration |
| 2 | KID or KIID (PDF) | Charges, structure, objective |
| 2 | Product page printed to PDF | Replication, domicile, securities lending, spread, premium/discount |

Once per issuer umbrella, in `data/etf_screening/inbox/_umbrella/<issuer>/`: prospectus and latest annual report.

If a file is not offered, add a text file `missing.txt` in that folder saying which one. Do not substitute
price history for NAV. If a link shows a different ISIN, stop and note it in `missing.txt`.

## Link status

- The first 39 links come from the project inventory (recorded 25 November 2026).
- The last 11 were found by web search today. Neither set was opened and checked while preparing this list.
- Where the source is a factsheet, search the ISIN on the issuer's site to reach the data downloads.

## Progress (checked 1 December 2026)

`[x]` core files saved and checked. `[~]` saved but missing core data. `[ ]` not started.
48 done, 3 partial, 0 to go.

| Ticker | Gap |
| --- | --- |
| SPXS | Daily NAV history, swap basket constituents, annual report |
| XEON | Note: benchmark and index level reset on 30 Nov 2023; do not compute a return across that day |
| IBTM | Factsheet (optional) |
| IJPA, SWDA, IGLO, SGIL, SEML, IEAC, EEXF | Prospectus for iShares III plc, once for all |
| IWVL, IWQU, IWMO, SEMI, IDTL, SDIG | Annual report for iShares IV plc, once for all |
| USDV | No daily index history (reported returns only) |
| State Street funds | No daily index history offered so far: reported returns only |
| SPYI | Note: 25-for-1 share split between 20 and 23 February 2026; NAV history is not adjusted |
| EQQQ | Daily NAV history; annual report for Invesco Markets III plc (the prospectus in `_umbrella/invesco/` covers the fund details) |
| MXWO | Fund supplement, daily NAV history, annual report for Invesco Markets plc (prospectus is in the SPXS folder) |
| IJPA | Note: the iShares page shows ticker SJPA, same ISIN |
| SGIL | Note: the page shows ticker IGIL, same ISIN |
| IEMB | Note: the page shows ticker SEMB, same ISIN |
| IHYU | Note: the page shows ticker SHYU, same ISIN |

For the remaining iShares funds the factsheet is optional.

**Downloads closed on 1 December 2026.** The owner chose to skip what was still outstanding, so treat
these as not collected: iShares III plc prospectus; iShares IV plc annual report; annual reports for
Invesco Markets plc (only the interim to 31 May 2026 is saved) and Invesco Markets III plc; SPXS swap
basket; MXWO fund supplement; daily NAV history for SPXS, EQQQ and MXWO.

## Pilot: do these five first, then pause

| Done | Ticker | ISIN | Name | Segment | Source | Save to |
| --- | --- | --- | --- | --- | --- | --- |
| [x] | CSPX | IE00B5BMR087 | iShares Core S&P 500 UCITS ETF USD (Acc) | EQ-US-LARGE | [page](https://www.ishares.com/uk/individual/en/products/253743/) | [folder](../../../data/etf_screening/inbox/IE00B5BMR087_CSPX/) |
| [x] | R2US | IE00BJ38QD84 | State Street SPDR Russell 2000 U.S. Small Cap UCITS ETF (Acc) | EQ-US-SMALL | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/state-street-spdr-russell-2000-us-small-cap-ucits-etf-acc-zprr-gy) | [folder](../../../data/etf_screening/inbox/IE00BJ38QD84_R2US/) |
| [x] | VUSA | IE00B3XXRP09 | Vanguard S&P 500 UCITS ETF (Dist) | EQ-US-LARGE | [page](https://www.vanguard.co.uk/professional/product/etf/equity/9503/IE00B3XXRP09) | [folder](../../../data/etf_screening/inbox/IE00B3XXRP09_VUSA/) |
| [~] | SPXS | IE00B3YCGJ38 | Invesco S&P 500 UCITS ETF (Acc), synthetic | EQ-US-LARGE | [page](https://www.invesco.com/uk/en/financial-products/etfs/invesco-sp-500-ucits-etf-acc.html) | [folder](../../../data/etf_screening/inbox/IE00B3YCGJ38_SPXS/) |
| [x] | XEON | LU0290358497 | Xtrackers II EUR Overnight Rate Swap UCITS ETF 1C | MM-EUR | [page](https://etf.dws.com/en/LU0290358497-eur-overnight-rate-swap-ucits-etf-1c/) | [folder](../../../data/etf_screening/inbox/LU0290358497_XEON/) |

## Remaining 45

| Done | Ticker | ISIN | Name | Segment | Source | Save to |
| --- | --- | --- | --- | --- | --- | --- |
| [x] | IMEU | IE00B1YZSC51 | iShares Core MSCI Europe UCITS ETF EUR (Dist) | EQ-EUROPE | [page](https://www.ishares.com/uk/individual/en/products/251860/) | [folder](../../../data/etf_screening/inbox/IE00B1YZSC51_IMEU/) |
| [x] | EIMI | IE00BKM4GZ66 | iShares Core MSCI EM IMI UCITS ETF USD (Acc) | EQ-EM-ALLCAP | [page](https://www.ishares.com/uk/individual/en/products/264659/) | [folder](../../../data/etf_screening/inbox/IE00BKM4GZ66_EIMI/) |
| [x] | IJPA | IE00B4L5YX21 | iShares Core MSCI Japan IMI UCITS ETF USD (Acc) | EQ-JAPAN | [page](https://www.ishares.com/uk/individual/en/products/251867/) | [folder](../../../data/etf_screening/inbox/IE00B4L5YX21_IJPA/) |
| [x] | SWDA | IE00B4L5Y983 | iShares Core MSCI World UCITS ETF USD (Acc) | EQ-DM-LMC | [page](https://www.ishares.com/uk/individual/en/products/251882/) | [folder](../../../data/etf_screening/inbox/IE00B4L5Y983_SWDA/) |
| [x] | SSAC | IE00B6R52259 | iShares MSCI All Country World UCITS ETF USD (Acc) | EQ-GLOBAL-LMC | [page](https://www.ishares.com/uk/individual/en/products/251850/) | [folder](../../../data/etf_screening/inbox/IE00B6R52259_SSAC/) |
| [~] | EQQQ | IE0032077012 | Invesco EQQQ NASDAQ-100 UCITS ETF Dist | EQ-US-NASDAQ100 | [page](https://www.invesco.com/uk/en/financial-products/etfs/invesco-eqqq-nasdaq-100-ucits-etf-dist.html) | [folder](../../../data/etf_screening/inbox/IE0032077012_EQQQ/) |
| [x] | IWVL | IE00BP3QZB59 | iShares Edge MSCI World Value Factor UCITS ETF USD (Acc) | STY-GLOBAL-VALUE | [page](https://www.ishares.com/uk/individual/en/products/270048/) | [folder](../../../data/etf_screening/inbox/IE00BP3QZB59_IWVL/) |
| [x] | USDV | IE00B6YX5D40 | State Street SPDR S&P U.S. Dividend Aristocrats UCITS ETF (Dist) | STY-US-DIVIDEND | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/state-street-spdr-sp-us-dividend-aristocrats-ucits-etf-dist-spyd-gy) | [folder](../../../data/etf_screening/inbox/IE00B6YX5D40_USDV/) |
| [x] | IWQU | IE00BP3QZ601 | iShares Edge MSCI World Quality Factor UCITS ETF USD (Acc) | STY-GLOBAL-QUALITY | [page](https://www.ishares.com/uk/individual/en/products/270054/) | [folder](../../../data/etf_screening/inbox/IE00BP3QZ601_IWQU/) |
| [x] | IWMO | IE00BP3QZ825 | iShares Edge MSCI World Momentum Factor UCITS ETF USD (Acc) | STY-GLOBAL-MOMENTUM | [page](https://www.ishares.com/uk/individual/en/products/270051/) | [folder](../../../data/etf_screening/inbox/IE00BP3QZ825_IWMO/) |
| [x] | MVOL | IE00B8FHGS14 | iShares Edge MSCI World Minimum Volatility UCITS ETF USD (Acc) | STY-GLOBAL-MINVOL | [page](https://www.ishares.com/uk/individual/en/products/251382/) | [folder](../../../data/etf_screening/inbox/IE00B8FHGS14_MVOL/) |
| [x] | SXLK | IE00BWBXM948 | State Street SPDR S&P U.S. Technology Select Sector UCITS ETF (Acc) | SEC-US-TECH | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/spdr-sp-us-technology-select-sector-ucits-etf-acc-zpdt-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXM948_SXLK/) |
| [x] | SEMI | IE000I8KRLL9 | iShares MSCI Global Semiconductors UCITS ETF USD (Acc) | SEC-GL-SEMI | [page](https://www.ishares.com/uk/individual/en/products/319084/) | [folder](../../../data/etf_screening/inbox/IE000I8KRLL9_SEMI/) |
| [x] | SXLF | IE00BWBXM500 | State Street SPDR S&P U.S. Financials Select Sector UCITS ETF (Acc) | SEC-US-FIN | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/spdr-sp-us-financials-select-sector-ucits-etf-acc-zpdf-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXM500_SXLF/) |
| [x] | SXLV | IE00BWBXM617 | State Street SPDR S&P U.S. Health Care Select Sector UCITS ETF (Acc) | SEC-US-HEALTH | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/spdr-sp-us-health-care-select-sector-ucits-etf-acc-zpdh-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXM617_SXLV/) |
| [x] | SXLI | IE00BWBXM724 | State Street SPDR S&P U.S. Industrials Select Sector UCITS ETF (Acc) | SEC-US-IND | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/spdr-sp-us-industrials-select-sector-ucits-etf-acc-zpdi-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXM724_SXLI/) |
| [x] | SXLE | IE00BWBXM492 | State Street SPDR S&P U.S. Energy Select Sector UCITS ETF (Acc) | SEC-US-ENERGY | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/spdr-sp-us-energy-select-sector-ucits-etf-acc-zpde-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXM492_SXLE/) |
| [x] | SXLB | IE00BWBXM831 | State Street SPDR S&P U.S. Materials Select Sector UCITS ETF (Acc) | SEC-US-MAT | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/spdr-sp-us-materials-select-sector-ucits-etf-acc-zpdm-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXM831_SXLB/) |
| [x] | SXLP | IE00BWBXM385 | State Street SPDR S&P U.S. Consumer Staples Select Sector UCITS ETF (Acc) | SEC-US-STAPLES | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/funds/spdr-sp-us-consumer-staples-select-sector-ucits-etf-acc-zpds-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXM385_SXLP/) |
| [x] | SXLY | IE00BWBXM278 | State Street SPDR S&P U.S. Consumer Discretionary Select Sector UCITS ETF (Acc) | SEC-US-DISCR | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/spdr-sp-us-consumer-discretionary-select-sector-ucits-etf-acc-zpdd-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXM278_SXLY/) |
| [x] | SXLU | IE00BWBXMB69 | State Street SPDR S&P U.S. Utilities Select Sector UCITS ETF (Acc) | SEC-US-UTIL | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/spdr-sp-us-utilities-select-sector-ucits-etf-acc-zpdu-gy) | [folder](../../../data/etf_screening/inbox/IE00BWBXMB69_SXLU/) |
| [x] | IUSP | IE00B1FZSF77 | iShares US Property Yield UCITS ETF USD (Dist) | SEC-US-REIT | [page](https://www.ishares.com/uk/individual/en/products/251803/) | [folder](../../../data/etf_screening/inbox/IE00B1FZSF77_IUSP/) |
| [x] | IBTS | IE00B14X4S71 | iShares $ Treasury Bond 1-3yr UCITS ETF USD (Dist) | GOV-US-1-3 | [page](https://www.ishares.com/uk/individual/en/products/251715/) | [folder](../../../data/etf_screening/inbox/IE00B14X4S71_IBTS/) |
| [x] | IBTM | IE00B1FZS798 | iShares $ Treasury Bond 7-10yr UCITS ETF USD (Dist) | GOV-US-7-10 | [page](https://www.ishares.com/uk/individual/en/products/251716/) | [folder](../../../data/etf_screening/inbox/IE00B1FZS798_IBTM/) |
| [x] | IDTL | IE00BSKRJZ44 | iShares $ Treasury Bond 20+yr UCITS ETF USD (Dist) | GOV-US-20P | [page](https://www.ishares.com/uk/individual/en/products/272124/) | [folder](../../../data/etf_screening/inbox/IE00BSKRJZ44_IDTL/) |
| [x] | ITPS | IE00B1FZSC47 | iShares $ TIPS UCITS ETF USD (Acc) | IL-US | [page](https://www.ishares.com/uk/individual/en/products/251714/) | [folder](../../../data/etf_screening/inbox/IE00B1FZSC47_ITPS/) |
| [x] | IBGS | IE00B14X4Q57 | iShares € Govt Bond 1-3yr UCITS ETF EUR (Dist) | GOV-EUR-1-3 | [page](https://www.ishares.com/uk/individual/en/products/251733/) | [folder](../../../data/etf_screening/inbox/IE00B14X4Q57_IBGS/) |
| [x] | IBGL | IE00B1FZS913 | iShares € Govt Bond 15-30yr UCITS ETF EUR (Dist) | GOV-EUR-15-30 | [page](https://www.ishares.com/uk/individual/en/products/251735/) | [folder](../../../data/etf_screening/inbox/IE00B1FZS913_IBGL/) |
| [x] | IGLO | IE00B3F81K65 | iShares Global Govt Bond UCITS ETF USD (Dist) | GOV-G7-ALL | [page](https://www.ishares.com/uk/individual/en/products/251753/) | [folder](../../../data/etf_screening/inbox/IE00B3F81K65_IGLO/) |
| [x] | IEMB | IE00B2NPKV68 | iShares J.P. Morgan $ EM Bond UCITS ETF USD (Dist) | GOV-EM-USD | [page](https://www.ishares.com/uk/individual/en/products/251824/) | [folder](../../../data/etf_screening/inbox/IE00B2NPKV68_IEMB/) |
| [x] | SEML | IE00B5M4WH52 | iShares J.P. Morgan EM Local Govt Bond UCITS ETF USD (Dist) | GOV-EM-LOCAL | [page](https://www.ishares.com/uk/individual/en/products/251724/) | [folder](../../../data/etf_screening/inbox/IE00B5M4WH52_SEML/) |
| [x] | LQDE | IE0032895942 | iShares $ Corp Bond UCITS ETF USD (Dist) | CR-USD-IG | [page](https://www.ishares.com/uk/individual/en/products/251832/) | [folder](../../../data/etf_screening/inbox/IE0032895942_LQDE/) |
| [x] | IEAC | IE00B3F81R35 | iShares Core € Corp Bond UCITS ETF EUR (Dist) | CR-EUR-IG | [page](https://www.ishares.com/uk/individual/en/products/251726/) | [folder](../../../data/etf_screening/inbox/IE00B3F81R35_IEAC/) |
| [x] | IHYU | IE00B4PY7Y77 | iShares $ High Yield Corp Bond UCITS ETF USD (Dist) | CR-USD-HY | [page](https://www.blackrock.com/uk/professionals/en/products/251833/ishares-high-yield-corp-bond-ucits-etf) | [folder](../../../data/etf_screening/inbox/IE00B4PY7Y77_IHYU/) |
| [x] | SDIG | IE00BCRY5Y77 | iShares $ Short Duration Corp Bond UCITS ETF USD (Dist) | CR-USD-IG-SHORT | [page](https://www.ishares.com/uk/individual/en/products/258126/) | [folder](../../../data/etf_screening/inbox/IE00BCRY5Y77_SDIG/) |
| [x] | IS3B | IE00B87RLX93 | iShares € Corp Bond Financials UCITS ETF EUR (Dist) | CR-EUR-FIN | [page](https://www.blackrock.com/uk/professionals/en/products/253273/ishares-corp-bond-financials-ucits-etf-eur-dist-is3b) | [folder](../../../data/etf_screening/inbox/IE00B87RLX93_IS3B/) |
| [x] | EEXF | IE00B4L5ZG21 | iShares € Corp Bond ex-Financials UCITS ETF EUR (Dist) | CR-EUR-NONFIN | [page](https://www.ishares.com/uk/individual/en/products/251729/) | [folder](../../../data/etf_screening/inbox/IE00B4L5ZG21_EEXF/) |
| [x] | VWRP | IE00BK5BQT80 | Vanguard FTSE All-World UCITS ETF (Acc) | EQ-GLOBAL-LMC | [page](https://www.vanguard.co.uk/professional/product/etf/equity/9679/IE00BK5BQT80) | [folder](../../../data/etf_screening/inbox/IE00BK5BQT80_VWRP/) |
| [x] | SPYI | IE00B3YLTY66 | SPDR MSCI ACWI IMI UCITS ETF (Acc) | EQ-GLOBAL-ALLCAP | [page](https://www.ssga.com/uk/en_gb/institutional/etfs/funds/spdr-msci-acwi-imi-ucits-etf-spyi-gy) | [folder](../../../data/etf_screening/inbox/IE00B3YLTY66_SPYI/) |
| [x] | XDWD | IE00BJ0KDQ92 | Xtrackers MSCI World UCITS ETF 1C | EQ-DM-LMC | [page](https://etf.dws.com/en-gb/IE00BJ0KDQ92-msci-world-ucits-etf-1c/) | [folder](../../../data/etf_screening/inbox/IE00BJ0KDQ92_XDWD/) |
| [x] | IGLT | IE00B1FZSB30 | iShares Core UK Gilts UCITS ETF | GOV-GBP-ALL | [page](https://www.ishares.com/uk/individual/en/products/251806/ishares-uk-gilts-ucits-etf) | [folder](../../../data/etf_screening/inbox/IE00B1FZSB30_IGLT/) |
| [x] | INXG | IE00B1FZSD53 | iShares GBP Index-Linked Gilts UCITS ETF | IL-GBP | [page](https://www.ishares.com/uk/individual/en/products/251717/ishares-indexlinked-gilts-ucits-etf) | [folder](../../../data/etf_screening/inbox/IE00B1FZSD53_INXG/) |
| [x] | SGIL | IE00B3B8PX14 | iShares Global Inflation Linked Govt Bond UCITS ETF | IL-GLOBAL | [page](https://www.blackrock.com/uk/individual/products/251746/ishares-global-inflation-linked-government-bond-ucits-etf) | [folder](../../../data/etf_screening/inbox/IE00B3B8PX14_SGIL/) |
| [x] | IHYG | IE00B66F4759 | iShares EUR High Yield Corp Bond UCITS ETF | CR-EUR-HY | [page](https://www.ishares.com/uk/institutional/en/products/251843/ishares-high-yield-corp-bond-ucits-etf-ihyg) | [folder](../../../data/etf_screening/inbox/IE00B66F4759_IHYG/) |
| [x] | IUCM | IE00BDDRF478 | iShares S&P 500 Communication Sector UCITS ETF | SEC-US-COMM | [page](https://www.ishares.com/uk/individual/en/products/304659/ishares-s-p-500-communication-sector-ucits-etf) | [folder](../../../data/etf_screening/inbox/IE00BDDRF478_IUCM/) |
| [~] | MXWO | IE00B60SX394 | Invesco MSCI World UCITS ETF Acc, synthetic (added 1 Dec 2026) | EQ-DM-LMC | [page](https://www.invesco.com/uk/en/financial-products/etfs/invesco-msci-world-ucits-etf-acc.html) | [folder](../../../data/etf_screening/inbox/IE00B60SX394_MXWO/) |
