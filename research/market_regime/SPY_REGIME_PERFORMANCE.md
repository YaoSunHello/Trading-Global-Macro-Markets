# SPY — US core equities: historical regime performance

Exploratory descriptive addendum, December 4, 2026. ETF40 is added to the research candidate list; archived reports and portfolio studies are unchanged.

Saved Yahoo adjusted total-return prices and original rule-based labels are reused. Governing labels start April 2011; final return ends November 24, 2026. The unfinished November 25 bar is excluded. Labels known before the open govern the following close-to-close return.

Annualized mean = 252 × average daily total return **within that regime**. It is not CAGR or the return of an executable switching strategy. Volatility and cash-excess Sharpe are also conditional. Drawdown is the worst complete contiguous regime episode lasting at least 20 trading days; it is not SPY’s full-period maximum drawdown.

| Regime | Days | Episodes | Annualized mean | Volatility | Sharpe | Worst episode drawdown |
|---|---:|---:|---:|---:|---:|---:|
| Goldilocks | 1118 | 22 | 18.5% | 13.0% | 1.25 | -9.0% |
| Overheating | 1188 | 27 | 11.2% | 13.8% | 0.73 | -17.1% |
| Stagflation | 639 | 27 | 0.1% | 20.0% | -0.07 | -17.6% |
| Early Recession | 631 | 25 | 28.6% | 25.1% | 1.06 | -28.3% |
| Late Recession | 335 | 19 | 9.1% | 15.7% | 0.48 | -16.5% |

## Economic interpretation

- Goldilocks: strong returns with the lowest volatility and highest cash-excess Sharpe; the most favorable historical risk/return balance.
- Overheating: positive equity performance, but less reward per unit of risk than Goldilocks.
- Stagflation: approximately flat average returns with elevated volatility; the weakest historical environment.
- Early recession: the highest conditional average return, accompanied by the highest volatility and deepest episode drawdown. Rebounds and sharp selloffs can share this detector label; it is not a reliably defensive equity environment.
- Late recession: positive average returns, with a weaker risk/return balance than Goldilocks.

## Circularity sensitivity

SPX contributes directly to the detector, so the primary table can partly reflect how equity prices define the labels. Removing that input using the already saved alternative labels gives:

| Regime | Days | Annualized mean | Sharpe |
|---|---:|---:|---:|
| Goldilocks | 1092 | 19.0% | 1.29 |
| Overheating | 1173 | 10.4% | 0.67 |
| Stagflation | 656 | 1.8% | 0.02 |
| Early Recession | 650 | 26.3% | 0.98 |
| Late Recession | 340 | 11.7% | 0.64 |

Nasdaq remains a correlated equity input, so this sensitivity does not eliminate all circularity. These are the existing detector’s market regimes, not official business-cycle recession dates. Prices are restated source history and availability is reconstructed; this is not an independent point-in-time forecast test. No missing prices are invented. The inventory quality flags remain a review signal; saved interval validity, cash availability, sample sizes and episode diagnostics are retained in the artifacts.

Full metrics include sample sufficiency and 90% stationary-bootstrap Sharpe intervals. Do not interpret differences between regimes as evidence of predictive trading profits.

Artifact directory: research/market_regime/spy_us_core/experiments/20261204T151626022560Z

Reproduce: `PYTHONPATH=src:. .venv-hmm312/bin/python -m research.market_regime.spy_us_core.describe`
