# CiCi's Secret / 七七的秘密 — Theme Note

One visual system for reports, the website, Substack and video.
Version 1.1 · December 2026

**Naming update (4 December 2026):** Use **CiCi's Secret** in English and
**七七的秘密** in Chinese for new work. This supersedes the former Yao's Secret
name only; palette, typography and layout remain unchanged. The legacy filename
`yao-secret-theme.md` is retained for compatibility. Never rebrand sealed or
hash-pinned historical reports. New English PDFs use `cici_a4_report@1.0.0`,
a branding wrapper around the existing `yao_a4_report@1.0.0` layout.

---

## 1. The idea

**Quiet pull.** Soft, calm, intelligent, feminine. Nothing shouts.

Three rules decide every design choice:

1. **Paper and ink first.** Most of any page is warm off-white and deep navy. Colour is a guest.
2. **One accent per view.** Sky blue marks the single thing that matters on a page, slide or frame.
3. **Order creates calm** (以秩序抵达自由). Generous margins, a strict type scale, aligned numbers. The elegance comes from spacing, not decoration.

If a design looks like a bank brochure, it is too hard. If it looks like a wellness ad, it is too soft. Aim for a well-kept personal notebook written by someone who knows the numbers.

---

## 2. Colour

### Core palette

| Role | Name | Hex | Use |
|---|---|---|---|
| Background | Paper | `#FAF8F4` | Page, slide and site background |
| Background alt | White | `#FFFFFF` | Cards, tables, chart panels |
| Primary text | Ink | `#14263D` | Headlines, body, axes |
| Secondary text | Slate | `#5B6B7D` | Captions, footnotes, metadata |
| Hairline | Linen | `#E6E2DA` | Rules, table lines, gridlines |
| Accent, fill | Sky | `#40B7FF` | Highlights, buttons, key chart series |
| Accent, soft | Sky Mist | `#90D5FF` | Hover states, secondary fills |
| Accent, wash | Sky Wash | `#E0F3FF` | Callout boxes, pull-quote backgrounds |
| Accent, text | Deep Sky | `#1F6FA8` | Links and any blue that carries words |
| Warm note | Sand | `#C9A97A` | Thin rules, small ornaments, section numbers |

The three Sky blues are carried over from the current site, so nothing existing needs to be thrown away.

### Rules

- **Proportion:** roughly 70% Paper/White, 20% Ink, 8% Sky family, 2% Sand.
- **Sky `#40B7FF` is never text.** Its contrast on Paper is 2.1:1. Blue words use Deep Sky (5.1:1).
- **Ink on Paper** is 14.4:1 and Slate on Paper is 5.2:1, so both are safe for body copy.
- **Dark variant** (video end cards, cover pages): Ink background, Paper text, Sky Mist accent (9.6:1 on Ink).
- **No pure black, no pure grey.** Shadows and overlays are Ink at low opacity.

### Gains and losses

| Meaning | Mark colour | Text colour |
|---|---|---|
| Positive | `#008672` | `#1F6B58` |
| Negative | `#C4686B` | `#B0525C` |
| Neutral / flat | `#5B6B7D` | `#5B6B7D` |

Always pair the colour with a sign or arrow (+2.4%, ▲, ▼). Western and Chinese markets read red and green in opposite directions, and part of the audience grew up with each.

### Chart palette

Use in this fixed order. Do not reshuffle to taste; the order is what keeps neighbouring series distinguishable.

| # | Name | Hex |
|---|---|---|
| 1 | Harbour blue | `#2A6FB0` |
| 2 | Amber | `#D59A3F` |
| 3 | Teal | `#008672` |
| 4 | Rose | `#E38DA6` |
| 5 | Violet | `#6A5BB5` |
| 6 | Sky | `#5FB6E8` |

- Checked for colour-blind separation on both Paper and White backgrounds.
- Amber, Rose and Sky are light against the page, so **label series directly** rather than relying on a legend alone.
- One series only: use Harbour blue. One highlighted series among many: highlight in Harbour blue, everything else in Linen/Slate.
- Seven or more series: group the tail into "Other" or split into small multiples.
- Heatmaps and magnitude: a single-hue ramp from Sky Wash to Harbour blue.
- Above/below a benchmark: Harbour blue and Rose, with Linen as the midpoint.

---

## 3. Typography

| Role | Typeface | Weight | Notes |
|---|---|---|---|
| Display | **Cormorant Garamond** | 500–600 | Titles, cover pages, pull quotes, video title cards |
| Body and data | **Inter** | 400 / 500 / 600 | Paragraphs, tables, chart labels, subtitles |
| Label | **Antic** | 400 | Wordmark, navigation, small caps labels |
| Chinese display | **Noto Serif SC** | 500–600 | Pairs with Cormorant |
| Chinese body | **Noto Sans SC** | 400 / 500 | Pairs with Inter |

All five are free on Google Fonts and can be imported into CapCut.

### Scale (reports and web)

| Level | Font | Size | Line height |
|---|---|---|---|
| Title | Cormorant 600 | 40–48 | 1.1 |
| H1 | Cormorant 600 | 30 | 1.2 |
| H2 | Cormorant 500 | 22 | 1.3 |
| Label / eyebrow | Antic, uppercase, +8% tracking | 11–12 | 1.4 |
| Body | Inter 400 | 10.5 pt print / 17 px web | 1.6 |
| Caption, footnote | Inter 400, Slate | 8.5 pt / 13 px | 1.5 |
| Table figures | Inter 500, tabular numbers | 9.5 pt / 14 px | 1.4 |

### Rules

- Sentence case everywhere. Uppercase only for the Antic label.
- Italic Cormorant is the one flourish allowed, for pull quotes and a single emphasised word in a title.
- Numbers always use Inter with tabular figures turned on, right-aligned in tables.
- Body text column is 60–75 characters wide. Never justify.

---

## 4. Reports (trading strategy, market research)

**Page**
- A4 portrait, margins 25 mm sides, 22 mm top and bottom. Paper background, or White if printing.
- One column of text with a narrow right margin column for side notes and definitions.

**Cover**
- Antic label at top ("MARKET NOTE · NO. 07").
- Cormorant title, left-aligned, two lines at most.
- One-sentence thesis in Inter, Slate.
- Date and name at the foot. A single Sand hairline. Nothing else.

**First page**
- Open with a "The view in brief" box on Sky Wash: three sentences, the conclusion first.
- Every report states its thesis, what would prove it wrong, and the time horizon.

**Charts**
- White panel, no border, Linen horizontal gridlines only.
- Title is the takeaway in a sentence ("Rate-sensitive sectors led the rally"), set in Inter 600, Ink. Subtitle in Slate gives the measure and units.
- Source line under every chart in caption style.
- 2 px lines, no markers unless there are fewer than 12 points, no 3D, no dual axes.

**Tables**
- No vertical lines. Linen hairline between rows, Ink rule under the header.
- Header in Antic label style. Figures right-aligned.

**Fine print**
- Every report ends with a short disclaimer in caption style: personal views, not investment advice, data sources and as-of date. Same wording each time.

---

## 5. Website

- **Background** Paper. **Cards** White with a 1 px Linen border and 12 px radius. No heavy shadows.
- **Navigation** in Antic, Ink, with a Sky underline on the active item.
- **Headlines** in Cormorant, **reading text** in Inter at 17–18 px, max width 680 px.
- **Buttons:** primary is Ink fill with Paper text; secondary is an Ink outline. Sky appears on hover only.
- **Links** in Deep Sky, underlined.
- **Research index:** keep the accordion list. Each row shows label, title, date and a one-line thesis.
- **Motion:** slow fades of 200–300 ms. Nothing bounces or slides in.
- **Imagery:** natural light, slightly warm, low saturation. Collage is welcome on lifestyle pages, never on research pages.

---

## 6. Substack

Substack only allows a preset choice of fonts and one accent colour, so match rather than replicate:

- Accent colour: Deep Sky `#1F6FA8` (it has to carry link text and buttons).
- Background: the lightest warm option available, closest to `#FAF8F4`.
- Headings: the serif option. Body: the sans option.
- Header image and post covers: built from the template in section 7 so they still read as the same brand.
- Charts are exported from the report system as images at 1456 px wide, on Paper, so they sit seamlessly in the post.

---

## 7. Video

**On-screen text**
| Element | Style |
|---|---|
| Title card | Cormorant 600, Paper text on Ink, or Ink on Paper |
| Section label | Antic uppercase, Sky Mist on Ink |
| Subtitles | Inter 500, Paper text with a soft Ink shadow at 60% opacity. No stroke outlines, no yellow. |
| Keyword emphasis | Same subtitle style with a Sky highlight bar behind one word. One per sentence at most. |
| Numbers and data callouts | Inter 600, large, with unit in Slate |
| Chinese text | Noto Serif SC for titles, Noto Sans SC for subtitles |

**Layout**
- Vertical 9:16. Keep text inside the middle 80% width and clear of the bottom 20%.
- Subtitles are two lines at most, sentence case.

**Colour grade**
- Natural light, gently warm, lifted shadows, slightly reduced saturation. Skin tones stay true.
- Finance segments use full-screen cards on Paper or Ink with charts from the chart palette, not screenshots of trading apps.

**Covers and thumbnails**
- Paper background, Cormorant title, Antic label, one Sky element. Same template every time so the grid looks coordinated.

---

## 8. Quick reference

```css
:root {
  /* surfaces */
  --paper: #FAF8F4;
  --white: #FFFFFF;
  --linen: #E6E2DA;

  /* text */
  --ink: #14263D;
  --slate: #5B6B7D;

  /* accent */
  --sky: #40B7FF;
  --sky-mist: #90D5FF;
  --sky-wash: #E0F3FF;
  --deep-sky: #1F6FA8;
  --sand: #C9A97A;

  /* signal */
  --gain: #008672;
  --gain-text: #1F6B58;
  --loss: #C4686B;
  --loss-text: #B0525C;

  /* charts, fixed order */
  --series-1: #2A6FB0;
  --series-2: #D59A3F;
  --series-3: #008672;
  --series-4: #E38DA6;
  --series-5: #6A5BB5;
  --series-6: #5FB6E8;

  /* type */
  --font-display: "Cormorant Garamond", "Noto Serif SC", serif;
  --font-body: "Inter", "Noto Sans SC", sans-serif;
  --font-label: "Antic", "Noto Sans SC", sans-serif;
}
```

```python
# matplotlib / plotly
CS_SERIES = ["#2A6FB0", "#D59A3F", "#008672", "#E38DA6", "#6A5BB5", "#5FB6E8"]
CS_INK, CS_SLATE, CS_PAPER, CS_LINEN = "#14263D", "#5B6B7D", "#FAF8F4", "#E6E2DA"
CS_GAIN, CS_LOSS = "#008672", "#C4686B"
```

---

## 9. Never

- Neon, gradients, drop shadows, glow effects.
- More than one accent colour competing on a page.
- Stock "finance" imagery: candlestick wallpapers, bulls and bears, coins.
- All-caps headlines, exclamation marks, emoji in reports.
- Red and green used alone to mean up and down.
