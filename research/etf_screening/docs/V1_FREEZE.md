# ETF screening framework and wealth-gap pilot: Version 1.0 (frozen 2 December 2026)

Frozen by owner instruction. No further investigation, expansion or recalibration is planned under this study. Anything below
listed as unresolved stays unresolved. Nothing here is approved research, and nothing was written to MacroDB.

## What Version 1.0 contains

| Component | Location | Status |
| --- | --- | --- |
| Dictionaries: asset classes, sub-asset classes (segments), 63 ETFs (51 collected, 12 candidates) | `config/etf_screening/asset_classes.yaml`, `segments.yaml`, `etfs.yaml`; loader `universe.py` | Frozen. Candidates are identity-verified only; no files, no scoring |
| Issuer readers and factual table (51 funds) | `read_*.py`, `build_factual_table.py` | Frozen, exploratory |
| Efficiency scorecard (Part M, efficiency component only) | `scoring.py`, `score.py`, `config/etf_screening/scoring.yaml` | Frozen with **uncalibrated anchors**; not recalibrated, not an approval |
| Benchmark return-basis and issuer tracking-error registries | `verify_benchmark_basis.py`, `extract_anticipated_te.py` and their yaml outputs | Frozen |
| Wealth-gap pilot | `wealth_gap_pilot.py`, `WEALTH_GAP_PILOT.md` | Frozen: two pairs only |
| Candidate comparison funds and download checklist | `COMPARISON_DOWNLOAD_CHECKLIST.md` | Frozen as a record; downloads not pursued |

## Conclusions that stand

1. **The scorecard is a rating tool, not a wealth measure.** It rated 45 of 51 funds usable and flagged six (IHYU, SEML, IEMB,
   EQQQ, SEMI, IWVL). Eleven funds changed verdict under a plus or minus 25% anchor change, and removing the fee changed two
   verdicts. Anchors are my provisional proposals and were never calibrated.
2. **Realised wealth gap between two same-index physical funds is small.** SWDA v XDWD: +4.6bp a year over 12.4 years, £1,909
   per £100,000 (0.6% of terminal wealth). CSPX v VUSA: +0.6bp a year, £303 per £100,000.
3. **Neither gap is statistically significant.** SWDA v XDWD: Newey-West 95% interval −1.3 to +10.6bp (t = 1.54), block-bootstrap interval −0.2 to +10.6bp
   (p = 0.065). CSPX v VUSA: interval −3.6 to +4.8bp on all days and −0.6 to +1.8bp once timing artefacts are excluded.
4. **The apparent CSPX v VUSA divergences are valuation timing, not errors.** All eight days with a gap above 20bp (the largest 66bp on 6 April 2015,
   plus 26 Dec 2014, 4 May 2015 and 28 Dec 2015) fall on UK bank holidays when US markets were open. Each reverses exactly on the next dealing day. The net
   effect on the 12-year gap is nil (7.1bp with or without them). Distributions are not the cause: the gap on ex-dividend dates was 0.15bp against 0.24bp on other days.
5. **Nothing predicted the winner in advance.** The fee rule (the cheaper fund) was right in 50.5% of windows (interval 30% to 70%). A trailing 3-year
   winner rule was right in 53.5% and 55.7% (intervals 41% to 66% and 34% to 78%). The ex-ante achievable edge is about zero; the ex-post gaps are small and not
   significant.
6. **Benchmark equivalence** was verified from issuer documents for the S&P 500, MSCI World, UK gilt and Treasury groups, except I500 (return type
   unconfirmed) and IBTM (ICE index, no strict peer). The Treasury funds TRSX and US71 track a Bloomberg index, not IBTM's ICE index.

## Unresolved limitations (not being investigated)

- Only two of the planned pairs were analysed. The six new candidate funds, SPXS and MXWO have **no return history held**, so the synthetic-versus-physical
  comparison was not done. No Yahoo staging, NAV downloads or MacroDB imports were carried out.
- Fees in the fee-rule test are today's figures held constant. Historical fees were not reconstructed.
- NAV total return only: no spreads, premium or discount, or trading costs; survivors only; USD NAV, not GBP.
- The scorecard cannot be tested historically (its inputs include data to November 2026).
- Scoring anchors remain uncalibrated, and the 17 funds without daily index history rest on issuer-reported tracking difference at about 1bp resolution.
- Open data items: HSBC IE000UQND7H4 payout record, iShares S&P 500 Swap London listing, UBS and Xtrackers FTSE All-World identity, iShares FTAW index ticker, 12 candidates unverified beyond identity.
- Emerging-market, bond, credit and synthetic funds, where larger gaps are more likely, were not studied.

## How to cite

"ETF screening v1.0 (frozen 2 Dec 2026): exploratory, two matched pairs, no significant realised gap and no ex-ante selection edge found."
