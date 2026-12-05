# Themed market-regime and ETF PDFs

These are **presentation-only revisions** of the saved 35-ETF baseline,
using the original, unchanged [yao-secret-theme.md](../yao-secret-theme.md).
They are not a data refresh, a new statistical study, research approval, or
live-trading authorization.

## Deliverables

Version: `research/releases/market_regime/2026-11-25-theme-1.0.0/`

- [Market-regime PDF](../research/releases/market_regime/2026-11-25-theme-1.0.0/market-regime.pdf):
  saved state, input dates, rules, timeline, horizon and limitations.
- [ETF performance PDF](../research/releases/market_regime/2026-11-25-theme-1.0.0/etf-performance.pdf):
  original top/bottom ranks and intervals, every one of the 38 ETF rows,
  43 separate unranked price series, saved stress/extra-session sensitivities,
  methodology and applicability limits.
- `charts/regime-timeline.png` (1456 pixels wide) and vector SVG.
- `manifest.json`, `displayed-evidence.json`, and `code_snapshot/` retain
  source/theme/font/code identities and each displayed numerical cell.

**Data cutoff remains 25 November 2026, 23:11 UTC.** The generation date is
separate. Original metrics, labels, identities, ranks, timing, native-currency
conventions and confidence intervals are unchanged. Three unresolved ETF
identities remain withheld; price series do not gain funded Sharpe or ranks.
The sealed original and `final_report/report_final.pdf` are untouched.

The owner chose A4 portrait with a separate multi-page analysis instead of
forcing all exposures onto one A4 page. This is an explicit presentation
revision to the older one-page/A2 brief, not a silent change to that baseline.

## Applying the existing theme

The shared [A4 template](../src/research_reporting/pdf.py) implements warm Paper
backgrounds, Ink/Slate text, Sky Wash briefing boxes, Sand cover hairlines,
A4 portrait with 25 mm side/22 mm vertical margins, a readable main text
column and narrow right-side notes, borderless tables, and numeric alignment.
Titles use embedded Cormorant Garamond 600; headings 500; body/chart text
Inter 400/600; figures Inter 500; tracked uppercase labels Antic 400.

Licensed, **unmodified** Inter 4.1, Cormorant Garamond and Antic font files and
their licenses live in [assets/fonts/](../assets/fonts/README.md). The template
embeds exact faces; Matplotlib registers their preferred family names so
requested weights resolve correctly. Numeric tables use fixed digit advances
and right alignment. This is process-local registration, not an OS install.
Noto Serif SC / Noto Sans SC still need supplying for Chinese reports.

The template is registered as `yao_a4_report@1.0.0` in
[the shared component registry](../research/components.yaml). It exists
because the old reviewed renderer is a pinned A2 layout; duplicating or
altering its analytics would be inappropriate. The new renderer reuses
saved tables, timeline segmentation, the shared palette/export helpers,
and existing archive/replay validation. Palette values never select data.

Matrix headings use explained G/O/S/ER/LR abbreviations to preserve readable
type size. Sharpe colour remains fixed -2/+2, using Rose/Linen/Harbour blue;
price colour remains fixed -30%/+30%. Bubble area still encodes volatility;
only page-layout scale changes. Signs, counts, missingness and uncertainty
markers remain explicit. Presentation approval does not remove measurement,
circularity, historical-availability or distribution-adjustment limitations.

## Reproduction and retained evidence

Use the existing project environment from the repository root. Required
optional dependencies are declared in `.[themed-report]`; they were already
available in the current environment. No source credentials or network access
are required:

```bash
PYTHONPATH=src:. python -m research.market_regime.themed_report \
  --source research/market_regime/actual_runs/20261125T231059Z-6fbd7372 \
  --out research/releases/market_regime/NEW_VERSION
```

The output directory must not exist. Published versions must not be
overwritten. The authored narrative currently targets this exact sealed
baseline, identified by its manifest hash; a newer data cutoff requires a
separate evidence/narrative review, not silently relabeling this report.

For exact reproduction after source changes, use an isolated checkout matching
the recorded code/dependencies and restore the captured renderer/style/registry
files there. Do not overwrite unrelated uncommitted work. Verify font/theme/
source hashes against the manifest before rendering. The saved archive already
retains complete inputs and analytical code; duplicating large source datasets
inside this presentation version is unnecessary.

Verification covers every displayed numeric matrix/rank cell, all retained
metrics under both execution lags, font embedding/weights, all page sizes and
margins, and rendered-page visual review. The manifest's research-review status
remains pending; no automatic scientific approval is claimed.

**Monthly adoption is still separate work.** The default `monthly-report`
configuration and pinned A2 publisher remain unchanged and ready. Updating
their format, hashes, publication contract and fresh-data narrative requires a
reviewed version. Other legacy reports and Chinese/cross-platform typography
are not retroactively made compliant by these PDFs.

## Regime brief (strategist order)

`research/market_regime/regime_brief.py` renders a 3-page brief (pages 1-2 the judgement, page 3 history, limitations and rule index) from the same
sealed 25/11/2026 archive, in strategist order: today's call, the book's
conclusions and how they were drawn, our point-in-time implementation, the
growth/inflation/stress time series, history and limits. Asset-class
definitions are the next planned section.

Display conventions for this brief: exact dates as dd/mm/yyyy, chart axes as Mon-YY; the header holds
the author and render date only; the footer is one research-only/not-advice
sentence (the `footer=` option of `yao_a4_report`; the default footer is unchanged).
Sources and the data cutoff appear in every chart caption instead.

```bash
PYTHONPATH=src:. python -m research.market_regime.regime_brief \
  --out research/market_regime/regime_briefs/NEW_VERSION
```

Candidate output: `research/market_regime/regime_briefs/2026-11-28-v2/` (v1 was the earlier 7-page draft)
(not a release; research review pending; no new data collected).

## Future brand name · 4 December 2026

The owner renamed the theme **CiCi's Secret / 七七的秘密**. Palette, typography
and layout are unchanged. `yao-secret-theme.md` remains the canonical path for
compatibility, now with the updated title and naming policy. Use the registered
`cici_a4_report@1.0.0` / `research_reporting.pdf.CiCiA4Report` for new English
PDFs. It reuses the existing A4 layout and fonts and changes author metadata.
The legacy `yao_a4_report@1.0.0` class retains its historical author metadata;
sealed outputs and the pinned monthly publication are not rewritten. The active
`style_identity` reports the new English/Chinese names. Chinese page text still
requires validated Chinese font assets; an English report can use the English
brand without substituting missing CJK glyphs.
