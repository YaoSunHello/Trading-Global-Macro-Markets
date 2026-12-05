# Regime-conditional asset-class performance: results (2 December 2026)

Built on the sealed market-regime run `20261125T231059Z-6fbd7372` (detector v1.2, unchanged, read-only) with the 1 December 2026 dated assessment. Script: `research/market_regime/regime_forward_study.py`; all tables are CSVs in this folder. Exploratory research, not investment advice and not approval of any fund. Returns are USD excess returns over cash (GBP/EUR lines use own-currency excess), from Yahoo adjusted prices (restated, not point-in-time), 35 funds, 7 April 2011 to 25 November 2026.

## 1. Historical regime classifications

Five regimes plus a stress flag, classified daily from market-implied growth (G), inflation (I) and stress (S) scores. Valid history: 7 April 2011 to 24 November 2026 (3,912 sessions, 107 regime episodes). Earlier sessions are warm-up, not classified.

| regime | episodes | sessions | share_pct | mean_len | median_len | max_len | stressed_share_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GOLDILOCKS | 21.0 | 1118.0 | 28.6 | 53.2 | 44.0 | 198.0 | 14.8 |
| OVERHEATING | 23.0 | 1188.0 | 30.4 | 51.7 | 30.0 | 208.0 | 10.8 |
| STAGFLATION | 23.0 | 639.0 | 16.3 | 27.8 | 22.0 | 146.0 | 45.5 |
| EARLY_RECESSION | 21.0 | 632.0 | 16.2 | 30.1 | 30.0 | 67.0 | 45.3 |
| LATE_RECESSION | 19.0 | 335.0 | 8.6 | 17.6 | 14.0 | 49.0 | 37.3 |

Regime changes between episodes (rows: from, columns: to):

| from | EARLY_RECESSION | GOLDILOCKS | LATE_RECESSION | OVERHEATING | STAGFLATION |
| --- | --- | --- | --- | --- | --- |
| EARLY_RECESSION | 0 | 2 | 16 | 0 | 2 |
| GOLDILOCKS | 9 | 0 | 2 | 9 | 1 |
| LATE_RECESSION | 5 | 13 | 0 | 0 | 1 |
| OVERHEATING | 0 | 4 | 0 | 0 | 19 |
| STAGFLATION | 7 | 2 | 1 | 13 | 0 |

**Latest assessment (1 December 2026): Early recession, stressed.** G = -0.41, I = -0.80, S = 1.70; the state has persisted since 19 November 2026 (the accepted timeline ends 24 November). It is market-implied, not an official recession call.

## 2 and 4. Asset-class performance by regime (in-regime, own-life samples)

**Mean excess return over cash, % a year** (equal-weight average of the funds in each class)

| asset_class | GOLDILOCKS | OVERHEATING | STAGFLATION | EARLY_RECESSION | LATE_RECESSION |
| --- | --- | --- | --- | --- | --- |
| Corporate bonds | 1.5 | 1.1 | -2.4 | 4.8 | 2.0 |
| Equity styles | 8.2 | 14.5 | -3.8 | 15.9 | -4.3 |
| Government bonds | -2.5 | 1.1 | 2.3 | 4.7 | -0.2 |
| Regional equity | 10.9 | 7.5 | -4.5 | 17.6 | 0.8 |
| Sectors / industries | 10.9 | 16.6 | -4.4 | 20.1 | 8.0 |

**Annualised volatility, %** (equal-weight average of the funds in each class)

| asset_class | GOLDILOCKS | OVERHEATING | STAGFLATION | EARLY_RECESSION | LATE_RECESSION |
| --- | --- | --- | --- | --- | --- |
| Corporate bonds | 4.0 | 3.5 | 5.1 | 8.8 | 5.3 |
| Equity styles | 13.1 | 13.1 | 17.1 | 20.2 | 18.1 |
| Government bonds | 10.1 | 8.8 | 11.1 | 14.5 | 11.6 |
| Regional equity | 17.9 | 15.5 | 19.4 | 23.1 | 16.9 |
| Sectors / industries | 18.7 | 19.4 | 22.7 | 27.7 | 19.9 |

**Sharpe ratio of excess return** (equal-weight average of the funds in each class)

| asset_class | GOLDILOCKS | OVERHEATING | STAGFLATION | EARLY_RECESSION | LATE_RECESSION |
| --- | --- | --- | --- | --- | --- |
| Corporate bonds | 0.46 | 0.38 | -0.48 | 0.47 | 0.38 |
| Equity styles | 0.60 | 1.14 | -0.18 | 0.79 | -0.15 |
| Government bonds | -0.27 | 0.13 | 0.10 | 0.28 | 0.09 |
| Regional equity | 0.64 | 0.50 | -0.21 | 0.78 | 0.07 |
| Sectors / industries | 0.56 | 0.88 | -0.15 | 0.68 | 0.28 |

| bucket | GOLDILOCKS | OVERHEATING | STAGFLATION | EARLY_RECESSION | LATE_RECESSION |
| --- | --- | --- | --- | --- | --- |
| Corporate bonds | 0.46 | 0.38 | -0.48 | 0.47 | 0.38 |
| Equity | 0.59 | 0.83 | -0.17 | 0.73 | 0.12 |
| Government bonds | -0.27 | 0.13 | 0.10 | 0.28 | 0.09 |

**Median drawdown within a regime episode, %** (equal-weight average of the funds in each class)

| asset_class | GOLDILOCKS | OVERHEATING | STAGFLATION | EARLY_RECESSION | LATE_RECESSION |
| --- | --- | --- | --- | --- | --- |
| Corporate bonds | -1.1 | -1.1 | -1.3 | -0.9 | -0.6 |
| Equity styles | -3.7 | -4.1 | -4.7 | -4.0 | -3.1 |
| Government bonds | -3.7 | -2.6 | -2.9 | -3.3 | -2.5 |
| Regional equity | -4.8 | -5.6 | -5.5 | -4.4 | -4.0 |
| Sectors / industries | -6.2 | -6.1 | -6.7 | -6.4 | -3.5 |

All-regime baseline (same funds, same valid sessions):

| asset_class | mean_excess_annual | volatility | sharpe |
| --- | --- | --- | --- |
| Corporate bonds | 1.36 | 5.30 | 0.25 |
| Equity styles | 8.14 | 15.88 | 0.52 |
| Government bonds | 0.75 | 11.04 | 0.07 |
| Regional equity | 7.51 | 18.47 | 0.42 |
| Sectors / industries | 10.84 | 21.33 | 0.49 |

## 3. Forward returns conditional on the regime at the start

Forward windows of 21, 63, 126 and 252 sessions starting the day after the label. Average across funds in each class of each fund's mean forward excess return over cash, %. Windows overlap heavily, so the effective sample is the number of regime episodes (shown in section 6).

**All sessions (baseline): mean forward excess return, %**

| asset_class | 1m | 3m | 6m | 12m |
| --- | --- | --- | --- | --- |
| Corporate bonds | 0.1 | 0.3 | 0.4 | 0.5 |
| Equity styles | 0.8 | 2.5 | 5.4 | 12.8 |
| Government bonds | 0.0 | 0.0 | -0.2 | -0.6 |
| Regional equity | 0.7 | 2.2 | 4.7 | 9.9 |
| Sectors / industries | 1.0 | 3.4 | 7.6 | 19.6 |

Hit rate (share of windows with positive excess return), %

| asset_class | 1m | 3m | 6m | 12m |
| --- | --- | --- | --- | --- |
| Corporate bonds | 58 | 60 | 60 | 61 |
| Equity styles | 63 | 70 | 76 | 82 |
| Government bonds | 50 | 47 | 44 | 41 |
| Regional equity | 60 | 66 | 69 | 73 |
| Sectors / industries | 60 | 66 | 69 | 77 |

Volatility inside the forward window (annualised, %) and average maximum drawdown inside it (%)

| asset_class | 3m vol | 12m vol | 3m maxdd | 12m maxdd |
| --- | --- | --- | --- | --- |
| Corporate bonds | 4.1 | 4.4 | -2.1 | -4.5 |
| Equity styles | 13.5 | 14.5 | -6.0 | -10.6 |
| Government bonds | 9.6 | 10.2 | -4.8 | -10.2 |
| Regional equity | 16.4 | 17.3 | -7.5 | -13.6 |
| Sectors / industries | 19.0 | 20.4 | -8.8 | -15.3 |

**Early recession: mean forward excess return, %**

| asset_class | 1m | 3m | 6m | 12m |
| --- | --- | --- | --- | --- |
| Corporate bonds | 0.5 | 1.1 | 1.0 | 1.0 |
| Equity styles | 1.4 | 3.6 | 5.1 | 11.8 |
| Government bonds | 0.2 | 0.0 | 0.9 | 0.9 |
| Regional equity | 1.5 | 4.3 | 5.7 | 9.8 |
| Sectors / industries | 1.9 | 5.2 | 5.7 | 14.8 |

Hit rate (share of windows with positive excess return), %

| asset_class | 1m | 3m | 6m | 12m |
| --- | --- | --- | --- | --- |
| Corporate bonds | 67 | 70 | 66 | 61 |
| Equity styles | 68 | 76 | 75 | 77 |
| Government bonds | 52 | 48 | 49 | 42 |
| Regional equity | 69 | 80 | 76 | 77 |
| Sectors / industries | 63 | 71 | 61 | 59 |

Volatility inside the forward window (annualised, %) and average maximum drawdown inside it (%)

| asset_class | 3m vol | 12m vol | 3m maxdd | 12m maxdd |
| --- | --- | --- | --- | --- |
| Corporate bonds | 4.3 | 4.5 | -1.8 | -4.1 |
| Equity styles | 13.4 | 14.2 | -5.1 | -10.3 |
| Government bonds | 10.0 | 11.1 | -4.8 | -10.0 |
| Regional equity | 17.0 | 17.6 | -6.6 | -14.1 |
| Sectors / industries | 19.0 | 19.7 | -7.7 | -15.8 |

**Early recession and stressed (the current state): mean forward excess return, %**

| asset_class | 1m | 3m | 6m | 12m |
| --- | --- | --- | --- | --- |
| Corporate bonds | 0.6 | 1.6 | 1.8 | 1.3 |
| Equity styles | 2.2 | 5.3 | 6.3 | 11.1 |
| Government bonds | -0.1 | 0.0 | 2.8 | 2.4 |
| Regional equity | 2.2 | 5.8 | 6.3 | 9.7 |
| Sectors / industries | 2.7 | 6.6 | 6.4 | 23.2 |

Hit rate (share of windows with positive excess return), %

| asset_class | 1m | 3m | 6m | 12m |
| --- | --- | --- | --- | --- |
| Corporate bonds | 69 | 79 | 79 | 69 |
| Equity styles | 75 | 86 | 78 | 68 |
| Government bonds | 49 | 48 | 62 | 50 |
| Regional equity | 72 | 83 | 75 | 69 |
| Sectors / industries | 68 | 80 | 63 | 73 |

Volatility inside the forward window (annualised, %) and average maximum drawdown inside it (%)

| asset_class | 3m vol | 12m vol | 3m maxdd | 12m maxdd |
| --- | --- | --- | --- | --- |
| Corporate bonds | 4.3 | 4.3 | -1.9 | -4.3 |
| Equity styles | 14.2 | 14.9 | -5.1 | -11.3 |
| Government bonds | 10.6 | 11.2 | -5.0 | -9.9 |
| Regional equity | 17.1 | 17.7 | -6.4 | -14.9 |
| Sectors / industries | 19.4 | 21.2 | -7.4 | -15.2 |

Mean forward excess return, % by regime, by broad bucket:

3m

| bucket | ALL | GOLDILOCKS | OVERHEATING | STAGFLATION | EARLY_RECESSION | LATE_RECESSION | EARLY_RECESSION+STRESSED |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Corporate bonds | 0.3 | 0.2 | 0.2 | -0.2 | 1.1 | 0.6 | 1.6 |
| Equity | 2.9 | 1.4 | 3.3 | 3.1 | 4.6 | 2.3 | 6.1 |
| Government bonds | 0.0 | -0.5 | -0.1 | 0.8 | 0.0 | 0.4 | 0.0 |

12m

| bucket | ALL | GOLDILOCKS | OVERHEATING | STAGFLATION | EARLY_RECESSION | LATE_RECESSION | EARLY_RECESSION+STRESSED |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Corporate bonds | 0.5 | 1.2 | 0.5 | -1.0 | 1.0 | 0.6 | 1.3 |
| Equity | 15.4 | 18.5 | 18.8 | 5.2 | 12.8 | 16.0 | 16.8 |
| Government bonds | -0.6 | -0.3 | -1.8 | -0.9 | 0.9 | 0.4 | 2.4 |

## 5. Rankings under the latest regime (Early recession, stressed)

Asset-class ranks on six lenses (1 is best); Sharpe lenses use the in-regime sample, forward lenses are mean excess return in %:

| asset_class | Sharpe (all) | Sharpe (stressed) | fwd 3m (all) | fwd 3m (stressed) | fwd 12m (all) | fwd 12m (stressed) | mean rank |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sectors / industries | 3 | 1 | 1 | 1 | 1 | 1 | 1.33 |
| Equity styles | 1 | 2 | 3 | 3 | 2 | 2 | 2.17 |
| Regional equity | 2 | 3 | 2 | 2 | 3 | 3 | 2.5 |
| Corporate bonds | 4 | 4 | 4 | 4 | 4 | 5 | 4.17 |
| Government bonds | 5 | 5 | 5 | 5 | 5 | 4 | 4.83 |

**Asset-class order: sectors/industries, then equity styles, regional equity, then corporate bonds, with government bonds last.** Within equities the order depends on the lens.

Fund level, Early recession and stressed, by conditional Sharpe (24 eligible funds), top and bottom five. Intervals are stationary-bootstrap 95%:

| display_label | sharpe | sharpe_ci_low | sharpe_ci_high |
| --- | --- | --- | --- |
| US large-cap equities | 1.15 | -0.36 | 3.05 |
| US small-cap equities | 1.14 | -0.74 | 3.61 |
| Japan equities | 0.96 | -0.15 | 2.40 |
| Developed-market value equities | 0.94 | -0.44 | 2.91 |
| Developed-market quality equities | 0.93 | -0.59 | 2.95 |
| US property equities | -0.28 | -1.86 | 1.42 |
| US 7–10yr Treasuries | -0.34 | -1.70 | 0.88 |
| US inflation-linked Treasuries | -0.37 | -1.57 | 0.57 |
| US 1–3yr Treasuries | -0.42 | -1.74 | 0.79 |
| Euro government bonds, 15–30yr | -0.61 | -2.10 | 0.90 |

Fund level, forward 3m mean excess return in Early recession and stressed, top and bottom five (episodes in brackets):

| label | mean excess % |
| --- | --- |
| Global semiconductor equities (3) | 15.0 |
| US technology equities (8) | 11.1 |
| US industrial equities (8) | 9.0 |
| US consumer-discretionary equities (8) | 7.8 |
| US financial equities (8) | 7.1 |
| US 7–10yr Treasuries (17) | 0.1 |
| G7 government bonds (12) | -0.4 |
| US 1–3yr Treasuries (17) | -0.5 |
| US long-term Treasuries (9) | -1.1 |
| Euro government bonds, 1–3yr (17) | -2.5 |

Fund level, forward 12m mean excess return in Early recession and stressed, top and bottom five (episodes in brackets):

| label | mean excess % |
| --- | --- |
| Global semiconductor equities (3) | 84.4 |
| US technology equities (2) | 40.7 |
| US industrial equities (2) | 27.1 |
| US materials equities (2) | 24.7 |
| US consumer-discretionary equities (2) | 24.0 |
| USD investment-grade corporate bonds (5) | -0.3 |
| USD high-yield corporate bonds (5) | -1.4 |
| US utility equities (2) | -1.9 |
| G7 government bonds (5) | -2.4 |
| US long-term Treasuries (4) | -7.2 |

## 6. Reliability of the rankings

- **Low statistical power.** In Early recession only 3 of 35 funds have a Sharpe interval that excludes zero; in Early recession and stressed, 0 of 24. The median fund has about 23 regime episodes (21 in the stressed subset), and about 5 to 14 independent episodes per asset class for the forward windows.
- **No regime premium is statistically distinguishable from chance.** A circular-shift permutation test of the regime labels (2,000 shifts, preserving persistence) on 40 class-by-regime premiums gives 0 with p < 0.05 (about 2 expected by chance). The largest are equities in Stagflation (-13.6%, p = 0.14) and in Early recession (+9.1%, p = 0.35). Low power means this cannot show the regimes are irrelevant, only that this sample cannot confirm they matter.
- **The regime ordering partly repeats the all-regime ordering.** The rank correlation between the Early-recession Sharpe ranking and the all-regime ranking is 0.57; for Overheating it is 0.86 and for Stagflation 0.00, so the Early-recession ranking mostly says which assets did well over 2011 to 2026.
- **Robustness of the fund ranking.** Against the primary Early-recession ranking (35 funds): execution lag of one day, rank correlation 0.961 (top five overlap 4 of 5); stressed overlay 0.842 (overlap 3); common window 0.713 (overlap 1); excluding detector-input funds, 0.357 on 7 funds. The ranking is stable to timing but not to the sample window.
- **Equity outperformance after an Early-recession label is likely a rebound effect.** The labels rise from trailing price trends and stress (S&P 500 and Nasdaq against their 200-day averages, VIX, credit spread), so the classification is partly built from the same prices it is then tested on. Equities average +4.6% in the next 3 months from an Early-recession start against +2.9% in all sessions, but 12-month forward equity excess is lower than the baseline (12.8% against 15.4%).
- **Sample and data limits.** Fifteen and a half years dominated by one long US bull market; 35 of 38 funds (EQQQ, SEML and EEXF withheld); Yahoo adjusted prices are restated and not point-in-time; GBP and EUR lines use own-currency excess; IEMB, IGLO and other bond-fund adjustment arithmetic is unverified; commodities, gold and currencies are not in the funded ranking (eToro series are price indices); the current regime has no realised forward window yet.
- **Overall assessment: low reliability.** The qualitative pattern is consistent across lenses (equities first, government bonds last, bonds relatively better in Early recession and stressed at 6 to 12 months, equities worst and credit negative after Stagflation). The specific ranks and magnitudes are not statistically established and should be read as historical description.
