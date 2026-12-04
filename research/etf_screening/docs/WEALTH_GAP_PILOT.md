# Wealth-gap pilot (research question 1): first results and data status

Prepared 2 December 2026. **Exploratory pilot, not a validated study.** Only the two pairs whose NAV history we already hold were
analysed. Nothing was written to MacroDB. Code: `research/etf_screening/wealth_gap_pilot.py`. Raw output:
`data/etf_screening/processed/wealth_gap_pilot_<stamp>/results.json` (git-ignored).

## Method

- Total-return series from issuer NAV: accumulating classes use NAV (SWDA, XDWD 1C, CSPX); Vanguard VUSA uses the reader's
  distribution-reinvested series. All four are USD, so the relative gap does not depend on a GBP investor's currency.
- Common dealing days only. Annualised difference = log wealth ratio over the overlap divided by years.
- Wealth per £100,000 = £100,000 times each fund's cumulative growth; the gap is the difference. Both funds are in the same
  currency, so the percentage gap carries over to a GBP investor.
- Persistence: rolling 1- and 3-year windows, calendar years and two halves of the sample.
- Ex-ante: at each month-end, what a fee rule and a trailing 3-year rule would have predicted for the next 12 months.

## Results

| Pair | Window | A | B | Annualised A minus B | Wealth per £100,000 | Gap |
| --- | --- | --- | --- | --- | --- | --- |
| MSCI World: SWDA v XDWD | 22 Jul 2014 to 30 Nov 2026 (12.4 years) | 10.24% a year | 10.19% a year | **+4.6bp** | £333,579 v £331,670 | **£1,909** (0.6% of terminal wealth) |
| S&P 500: CSPX v VUSA | 18 Nov 2014 to 30 Nov 2026 (12.0 years) | 12.75% a year | 12.75% a year | **+0.6bp** | £423,907 v £423,605 | **£303** |

**Persistence.**
- SWDA v XDWD: SWDA ahead in 53% of rolling 1-year and 62% of rolling 3-year windows, and in 7 of 13 calendar years. The gap is front-loaded: +8.8bp a
  year in the first half, +0.5bp in the second. Rolling 3-year range −12 to +62bp.
- CSPX v VUSA: CSPX ahead in 68% of rolling 1-year and 77% of rolling 3-year windows, but the average margin is under 3bp, and 8 of 13 calendar years.

**Ex-ante (could the better fund have been named in advance?)**
- Fee rule (SWDA 0.20% v XDWD 0.12%): the cheaper fund was ahead in only 50.5% of 101 windows and the average forward gap following it was
  −0.4bp. The fee told us nothing. CSPX and VUSA charge the same fee (0.07%).
- Trailing 3-year winner: 53.5% (SWDA/XDWD) and 55.7% (CSPX/VUSA) hit rates, an average edge of +0.6bp and +0.3bp. Close to a coin flip.
- Existing scorecard: it rates XDWD (4.75) above SWDA (4.50) and ties CSPX and VUSA (5.00 each). The realised 12-year result favoured SWDA. The
  scorecard cannot be tested historically because its inputs include data up to November 2026 (look-ahead), so this is an ex-post
  comparison only.

**Ex-post v ex-ante.** The ex-post gaps above are real in the data but small. The ex-ante value, the average gain from choosing by
fee or past performance, is about zero (−0.4 to +0.6bp a year) in both pairs. So no achievable edge appears here.

## What this does and does not show

- For two physical, plain-vanilla funds on very large indices, the realised gap is a few basis points a year. That is likely the
  low end of the range. Synthetic funds, emerging-market, bond and credit funds are where the larger gaps should be, and none of
  those have been analysed yet.
- Two pairs and no inference: there are no confidence intervals, and rolling windows overlap heavily.

## Data limitations

- **NAV, not tradable price.** No spreads, premium or discount, or trading costs. An investor buys at the market price.
- **Fees are current figures** held constant. XDWD's all-in fee and SWDA's TER may have changed over the 12 years; not checked.
- **Valuation-time differences** between issuers could add small noise. The daily relative move between SWDA and XDWD has a
  standard deviation of 1.0bp and none over 50bp. CSPX v VUSA has a standard deviation of 2.1bp, with **two days over 50bp** (largest
  66bp on 6 Apr 2015): not investigated.
- **Survivorship:** all funds still exist. Closed funds are not in the sample.
- **Start of series:** CSPX NAV starts 19 May 2010, SWDA 25 Sep 2009, XDWD 22 Jul 2014, VUSA 18 Nov 2014. The pair windows are set by the later fund.
- **Benchmark equivalence verified from issuer documents** (below).
- Each hurdle for the six new funds and for SPXS and MXWO is unmet: **no NAV history is held** (see below).

## Benchmark equivalence

| Group | Fund | Benchmark and return type | Evidence |
| --- | --- | --- | --- |
| S&P 500 | CSPX | S&P 500, net total return | iShares VII prospectus: "net total return performance of the Benchmark Index (being the S&P 500 Index)" |
| | VUSA | S&P 500 Net Total Return (SPTR500N) | Vanguard factsheet |
| | SPXS | S&P 500, net total return | Invesco factsheet and KIID |
| | SPY5 | S&P 500 (net TR, SPTR500N) | State Street factsheet |
| | 500U | S&P 500 Net Total Return (SPTR500N) | Amundi page |
| | I500 | S&P 500, **return type not confirmed** | iShares Italian factsheet |
| MSCI World | SWDA | MSCI World Net TR | iShares KIID |
| | XDWD | MSCI World Net TR | Xtrackers factsheet |
| | MXWO | MSCI World net TR (NDDUWI) | Invesco factsheet |
| | SWRD | MSCI World net TR (NDDUWI) | State Street factsheet |
| | HMWA | MSCI World Net (100%) | HSBC factsheet |
| | MWRU | MSCI World Net TR USD (NDDUWI) | Amundi page and factsheet |
| UK gilts | IGLT, GILS | FTSE Actuaries UK Conventional Gilts All Stocks (TR) | iShares and Amundi factsheets |
| US Treasury 7-10 | TRSX, US71 | Bloomberg 7-10 Year Treasury (LT09TRUU, TR) | State Street and Amundi factsheets |
| | IBTM | ICE US Treasury 7-10 Year | iShares: no strict peer, a near match only |

## Missing for the rest of Tier 1 (nothing is estimated)

| Fund | Group | Daily NAV history held? | What is needed |
| --- | --- | --- | --- |
| SPXS, MXWO | S&P 500, MSCI World | No (Invesco publishes none that we found) | Ask Invesco, or use market-price data from Yahoo, labelled as such |
| SPY5, SWRD, ACWD | State Street | No | Product page "NAV history" download (same type as the existing `navhist-emea-en-<ticker>-gy.xlsx`) and, for SPY5, the distribution history |
| HMWA | HSBC | No | NAV and, to confirm Acc, distribution history from HSBC |
| MWRU, 500U, GILS, US71 | Amundi | No | Amundi product page NAV history download; for GILS and US71 the distribution history |
| I500 | iShares | No | iShares product page data file; and confirm a London line |
| TRSX | State Street | No | NAV history and distribution history (Dist class) |

MacroDB holds London-line market prices (Yahoo) for only three Tier 1 funds, CSPX, SWDA and IBTM. Nothing new will be written there until
a series is verified against NAV.
