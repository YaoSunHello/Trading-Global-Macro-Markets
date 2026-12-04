# Quarterly regime Top 3 vs S&P 500: results (engine run)

Full discussion, charts and caveats are in Part 4 of the consolidated report
(`research/market_regime/consolidated_report/<latest>/market_regimes_and_asset_class_behaviour.pdf`). Scripts: `../SCRIPTS_NOTE.md`.

Rule: on the last London session on or before the 15th of Mar/Jun/Sep/Dec, take the regime in force, rank ETFs by past same-regime excess return (B) or Sharpe (C) using data up to that close, hold the top 3 equal weight until the next date; market orders fill at the next session open; 10 bp commission + 10 bp slippage a side; engine `src/signal_backtest`; GBP total return; £100,000; 2016-06-15 to 2026-12-01.

| Portfolio | Final (net) | Final (gross) | Return / yr | Vol | Sharpe vs SONIA | Max drawdown |
|---|---|---|---|---|---|---|
| A S&P 500 | £424,936 | £425,125 | 14.8% | 15.9% | 0.82 | -25.2% |
| B Top 3 return | £198,498 | £216,508 | 6.8% | 15.4% | 0.37 | -27.5% |
| C Top 3 Sharpe | £168,482 | £186,481 | 5.1% | 14.5% | 0.28 | -29.0% |
| D Static Top 3 | £294,014 | £294,991 | 10.9% | 12.7% | 0.72 | -23.6% |

Annual net excess return against A (block bootstrap 95%): B -7.3% (-11.9% to -3.1%), C -9.1% (-14.3% to -4.0%), D -4.0% (-7.4% to -0.4%).
Random three-ETF placebo (40 engine runs): median £176,514, best £272,731; B at the 72nd and C at the 35th percentile; no draw reached A.
Selection skill: mean rank correlation 0.03 (Sharpe) and 0.09 (excess return); selected ETFs at the 55th/53rd percentile of next-quarter returns; beat the S&P 500 in 27%/22% of quarters.
Conclusion: neither regime strategy beat the S&P 500 on return, risk-adjusted return or drawdown; the result is negative for this rule, sample and universe, and nothing is concluded about other frequencies. Reporting only; no live-trading authorisation.
