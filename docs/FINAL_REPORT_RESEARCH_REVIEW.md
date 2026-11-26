# Final report research review (bounded)

Reviewed: `research/market_regime/actual_runs/20261125T213359Z-93fc198f/visuals/one_page.png` and `live_snapshot/summary.json`.
Not done: no CSV or returns inspection, no parameter or label changes, no investment or eToro approval. This is a research review, not an owner approval.

## Verdict: ACCEPT WITH LIMITATIONS. No blocking defect found.

## Consistency checks (visual vs summary.json)
- Regime EARLY_RECESSION, stressed, G -0.63, G63 mean 0.09, I -0.80, S 2.21, state start 2026-11-19 and observation range 2026-11-17 to 11-24 all match.
- Not-a-trading-signal, non-PIT initialization and source-lag disclosures are present.
- Top 5 and Bottom 5 are disjoint, with the right wording ("favour candidates" and "avoid / underweight, not short"). Sort order agrees with the table: Top 1.01, 0.97, 0.95, 0.92, 0.91; Bottom 0.14, 0.16, 0.42, 0.44, 0.48. Lines listed in the table with higher Sharpe are not in Bottom.
- 23 USD lines are ranked. 15 show "FX pending" and 11 indices are N/A. Neither is silently converted.
- Minimum-sample rule (250 unique labels plus 3 episodes), fixed 252, USD bill subtracted once and the exclusion-sensitivity note are stated.

## Limitations to keep on the page or in the notes
1. The margin at the Top cut is very thin: 0.91 versus 0.90 (IHYU, IWQU) and 0.89 (IEMB). The Top-5 membership is not statistically distinguishable from the next few. Present it as "candidates", never as a firm ranking.
2. Sharpe ratios are own-life and unequal in length, on retrospective reconstructed labels from April 2011. The Early-recession cell mixes episodes (ep 19 to 25), so it is a small-sample cell. Equity Sharpe near 1 in a "recession" regime is a label and sample artefact risk. Keep the non-PIT caveat.
3. The ranking is partial. The 15 FX-pending lines, for example EUR bonds, Nasdaq-100 and ITPS, may rank above or below the displayed lines. The Top and Bottom are for the 23 USD lines only. State this next to the TOP and BOTTOM headings, not only in the footer.
4. The Late-recession column asterisk marks insufficient samples. Those cells are shown but excluded from ranking, which is fine.
5. Circularity exclusions are unapproved supporting sensitivities. g_cycdef is built from US XLY/XLP, not from the London SXLY/SXLP lines. So ETF21 and ETF22 are indirect and carry no ex-own run. ETF28 is indirect. The 6 proxy-direct rows are never used for the primary rank.

## Minor cosmetic observations (not blocking)
- Bubbles overlay the numeric digits in some heatmap cells ("1.14", "0.81"), which slightly reduces legibility. A small offset or a lighter marker would fix it, but the numbers are readable.
- Group labels at the left sit slightly off-centre against their row blocks. Dividers are correct.
- The footnote text at the bottom is small. That is acceptable for a landscape A2 page.

## FX decision (single remaining data decision)
My recommendation is a proposal only, not an approval: ECB same-date 16:00 Berlin reference, USD/EUR, GBP via the EUR/GBP cross, a 2-hour maximum age, and no later quote. Missing means unavailable, with no forward fill. The owner must decide this. Do not change the existing numbers until the decision is made and versioned.

## Not claimed
No investment suitability or eToro eligibility, no approval of any instrument and no approval of circularity mappings.
