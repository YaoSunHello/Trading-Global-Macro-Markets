# Comparison ETFs: verified leads and what to download (Yahoo is the primary price source)

Updated 2 December 2026. Purpose: research question 1, "same exposure: how much wealth does a better ETF add?"

**Verification status.** "Factsheet" means the issuer's own October 2026 factsheet was read for the exact benchmark,
share-class ISIN, inception and fee. "Page only" means an issuer web page was read but no factsheet text. "Unconfirmed" means
no issuer document was readable. Nothing here has been compared with Yahoo symbols yet. A fund passes only after step 2 below.

## What Yahoo covers and what you download

Yahoo (via MacroDB) supplies price and total-return history and volume, so the wealth comparison does not need NAV files.
The downloads identify and describe the fund. Keep original file names.

| Priority | File | Why it is needed |
| --- | --- | --- |
| 1 | Latest factsheet (PDF) | Fee, fund size, benchmark and return type, inception, replication, reported returns |
| 1 | KID or KIID (PDF) | Ongoing charge, objective, structure |
| 1 | Product page printed to PDF | Confirms ISIN, share class, Acc or Dist, domicile, securities lending, listing table |
| 2 | Full holdings (CSV or XLS) | Confirms the exposure matches the existing fund (Tier 1 funds only) |
| 3 | NAV history | Only a handful of funds, to test Yahoo against NAV. I will tell you which |

Not needed now: prospectuses and annual reports.

## Steps (per fund, about 5 minutes)

1. **Pick a fund** from the tables below. Tier 1 first.
2. **Confirm identity on the issuer's own site**: the ISIN shown on the page, the Acc or Dist class, and the **London ticker and
   trading currency** of the line you would use (the tables give leads; the page decides). If anything differs, write it in `missing.txt`.
3. **Create** `data/etf_screening/inbox/<ISIN>_<ticker>/` (ISIN first, then London ticker).
4. **Save** the factsheet, KID/KIID and the product page (print to PDF). For Tier 1 also the holdings file.
5. **Write `notes.txt`**: London ticker and currency, Yahoo symbol if visible (for example `SPY5.L`), anything odd.
6. **Tick the box** and tell me when a batch is done.

After each batch (nothing starts without you): I add confirmed funds to `etfs.yaml` as `comparison`, check the files, propose
the targeted MacroDB refresh of their Yahoo series for your approval, test Yahoo against NAV on a few funds, then draft the
question 1 study plan.

## Tier 1: verified from the issuer factsheet

Index name is as printed by the issuer. "Fund / class inception" shows both dates where the factsheet gives them.

| Done | Segment | Existing fund(s) | Candidate | Share-class ISIN | Class | Benchmark (return type) | Fund / class inception | Fee | Replication | London line(s) | Match and cautions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ ] | EQ-DM-LMC | SWDA, XDWD, MXWO | State Street SPDR MSCI World UCITS ETF | IE00BFY0GT14 | USD Acc | MSCI World Index (net TR, NDDUWI) | 28 Feb 2019 | 0.12% | Optimised sampling | SWRD USD, SWLD GBP | Same index family as SWDA. Renamed 19 Feb 2026 |
| [ ] | EQ-DM-LMC | same | HSBC MSCI World UCITS ETF | IE000UQND7H4 | USD Acc | MSCI World Net (100%) | 28 Jun 2022 | 0.15% | Physical, sample | HMWA USD | Reportable-income file lists a payout for this ISIN, odd for an Acc class: confirm |
| [ ] | EQ-DM-LMC | same | Amundi Core MSCI World UCITS ETF Acc | IE000BI8OT95 | USD Acc | MSCI World Net Total Return USD (NDDUWI) | Fund 9 Jun 2022; class 17 Jan 2024 | 0.12% | Physical | MWRU USD, MWRL GBP | Shortest history (class from Jan 2024). Page says earlier performance reflects a different strategy: ask Amundi what changed |
| [ ] | EQ-US-LARGE | CSPX, VUSA, SPXS | State Street SPDR S&P 500 UCITS ETF | IE00B6YX5C33 | USD **Dist** (quarterly) | S&P 500 Index (net TR, SPTR500N) | 19 Mar 2012 | 0.03% | Replicated | SPY5 USD, SPX5 GBP | Same index as VUSA and CSPX. Renamed 19 Feb 2026. No Acc class found |
| [ ] | EQ-US-LARGE | same | Amundi S&P 500 Swap UCITS ETF USD Acc | LU1681049018 | USD Acc | S&P 500 Net Total Return Index (SPTR500N) | Fund and class 22 Mar 2018; first NAV 2 Jul 2010 | 0.15% | Synthetic (swap) | 500U USD, 500G GBp | Sub-fund base currency is EUR. History before 2018 belongs to a predecessor: use 2018 onward |
| [ ] | EQ-US-LARGE | same | iShares S&P 500 Swap UCITS ETF USD Acc | IE00BMTX1Y45 | USD Acc | S&P 500 | Class 24 Sep 2020 | 0.05% | Synthetic (swap) | **Not shown**: the factsheet read lists only Borsa Italiana and Amsterdam (I500) | Confirm a London line exists before downloading |
| [ ] | GOV-GBP-ALL | IGLT | Amundi Core UK Government Bond UCITS ETF Dist | LU1407892592 | GBP Dist | FTSE Actuaries UK Conventional Gilts All Stocks Total Return Index | Class 13 Oct 2016; first NAV 10 Nov 2010 | 0.05% (page figure) | Physical | GILS GBP | **Same index as IGLT.** Best match in the set |
| [ ] | GOV-US-7-10 | IBTM | State Street SPDR Bloomberg 7-10 Year US Treasury UCITS ETF | IE00BYSZ5T81 | USD Dist (semi-annual) | Bloomberg U.S. 7-10 Year Treasury Bond Index (TR, LT09TRUU) | 17 Feb 2016 | 0.05% | Stratified sampling | TRSX USD | Bloomberg index, **not ICE** like IBTM: close, not identical. Renamed 19 Feb 2026. An Acc class exists (TRAX) |
| [ ] | GOV-US-7-10 | IBTM | Amundi US Treasury Bond 7-10Y UCITS ETF Dist | LU1407888053 | USD Dist | Bloomberg U.S. Treasury 7-10 Year TR (LT09TRUU; factsheet says "Bloomberg Barclays Global Aggregate US Treasuries 7-10Y") | 17 May 2016 | 0.06% | Physical | US71 USD, U71G GBp | Same Bloomberg index as the SPDR fund; not IBTM's ICE index |

## Tier 2

| Done | Segment | Existing fund(s) | Candidate | Share-class ISIN | Status | Benchmark | Inception | Fee | Cautions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ ] | EQ-GLOBAL-LMC (MSCI ACWI) | SSAC | State Street SPDR MSCI ACWI UCITS ETF | IE00B44Z5B48 | Factsheet | MSCI ACWI Index (net TR, NDUEACWF) | 13 May 2011 | 0.12% | Optimised. London ACWD USD, ACWI GBP. Old 0.40% figure is superseded. Renamed 19 Feb 2026 |
| [ ] | EQ-GLOBAL-LMC (FTSE All-World) | VWRP | Invesco FTSE All-World UCITS ETF Acc | IE000716YHJ7 | Factsheet | FTSE All-World Index (net TR, TAWNT01U) | Fund and class 26 Jun 2023 | 0.15% | Physical, sampling. London line not read |
| [ ] | EQ-GLOBAL-LMC (FTSE All-World) | VWRP | iShares FTSE All World UCITS ETF USD Acc (FTAW) | IE00097WZHZ9 | Factsheet | FTSE All-World Index (Net, AWNT01) | **7 May 2026** | 0.07% | Only about 7 months of history: too short for question 1. Dist class IE000OL3XN92 launched 5 Aug 2026 |
| [ ] | EQ-GLOBAL-LMC (FTSE All-World) | VWRP | Xtrackers FTSE All-World UCITS ETF 1C | IE000L6ZMMC4 | **Unconfirmed** (page not readable) | FTSE All-World | Unknown | 0.07% (press release) | A press release says its benchmark **changed to FTSE All-World on 16 Mar 2026**, so earlier history tracks a different index |
| [ ] | GOV-GBP-ALL | IGLT | Vanguard U.K. Gilt UCITS ETF GBP Acc (VGVA) | IE00BH04GW44 | Page only | Bloomberg Sterling Gilt Float Adjusted Index | Class 19 Feb 2019 | 0.05% | **Different index** from IGLT (Bloomberg float-adjusted vs FTSE Actuaries all stocks). Dist class VGOV IE00B42WWV65 (22 May 2012) |
| [ ] | EQ-DM-LMC | SWDA, XDWD, MXWO | UBS MSCI World UCITS ETF USD A-acc | IE00BD4TXV59 | **Unconfirmed** | MSCI World (stale Swiss page) | 7 Jun 2019 (stale page) | Conflict: 0.30% (stale page) vs 0.06% (search result) | UBS page was empty when read: needs your check |

## Gaps

- **EQ-EM-ALLCAP (EIMI, MSCI EM IMI):** no other issuer's EM IMI fund surfaced. iShares' distributing class (IE00BD45KH83) is the same
  fund. The empty segment EQ-EM-LMC could take standard MSCI EM funds, which are **not** the same index as EIMI: SPDR MSCI Emerging
  Markets (IE00B469F816, 0.18%), Xtrackers MSCI Emerging Markets 1C (IE00BTJRMP35, 0.18%) and Invesco MSCI Emerging Markets Acc
  (IE00B3DWVS88, old 0.09% figure). These are search leads only, not read from factsheets. Say if you want them added as a new
  group.
- **Vanguard VUAG (IE00BFMXXD54):** another share class of VUSA's fund: a share-class check only.
- All other segments are not searched yet.

## How history length limits the study

Question 1 can only compare funds over the period they all existed. The newest fund in each group sets the common window:
the MSCI World group from January 2024 (Amundi class) or June 2022 (HSBC); the S&P 500 group from September 2020 (iShares swap);
the gilt and Treasury groups from 2016. This is a design constraint for the study plan, not a reason to exclude funds.
