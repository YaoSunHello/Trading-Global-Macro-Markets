# Reporting identity: implementation and alignment

## Authority and preservation

[yao-secret-theme.md](../yao-secret-theme.md) is the source of truth, not this
implementation summary. Preserve it unchanged during cleanup. If a helper or
legacy report conflicts with the specification, the specification wins and
the implementation needs an explicit presentation revision.

Preserve supporting fonts and their licenses, templates, plotting styles,
reusable report components, and reviewed visual references. No font files,
standalone style sheets, or template assets were bundled at the initial cleanup
assessment. The subsequent themed-PDF revision added licensed local English
fonts under `assets/fonts/`, preserving upstream licenses and unmodified files.
See [the themed reports and reproduction process](THEMED_MARKET_REPORTS.md).

Scope: all new reports and reusable report components. Existing sealed reports
remain historical evidence; do not overwrite or restyle them in place.
Presentation work must not change methodology, thresholds, return conventions,
sample selection, missing-data handling, costs, or plotted observations.

## Shared components

`src/research_reporting/__init__.py` centralizes:

- Paper/Ink/Slate/Linen surfaces and text, Sky accent roles, gain/loss mark and
  text colours, and the fixed six-colour chart order.
- Scoped Matplotlib defaults: White chart panels, borderless axes, horizontal
  Linen grids, Inter-family chart text, and 2-pixel lines at the export DPI.
  Defaults are restored after the context exits, including on failure.
- `magnitude_cmap()` (Sky Wash to Harbour blue) and `benchmark_cmap()` (Rose
  through Linen to Harbour blue). These encode data, not decorative gradients.
- `export_chart()`: 1456-pixel-wide PNG, or equivalent vector PDF/SVG, Paper
  background, and a required source/as-of caption using the shared disclaimer.
- `html_styles()`: opt-in CSS tokens, typography roles, tables, numeric
  alignment, and A4 portrait print sizing with 25 mm side/22 mm vertical
  margins. It is not a full cover-page or PDF template.
- Local font registration/status and a style identity for run provenance.

`src/research_reporting/pdf.py` now supplies the reusable English A4 PDF
template (`yao_a4_report@1.0.0`): embedded brand faces, cover typography,
briefing box, readable main column/right-side notes, numeric tables, vector
chart placement, disclosures and page-margin guards. This is a presentation
builder, not a data/analysis engine or an automatic research-approval gate.

Use the shared palette rather than copying hex strings into each new chart.
Sky fill is never text; use Deep Sky for blue words. Gains/losses need explicit
signs or labels, not colour alone. Label light series directly. Do not silently
drop assets to meet the six-series limit: use small multiples or a clearly
defined, disclosed aggregation. Do not use dual axes or 3D.

```python
from research_reporting import chart_style, export_chart, magnitude_cmap, register_fonts
import matplotlib.pyplot as plt

register_fonts("assets/fonts")
with chart_style(require_fonts=True):
    fig, ax = plt.subplots()
    ax.plot(dates, observed_values, label="Actual series")
    ax.set(title="A supported takeaway in sentence case", ylabel="Measure and units")
    ax.legend()
    export_chart(
        fig, "report-chart.svg",
        source="Named data provider via MacroDB",
        as_of="2026-11-25 (explicitly identify the data/retrieval cutoff)",
    )
    plt.close(fig)
```

Run from the root using the project environment (`PYTHONPATH=src:.` if the
editable installation does not yet expose the new package). Supply actual
series and disclosure values; the helper does not fetch, infer, or select data.
It does not invent a thesis, interpretation, significance claim, or failure
criterion. Use takeaway titles and source/units subtitles based on the study.
The fixed disclaimer prefix is **"Personal views, not investment advice."**;
sources and as-of dates follow it. Broader legal review remains separate.

For HTML, embed `html_styles()` in the document's `<style>` element; use
`.eyebrow`, `.view-in-brief`, `.chart-title`, `.numeric`, and `.report-footer`
for the relevant roles. Include `report_footer(source=..., as_of=...)` as
escaped text. CSS is not automatically injected into historical HTML files.

## Fonts and honest fallbacks

Required families: Cormorant Garamond (display), Inter (body/data), Antic
(labels), Noto Serif SC and Noto Sans SC (Chinese display/body). At the initial assessment, none was available to Matplotlib. Licensed Inter
400/500/600, Cormorant Garamond 400/500/600 and Antic 400 are now bundled locally
and embedded in the new English PDFs. Call `register_fonts("assets/fonts")`
before Matplotlib charts; this is not system-wide installation. Chinese Noto
families remain unbundled, so multilingual/cross-platform completeness is not
claimed.

`font_status()` reports availability. Install licensed fonts through the
normal OS workflow, or preserve local font files and their licenses in an
intentional asset directory and call `register_fonts(directory)` before
rendering. Registration is process-local; no network request or automatic
installation occurs. Browser HTML also needs local `@font-face` declarations
or installed fonts; Matplotlib registration does not configure the browser.

`chart_style()` warns if Inter is unavailable and falls back to installed
sans-serif fonts. `chart_style(require_fonts=True)` fails instead. This checks
the chart's Inter requirement, **not** complete availability/weights/glyphs for
an entire multilingual report. Before multilingual publication, check all five
families, required weights and Chinese glyph coverage. Every final report needs
its actually used fonts, embedding and tabular figures checked.
SVG exports preserve appearance using paths; they do not retain selectable
text. PDF exports request embedded TrueType fonts.

## Adoption status

| Output | Status |
|---|---|
| New VIX wealth/comparison PNG | Uses shared theme, caption/disclaimer, chart palette, and export dimensions. Strategy highlighted; benchmarks muted and distinguished by line styles and explicit labels. Numerical values unchanged. |
| VIX notebook drawdown PNG | Uses the same renderer, replacing duplicated notebook styling. Existing strategy/buy-and-hold drawdown formulas and initial-capital treatment are preserved. |
| VIX notebook tables/Markdown | Existing output retained; branded table typography and full report layout still pending. |
| New HTML reports | Shared CSS available for explicit adoption; a complete HTML renderer/template is still pending. |
| New market-regime/ETF A4 PDFs | Separate English presentation version with embedded fonts, cover/briefing/table/side-note layout and all retained rows. Saved data cutoff remains 25 November; no new scientific approval or monthly-publisher migration. |
| Inflation figures and pairs notebook | Legacy colours, fonts, and graphic conventions remain; migrate and visually review separately. |
| Existing result dashboards/Markdown | Preserved; not retroactively made compliant by the new helper. |
| Market-regime PDFs/heatmaps/monthly publisher | Reviewed code is hash-pinned and uses A2 landscape plus legacy colours/fonts. Unchanged. A versioned presentation revision, configuration/hash update, and layout checks are needed before adopting the A4 theme. |
| `tools/build_performance_reader.py` | Historical synthetic-layout helper, not a branded production template. Preserved, not restyled. |

New VIX configurations record theme-source and implementation hashes plus
font availability. They reject a changed theme during a frozen run. This is
presentation provenance, not a change to the strategy specification. The
current notebook's historical assumptions and archived run evidence remain
separate from any future methodological revisions.

## Alignment still required

The new English A4 template implements the Antic label, Cormorant title,
thesis/falsification/horizon, "The view in brief" box, aligned numeric tables,
side notes and closing disclaimer. Maintain its layout/font checks rather
than recreating these elements in each study.
Other legacy generators and Chinese reports still require adoption/review.
Use Inter 600 for chart takeaway titles; add measure/units subtitles and
direct labels where required. Apply the prescribed type scale and spacing.

Migrate each unpinned generator deliberately, and revise the pinned
publisher through its existing review/version mechanism. Verify data arrays,
table cells, benchmarks, and disclosures are unchanged; check font fallback,
text overlap, clipping, source visibility, PDF embedding, print output, and
colour/sign accessibility. Never change a manifest merely to accept restyling.

The same identity also governs future website, Substack, and video assets.
The source note defines those formats; this repository does not yet implement
their templates. Do not describe the shared chart helper as a completed
cross-platform design system.
