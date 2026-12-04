# Does allocating to the regime's historically best three exposures beat S&P 500 buy-and-hold?

**Answer: No.** Over 2016-04-25 to 2026-11-25 (10.6 years, GBP total return, £100,000 start, walk-forward, net of costs), every Top-3 strategy finished well below S&P 500 buy-and-hold. Costs are not the reason: before any costs the result is the same.

## Final wealth per £100,000

| Portfolio | Final wealth (net) | Gross of costs | Ann. return (net) | Volatility | Sharpe (vs SONIA) | Max drawdown | Turnover / yr | Costs paid |
|---|---|---|---|---|---|---|---|---|
| A  S&P 500 buy & hold | **£422,829** | £423,677 | 14.6% | 16.3% | 0.79 | -26.0% | 0.04x | £200 |
| B  Regime Top 3 (return) | £156,065 | £196,132 | 4.3% | 17.0% | 0.22 | -35.5% | 10.9x | £30,960 |
| C  Regime Top 3 (Sharpe) | £187,195 | £238,989 | 6.1% | 15.3% | 0.33 | -24.5% | 11.7x | £36,623 |
| D  Static Top 3 (Sharpe, trained before 2016-04) | £243,511 | £244,243 | 8.8% | 11.7% | 0.60 | -17.8% | 0.10x | £380 |
| D2 Static Top 3 (return; supplementary) | £237,356 | £238,128 | 8.5% | 13.9% | 0.51 | -28.1% | 0.12x | £411 |

Net wealth difference against A: B -£266,764, C -£235,635, D -£179,318.

## The five questions
1. **Does regime rotation beat the S&P 500?** No. B and C lost 9.2 and 7.7 percentage points a year. The 95% block-bootstrap interval on the annual net excess return is -14.0% to -4.4% for B and -12.7% to -3.1% for C, so this is not noise. Even at zero cost they trail (£196k, £239k against £424k).
2. **Did it lower risk?** Not reliably. B had higher volatility (17.0% vs 16.3%) and a deeper drawdown (-35.5% vs -26.0%). C had slightly lower volatility (15.3%) and a slightly shallower drawdown (-24.5%), but its Sharpe was 0.33 against 0.79, so it gave up much more return than it saved in risk. Only the static portfolio D had clearly lower risk (11.7% volatility, -17.8% drawdown), still with lower Sharpe (0.60).
3. **Return-based or Sharpe-based?** Sharpe-based (C) did better than return-based (B): £187k vs £156k net, Sharpe 0.33 vs 0.22, shallower drawdown. Both are far behind the benchmark, and the gap between B and C is small compared with the gap to A. Neither is distinguishable from random picking (see 4).
4. **Did regime timing itself add value?** No evidence of it. (a) The static portfolio D, with no regime timing, beat both rotation portfolios (£243.5k vs £187k and £156k) and had lower risk. (b) Picking three random eligible ETFs at every regime change (500 draws, same dates and costs) gave a median £160k; B sits at the 45th percentile and C at the 74th, and no random draw reached the S&P 500 (best £270k). So the walk-forward "best three" had no demonstrable selection skill, and turning the regime signal into trades cost money through turnover of about 11 times a year (regime episodes last about 28 sessions on average).
5. **£100,000 ends at:** £422,829 (S&P 500), £156,065 (B), £187,195 (C), £243,511 (D), all net of 20 bp per side.

## By regime (net annualised return; Sharpe in `5_by_regime.csv`)
| Regime | Sessions | A S&P | B | C | D |
|---|---|---|---|---|---|
| Goldilocks | 698 | 16.0% | 11.0% | 10.0% | 7.8% |
| Overheating | 959 | 16.8% | 9.9% | 11.0% | 10.1% |
| Stagflation | 523 | 5.5% | -4.8% | -2.6% | 6.7% |
| Early recession | 358 | 15.5% | -7.6% | 1.1% | 8.0% |
| Late recession | 171 | 19.6% | 1.9% | 0.7% | 11.5% |

The S&P 500 beat B and C in every regime. The two worst gaps are in Early and Late recession, the regimes where rotation is supposed to help: the assets that ranked best from past same-regime history did badly in the next episode. Only the static portfolio beat the S&P 500 in any regime (Stagflation, by about 1 point).

## What was run (frozen before results; `config.json`)
- **Universe and labels:** the 35 verified ETFs and the sealed regime run `20261125T231059Z-6fbd7372`; nothing re-scored or re-labelled. One ETF is one exposure.
- **Returns:** adjusted-close (dividends reinvested) in GBP. USD lines are converted with GBP/USD, EUR lines with EUR/GBP; GBP lines are native. Cash and Sharpe use SONIA (ACT/365, fixing lagged two sessions).
- **Timing:** a position is set at the close before the session whose regime it targets, using the sealed run's own timing map; rebalance only when the governing regime changes. Ranking at a rebalance uses only sessions that ended before it, in that regime, with at least 126 sessions and 3 episodes per asset.
- **Evaluation start:** 2016-04-25, the first session when all five regimes have that minimum history (decided from labels alone). Before then B and C could not be fully invested.
- **Static portfolio D:** top 3 by Sharpe over the pre-2016-04 window (low-volatility developed equities MVOL, S&P 500 CSPX, USD investment-grade credit LQDE); equal weights reset each January.
- **Costs:** 20 bp per side (10 bp commission + 10 bp slippage, the engine defaults in `ExecutionSpec`) on traded notional. Sensitivity at 0, 5, 10 and 20 bp is in `3_cost_sensitivity.csv`: B £196k/£185k/£175k/£156k and C £239k/£225k/£212k/£187k, all below A's £423k.

## Data change made for this study
GBP/USD was missing before 2023. Added `FX.EURGBP.ECB_REF` (ECB reference rate, GBP per EUR, 7,210 daily rows from 1999-01-04 to 2026-12-01) to `config/catalog.yaml`, a new unit `gbp_per_eur` to `config/reference.yaml`, ingested with a full-history request for that one series (reason: no earlier GBP/USD source; the ECB provider was already enabled). GBP/USD is derived as `FX.EURUSD.ECB_REF / FX.EURGBP.ECB_REF`. Checks: 1.98 on 2008-01-02 and 1.08 on 2022-09-26 (the known extremes); the implied rate is within 0.24% on average (max 1.7%) of the eToro GBP/USD series over the 980 days they overlap. The ECB fixing is at 14:15 CET, about two hours before the London close, so daily FX noise is added to USD-line returns (daily correlation with eToro 0.47), but this adds noise rather than bias.

## Limitations (reduce confidence; do not invalidate the result)
- One 10.6-year window with one US-led bull market; the S&P 500 had an unusually strong decade. The result says rotation lost here, not that it must always lose.
- Regime labels start in April 2011 and contain some reconstructed, non-point-in-time inputs (sealed-run caveat). Regime episodes are short, so the effective sample for each ranking is small.
- The ranking is by same-regime history and the walk-forward candidates grow over time (SPDR sector ETFs from 2015, SEMI from 2024); the early top-3s draw on a narrower set.
- Costs of 20 bp per side are conservative for large liquid ETFs; the cost sensitivity shows the conclusion does not depend on this.
- No tax, platform fees or FX conversion spread; USD-quoted lines are valued in GBP at the ECB fixing.
- The Backtrader order engine in `src/signal_backtest` was not used: it needs OHLC next-open bars and the sealed run holds adjusted closes only. A close-to-close weight simulator was used instead, with the engine's cost defaults; no engine code was changed.
- Reporting only: not investment advice and no live-trading authorisation.

## Files
`1_comparison.csv`, `2_nav_net.csv`, `2_nav_gross.csv` (wealth curves), `3_cost_sensitivity.csv`, `4_weights_history.csv` (every rebalance), `5_by_regime.csv`, `6_bootstrap_excess_vs_spx.csv`, `7_random_top3_placebo.csv`, `8_universe_coverage.csv`, `9_notes.json`, charts `chart1`–`chart7` (net wealth, excess wealth vs S&P, drawdown, weights B/C/D, by regime). Code: `research/market_regime/regime_top3_backtest.py`, `regime_top3_charts.py`.
