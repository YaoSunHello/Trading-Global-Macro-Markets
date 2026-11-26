# Rule catalog: *Trading Global Macro Markets* (Willer & Saunders, 2026)

Systematic extraction for the market-regime study. Read 2026-11-25. Chapters 1-6, 8-16 read in full; Chapter 7 read only through its summary and key paragraphs.
Every rule is tagged with its chapter, the book's exact parameters, and whether our database can reproduce it.

Legend for **Data**: `HAVE` = in macrodb now; `INGEST` = obtainable via Yahoo/FRED adapter; `PROXY` = book's Citi series replaced by a public stand-in; `NO` = proprietary/unavailable.

---

## A. How the book thinks about regimes (design principles)

| # | Principle | Source | Implication for our detector |
|---|---|---|---|
| P1 | The two variables policymakers and markets care about are **growth and inflation**; four quadrants: Goldilocks, overheating, stagflation, recession | Ch3.1 | Primary axes |
| P2 | Recession must be split into **early** (growth below average *and below its 3-month MA*) and **late** (below average *but above its 3mma*), because risky assets are worst early and best late | Ch3.1, Ch15.1 | 5 states, or a transition flag |
| P3 | Quadrants misclassify near trend ("rounding error"); authors moved to nearest-neighbour and **k-means with 10 clusters** on 7 variables: growth level, inflation level, financial conditions level, risk appetite (vol), plus changes in growth, inflation and financial conditions. ~80% of time falls in 4-5 common clusters ("normal", Goldilocks, growth shock = early recession, recovery = late recession, tightening financial conditions); ~20% are rare stress clusters (two stagflation flavours) | Ch15.1.1-15.1.2 | Add financial conditions and vol as axes; use a dead-band |
| P4 | **Markets lead data.** Equities lead ISM by ~2 months and see a recession only ~3 months out; bond yields and credit spreads turn earlier still; labour data (claims, Sahm rule, negative NFP) lag | Ch3.3, 3.5, 3.6 | Build from market prices; do not use labour data to date regimes |
| P5 | Detrend with the **200-day MA, not year-over-year** (YoY is not tradable because of base effects) | Ch3.4 | Distance-from-200dma as the standard trend gauge |
| P6 | Only 2-3 stories are priced at a time; history gives the **base rate**, then ask what is different this time | Ch1, Ch2.7 | Report observation counts and base rates, not point forecasts |
| P7 | Sharpe (excess over T-bill) is the first-order performance measure; zero costs; samples are small and the authors accept that if the economics make sense | Ch2.8 | Our heatmap metric matches the book |
| P8 | Always lag signals 1-2 days to be tradable | passim | Regime label at t uses data through t-1 |
| P9 | Cycles are not identical: identify the **driver** (Fed over-tightening, oil shock, asset bubble, financial accident, COVID) | Ch3.9, Table 3.7 | Overlays/flags, not just quadrants |
| P10 | Strategic allocation should be **regime-agnostic**; stagflation is the 60/40 blind spot | Ch15.3 | Useful reading of the heatmap |

## B. Standard parameters the book reuses (use these, do not tune)

| Item | Value | Where |
|---|---|---|
| Short trend filter | 55-day MA (1-day lag; 2-day lag when a foreign leg) | Ch6, 10, 11, 12, 14 |
| Long trend filter | 200-day MA | Ch3, 8, 15 |
| Bond trend | 22dma and 55dma add IR; 252dma does not | Ch5 |
| Z-score windows | 1-year for vol/stress; 3-year for equity-bond gap; 5-year for macro composites | Ch3.3, 11.2, 15.5 |
| Extreme-event threshold | 2 standard deviations (also 2.5 for China, 3 for NFP) | passim |
| Percentile gates | 75th / 85th / 15th / 25th percentiles | Ch8, 10 |
| PMI levels | <45 recession-type; 45-50 inventory correction; >60 over-extended | Ch3.2, Table 3.4 |
| Momentum windows | 3-, 6-, 12-month returns; CTA proxy 22/66/200/252 days | Ch8.8, Ch15.7 |
| Holding horizon for event studies | 22 trading days (1 month) | Ch9 |

---

## C. Rule catalog

### C1. Growth / business-cycle state (the growth axis)

| ID | Rule | Parameters | Result in book | Data |
|---|---|---|---|---|
| G1 | SPX deviation from 200dma tracks the manufacturing ISM | detrended SPX vs ISM | high correlation, variable lag; SPX bottoms ~2m before ISM, falls ~2m before peak | `SPX` HAVE (ISM NO) |
| G2 | ISM is a **counter-indicator at extremes**: best 1m forward SPX when ISM<50 and 3mma pointing up; worst when ISM>60 | Table 3.4: PMI<50 active Sharpe 0.50; >60 -0.05; mom up from <40 active Sharpe 1.92 | buy the turn from weakness | ISM NO; PROXY via growth-score momentum |
| G3 | Early vs late recession | growth below average; above/below its 3mma | late recession best for risky assets, early worst | PROXY |
| G4 | Soft data momentum below hard data momentum warns of recession | Citi data-change indices, since 2004; SPX IR 0.55 to 1.04 | small sample | NO |
| G5 | Yield curve: 3m/10y inversion predicts cuts (lag 1-23m, median 18m); disinversion of 2s10s is a slow-burning equity warning (3m and 6m weaker) | inversion >=12.5bp | duration rallies after inversion | `US.TREASURY.CMT.2Y/10Y`, `US.TBILL.3M.DISCOUNT` HAVE |
| G6 | Inversion is less informative when inflation is high (cuts come later) | inflation at inversion vs lag (Fig 3.5) | 2022 false alarm | HAVE (CPI/breakevens) |
| G7 | Housing starts <1.1m SAAR flags recession | level | reliable except 2000 | NO |
| G8 | Consumption leading indicator: 5y rolling z-scores of gasoline, mortgage rate, SPX returns | ~10m lead on ISM | no direct rule | gasoline NO; SPX, rates HAVE |
| G9 | Lagging indicators (claims >350k and +50k, Sahm 0.5pp, first negative NFP) fire after SPX has already crossed below 200dma; use Sahm for bonds only | | do not date regimes with these | NO / HAVE (payrolls) |
| G10 | Cyclicals/defensives ratio below its 55dma: long 10y (IR 0.85 vs 0.48); breaks in inflation shocks | 55dma, 1-day lag | growth proxy that leads or coincides with yields | `XLY`, `XLP` HAVE; also XLI/XLU HAVE |
| G11 | Copper/gold ratio confirms ISM turns (best with positive data momentum and strong USD) | | growth proxy | copper/gold INGEST (COPX/CPER, GLD) |
| G12 | Small caps outperform when PMI<50 and rising; underperform in recessions and when NDX >85th percentile above its 200dma | Fig 8.39-8.40 | late-recession / bubble indicator | `IWM`, `QQQ` INGEST |
| G13 | Breadth is not useful for timing tops; only the "generals" rule inside a bubble | | skip breadth | n/a |

### C2. Inflation state (the inflation axis)

| ID | Rule | Parameters | Result | Data |
|---|---|---|---|---|
| I1 | Oil leads PPI leads headline CPI leads core CPI; oil is a key ingredient of most inflation spikes | | inflation proxy should include oil | `USO`/BNO INGEST |
| I2 | Wages track CPI; labour market matters less than commodities for inflation | | do not use unemployment for inflation axis | |
| I3 | Breakevens collapse into recessions, rebound before recoveries; rise before the first hike, fall once hikes start in earnest; widen in a soft-landing easing cycle | Fig 5.30 | breakeven direction is a cycle-phase signal | `US.BREAKEVEN.5Y/10Y` HAVE |
| I4 | Oil above 55dma makes TIPS beat nominals (IR 0.23 to 0.63; copper version 0.81) | 55dma, 1d lag | | oil, copper INGEST |
| I5 | Stock-bond correlation is mostly negative when core CPI <2.5% and mostly positive above | threshold 2.5% | **inflation threshold of 2.5%** | `US.CPI.*` HAVE (with PIT lag) |
| I6 | Commodities long rule: CPI >3% and above its 5mma raises commodity IR 0.32 to 0.66, on 22% of time | | overheating/stagflation gate | `US.CPI.ALL_ITEMS.SA` HAVE |
| I7 | Fed behind the curve + inflation rising: gold, TIPS, Bitcoin, SPX all rose Jan21-Mar22; once hikes began (Mar22-Jun22) all fell; only USD held | Table 15.1 | **stagflation splits into "Fed not acting" and "Fed hiking"** | Fed funds target (outside macrodb) |
| I8 | Inflation hedging: trend-following, momentum, carry, quality, USD, CTAs work in stagflation; gold/TIPS fail when Fed hikes | Fig 15.8 | hypotheses for heatmap | |
| I9 | High-inflation recessions (CPI >7% at start): rates peak after recession starts, not before | Fig 3.15 | gate on inflation level | HAVE |

### C3. Policy / rates state

| ID | Rule | Parameters | Result | Data |
|---|---|---|---|---|
| R1 | Fed cycle states: hiking, easing, hold-after-hike, hold-after-cut. UST excess returns negative only in active hiking | cycle labelled by policy-rate change vs prior 2 months and next quarter | | `US.FED_FUNDS.*`; target series outside macrodb ([[project-policy-cycles-external-inputs]]) |
| R2 | Pay 2y ~3m before first hike; receive around last hike and press 3m before first cut; last cut is not the trade (first pause is) | | timing of cycle phases | HAVE |
| R3 | Curve moves by phase: bear flattening in hikes, bull steepening in cuts; bull-flat and bear-steep occur 36% of the time | 2y and 10y 1-month changes, 2bp threshold, 2y>1% | equity best in bull flattening, worst in bear flattening (1987, 2022 only) | HAVE |
| R4 | Real rates: 10y real >1.8% is a yellow light; +14bp in a month is equity-negative; term-premium +10bp in a month is more negative (IR -0.20) | | | `US.TIPS.REAL.CMT.10Y` HAVE |
| R5 | Bear steepening with Fed on hold or late-cycle is common but modest (36bp, 28bp, 93bp in 2023, supply-driven) | | | HAVE |
| R6 | 6m/2y and 3m/10y inversions predict cuts best (hit ratio 58% / 74% within 6m / 1y) | >=12.5bp | | HAVE (6m needs bill) |
| R7 | US rates selling off while VIX >35 and >15bp daily is short-lived; rates fall afterwards | | stress rule | HAVE |
| R8 | FOMC-day 2-sigma moves in 2y have follow-through | | event, not regime | |
| R9 | The Fed outcuts the market in hard landings; a strong SPX at first cut (vs 200dma) predicts fewer cuts | | hard vs soft landing | HAVE |
| R10 | Fed put: median ~25% SPX drawdown from 1y high (20% if inflation low) triggers cuts | | | HAVE |
| R11 | Rates volatility spikes around first cut, last cut, first hike; quiet in late hiking and the pause | | | MOVE NO |

### C4. Risk-appetite / stress / financial conditions

| ID | Rule | Parameters | Result | Data |
|---|---|---|---|---|
| S1 | **Max-z stress gauge**: take max of 1-year z-scores of equity, bond, oil, FX implied vol and HY spread; cut risk when >2, restore below 2 | 1y z, threshold 2 (>3 and 4 worse) | credit IR 0.42 to 1.11; FX carry 0.89 to 1.30 | VIX HAVE; HY (HYG) INGEST; MOVE/OVX/FX vol NO (substitute OVX, TLT realized vol via INGEST) |
| S2 | Financial accident: banks underperform SPX by 3 sigma over 3m within an SPX downturn; banks keep underperforming, 2y rates keep falling, credit slower to recover | 3 sigma, 3m | receive rates, buy dip with a delay | `KRE`/`XLF` INGEST |
| S3 | Chicago FCI tightest quintile = worst forward Sharpe; loosest = best | quintiles | tighter conditions are the worst regime | NFCI available from FRED (INGEST) |
| S4 | VRP (VIX minus realized vol, 2-sigma jump) is the best buy-the-dip model (IR 1.1 vs 0.49); VIX alone only above ~60 | 1y lookback, 22d hold | | `VIX.close`, SPX HAVE |
| S5 | VIX >50 then <35: relief rally follows; worst Sharpe at VIX 17.5-21.5; best below 12 | | VIX-level buckets | HAVE |
| S6 | SPX cut-out: VIX +3pts **and** HY spreads wider over 6m: IR 0.94 | | credit canary | HAVE+INGEST |
| S7 | Credit warns early: spreads tightest ~12m before recession, SPX peaks ~6m before; credit weakest during recession | | | INGEST |
| S8 | HY outperforms IG only when ISM >50; levered loans beat HY in rising-rate phase | | | NO |
| S9 | SLOOS loosening: credit IR 0.46 to 1.10 | | | FRED (INGEST) |
| S10 | POLLS >18 for 2 days (5% median pullback); <8 buy | | | NO |
| S11 | AAII below -20, CFTC extremes (z<-2) contrarian for equities; trend-following for bonds/commodities | | sentiment, not regime | NO |

### C5. Equity-specific state

| ID | Rule | Parameters | Result | Data |
|---|---|---|---|---|
| E1 | Bear-market causes: recession, deflating bubble, stagflation, financial accident; recession and deflating bubbles worst (median DD -31%) | Table 8.1 | label bear markets by cause | |
| E2 | 200dma rule: SPX IR 0.44 to 0.69, max drawdown halved; bonds-if-equities-below-200dma else T-bills: IR 0.59 vs SPX 0.46, 60/40 0.53 | | **simplest regime rule** | HAVE |
| E3 | Momentum beats value: 3m/6m momentum overweight raises IR; CAPE timing underperforms | | | HAVE |
| E4 | Bubble: price >2 SD above long-term real trend; stay long; exit on -15% from peak or leaving the 2 SD band; Fed hiking + falling liquidity + extreme sentiment are warnings | | | `QQQ`, SPX HAVE/INGEST |
| E5 | Bank reserves 4-week MA positive: SPX IR >1 vs ~0; USD opposite | | | WRESBAL (FRED, INGEST) |
| E6 | Earnings revisions: ERI >0 better; <5th percentile buy | | | NO |
| E7 | Good-news/bad-news correlation regimes: CESI>0 and corr>0 IR 0.84; CESI<0 and corr<0 IR 0.72; CESI>0 and corr<0 worst | | | NO |
| E8 | Global PMI above 6mma: most cyclical markets are Japan, Hong Kong; least UK, Brazil | | cross-section for heatmap | `EWJ`, `EWH`, `EWU` INGEST |
| E9 | Rate sensitivity by country: Japan likes rising rates; EM prefers strong local FX; Japan/UK prefer strong USD; EM prefers weak USD | | | |
| E10 | Seasonal: Nov-Apr stronger; Nov-Dec strong if YTD >8%; election-year effects | | calendar, not regime | |

### C6. Credit, FX, commodities regime behaviour

| ID | Rule | Result | Data |
|---|---|---|---|
| X1 | IG/HY excess returns by regime (Fig 11.3): best late recession, then Goldilocks; worst early recession; in IR terms equities beat credit except stagflation | HYG, LQD vs SPY in heatmap | INGEST |
| X2 | EM credit beats US IG when DXY below 55dma (IR 0.78 vs 0.37) | EMB, LQD | INGEST |
| X3 | USD smirk: USD strong when US PMI <45 (risk aversion) and sometimes at high PMI; DXY positive carry and negative SPX correlation, unlike JPY/CHF; USD builds during US equity bubbles; weakens ~4% into first cut | DXY regime flag | `UUP` INGEST |
| X4 | USD strengthens with bear flattening/steepening, weakens with bull flattening/steepening | | HAVE rates |
| X5 | FX carry works except when JPY strengthens or vol spikes; best low-vol, high-carry, late hiking/pause | | |
| X6 | Gold: not a reliable inflation hedge; works when real rates and DXY below 55dma (breaks on 1-day lag); outperforms copper into recessions; 20% above 200dma is overbought | `GLD`, real rate, UUP | INGEST |
| X7 | Copper: long when global data momentum rising; commodity indices bottom after recession starts; base metals +226d, gold -24d, energy in between | | INGEST |
| X8 | Commodities: do well in Fed hiking (ex-gold), poorly into and during recessions, ~1970s and 2000-08 supercycle exceptions; negative Sharpe over long history | `DBC`, `USO` | INGEST |
| X9 | Oil: best when PMI<50 and rising; backwardation bullish (1m/12m); spikes short-lived; geopolitics faded unless oil moves >30% in 3m | | INGEST |
| X10 | Geopolitical shocks: fade within days unless oil is involved; tariffs equity-negative and bond-positive (Trump 1.0), different in 2025 | event overlay | |
| X11 | Bitcoin trades as a liquidity-driven tech proxy; PE/private debt best in overheating and late recession; infrastructure and real estate help in stagflation | | |

---

## D. Regime-to-asset expectations stated by the book (heatmap checks)

| Regime | Book claim | Source |
|---|---|---|
| Goldilocks (growth up, inflation down) | Equities best; international beats US as USD weakens; PE next best | 15.1, 16 |
| Overheating (both up) | Commodities best; EM outperform; PE strong | 15.1, 16 |
| Stagflation (growth down, inflation up) | US equities worst of all regimes; bonds, credit and most assets poor; IG slightly better than equities; USD, trend, carry, quality, infrastructure and real estate hold; gold/TIPS fail if Fed hiking | 15.1-15.2, 11.1, 16 |
| Early recession | Equities, credit, EM worst; Treasuries best (60/40 works); gold outperforms copper | 15.1, 14 |
| Late recession / recovery | Best regime for equities and credit; EM and small caps and junk lead; momentum reverses violently; copper beats gold | 15.1, 8.9, 14 |
| "Normal" (near trend) | All assets positive | 15.1.2 |
| Tightening financial conditions with high-ish inflation | Stocks, bonds and credit all sell off; worst cluster | 15.1.2 |

---

### D2. The book's own Sharpe-by-regime numbers (Fig 3.1 / 15.2, read off the chart, about ±0.1)

Images: `OPS/images/c03f001.png`, `c15f002.png` (same chart), `c15f005.png` (cluster version). Monthly, since early 1970s; EM from 1988/1993.

| Asset | Overheat | Goldilocks | Stagflation | Recession (all) | Rec. early | Rec. late |
|---|---|---|---|---|---|---|
| SPX | 0.3 | 1.0 | -0.1 | 0.75 | 0.0 | 1.45 |
| US bonds | -0.1 | 0.33 | 0.23 | 0.92 | 1.9 | 0.32 |
| Credit (excess) | -0.05 | 0.7 | -0.18 | 0.62 | -0.5 | 1.7 |
| Commodities | 0.9 | 0.37 | -0.2 | 0.15 | -0.9 | 0.87 |
| DXY | 0.22 | -0.28 | 0.33 | -0.2 | -0.28 | -0.15 |
| EAFE (USD) | 0.12 | 1.25 | -0.5 | 0.3 | -0.45 | 0.88 |
| EM USD bonds | 0.95 | 0.22 | -0.05 | 1.07 | 0.47 | 2.35 |
| EM equity | 0.5 | 0.4 | -0.2 | 0.97 | -0.3 | 2.28 |

Reading: the combined "recession" bar hides the split (early about zero or negative for risky assets, late the best Sharpe in the table). Stagflation is negative for SPX, credit, commodities, EAFE and EM equity; DXY is its only clearly positive asset. Overheating is the commodity regime. Goldilocks favours SPX and EAFE.

Cluster chart (c15f005a): "tightening financial conditions" is the worst cluster for SPX (about -0.45), bonds and credit (about -0.85), EAFE, EM bonds; commodities and DXY are positive there. "Normal" (near trend): SPX about 1.3, credit about 1.15, all assets positive. Panel b (stagflation flavours) is hard to read reliably from hatch patterns: re-check before using numerically.

## E. What cannot be reproduced and the substitute

| Book input | Why unavailable | Substitute for our detector |
|---|---|---|
| ISM manufacturing PMI, services PMI | not in macrodb | growth composite from markets (SPX/QQQ vs 200dma, XLY/XLP, HYG/IEF, 2s10s) |
| Citi data-change and surprise indices (CECID/CESI), earnings-revision index, POLLS, flows | Citi proprietary | none; use price-based momentum and VIX/VRP |
| MOVE, OVX, FX implied vols | not in macrodb | VIX, VIX3M/VIX, HY drawdown; add OVX, TLT realized vol via ingest |
| HY OAS | not in macrodb | HYG relative to IEF, or FRED BAMLH0A0HYM2 |
| Brent/WTI, copper, gold, DXY | not in macrodb | USO, CPER or COPX, GLD, UUP |
| Fed funds target | outside macrodb | `US.FED_FUNDS.EFFECTIVE.M` (monthly) as cycle proxy |
| NFP/claims/housing | partly (`US.PAYROLLS.NONFARM.SA`) | not used (lagging, P4) |

---

## F. Caveats from the authors themselves

- Small samples; no formal out-of-sample; many results depend on 2008, 2020, 2022 episodes.
- Rules lagged by one day sometimes break (gold real-rate/DXY rule).
- Recession and soft-landing look identical early; soft-landing optimism peaks before hard landings.
- 2022 invalidated several rules built on low-inflation cycles (curve inversion, cyc/def, hikes-priced-in); high inflation is a distinct state.
- Valuation (CAPE, earnings-yield gap) is a risk gauge, not a timing signal; momentum beats value.
