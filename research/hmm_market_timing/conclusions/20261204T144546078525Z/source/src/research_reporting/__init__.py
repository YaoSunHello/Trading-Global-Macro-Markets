"""Shared presentation primitives derived from the root yao-secret-theme.md."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import textwrap
import warnings


BRAND_EN = "CiCi's Secret"
BRAND_ZH = "七七的秘密"


COLORS = {
    "paper": "#FAF8F4", "white": "#FFFFFF", "ink": "#14263D", "slate": "#5B6B7D",
    "linen": "#E6E2DA", "sky": "#40B7FF", "sky-mist": "#90D5FF",
    "sky-wash": "#E0F3FF", "deep-sky": "#1F6FA8", "sand": "#C9A97A",
    "gain": "#008672", "gain-text": "#1F6B58", "loss": "#C4686B",
    "loss-text": "#B0525C",
}
SERIES = ("#2A6FB0", "#D59A3F", "#008672", "#E38DA6", "#6A5BB5", "#5FB6E8")
FONTS = ("Cormorant Garamond", "Inter", "Antic", "Noto Serif SC", "Noto Sans SC")
EXPORT_DPI = 144


def font_status():
    """Report actual font availability without downloading or installing anything."""
    from matplotlib import font_manager

    status = {}
    for family in FONTS:
        try:
            font_manager.findfont(
                font_manager.FontProperties(family=family), fallback_to_default=False
            )
            status[family] = True
        except ValueError:
            status[family] = False
    return status


def register_fonts(directory):
    """Register local licensed TTF/OTF assets for this process only."""
    from matplotlib import font_manager
    from fontTools.ttLib import TTFont

    directory = Path(directory)
    if not directory.is_dir():
        raise FileNotFoundError(directory)
    paths = sorted(
        path for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in {".ttf", ".otf"}
    )
    for path in paths:
        path = path.resolve()
        font_manager.fontManager.addfont(path)
        # Recent Matplotlib versions may add both preferred-family and legacy
        # aliases. Rewriting only the final entry can incorrectly register a
        # Medium/SemiBold alias as regular. Canonicalize all entries for this
        # file using the font's actual family and OS/2 weight metadata.
        entries = [entry for entry in font_manager.fontManager.ttflist
                   if Path(entry.fname).resolve() == path]
        entry = entries[0]
        with TTFont(path) as font:
            family = font['name'].getDebugName(16) or font['name'].getDebugName(1)
            weight = font['OS/2'].usWeightClass if 'OS/2' in font else entry.weight
        font_manager.fontManager.ttflist[:] = [
            item for item in font_manager.fontManager.ttflist
            if Path(item.fname).resolve() != path
        ]
        font_manager.fontManager.ttflist.append(font_manager.FontEntry(
            fname=str(path), name=family or entry.name, style=entry.style,
            variant=entry.variant, weight=weight, stretch=entry.stretch, size=entry.size,
        ))
    font_manager.fontManager._findfont_cached.cache_clear()
    return paths


def style_identity(theme_path):
    return {
        "name": BRAND_EN,
        "name_zh": BRAND_ZH,
        "spec_sha256": hashlib.sha256(Path(theme_path).read_bytes()).hexdigest(),
        "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "available_fonts": font_status(),
    }


@contextmanager
def chart_style(*, require_fonts=False):
    """Scope chart defaults; existing/pinned report layouts are never patched globally."""
    import matplotlib as mpl
    from cycler import cycler

    if not font_status()["Inter"]:
        message = "Inter is unavailable; using a fallback. Brand typography is not fully applied."
        if require_fonts:
            raise RuntimeError(message)
        warnings.warn(message, UserWarning, stacklevel=2)
    with mpl.rc_context({
        "font.family": "sans-serif",
        "font.sans-serif": ["Inter", "Noto Sans SC", "DejaVu Sans"],
        "font.size": 10.5,
        "text.color": COLORS["ink"],
        "figure.facecolor": COLORS["paper"],
        "figure.dpi": EXPORT_DPI,
        "savefig.dpi": EXPORT_DPI,
        "savefig.facecolor": COLORS["paper"],
        "axes.facecolor": COLORS["white"],
        "axes.labelcolor": COLORS["ink"],
        "axes.titlecolor": COLORS["ink"],
        "axes.titlesize": 12,
        "axes.titleweight": 600,
        "axes.labelsize": 9.5,
        "axes.titlelocation": "left",
        "axes.prop_cycle": cycler(color=SERIES),
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.bottom": False,
        "axes.spines.left": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "axes.axisbelow": True,
        "grid.color": COLORS["linen"],
        "grid.linewidth": .5,
        "grid.alpha": 1.,
        "xtick.color": COLORS["slate"],
        "ytick.color": COLORS["slate"],
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.frameon": False,
        "legend.fontsize": 8.5,
        "lines.linewidth": 2 * 72 / EXPORT_DPI,
        "lines.marker": "None",
        "figure.titlesize": 16,
        "figure.titleweight": 600,
        "pdf.fonttype": 42,
        "svg.fonttype": "path",
    }):
        yield


def magnitude_cmap():
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list("ys_magnitude", [COLORS["sky-wash"], SERIES[0]])


def benchmark_cmap():
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list(
        "ys_benchmark", [SERIES[3], COLORS["linen"], SERIES[0]]
    )


def report_footer(*, source, as_of):
    if not source.strip() or not as_of.strip():
        raise ValueError("A source and explicit as-of date are required")
    return f"Personal views, not investment advice. Sources: {source.rstrip('. ')}. As of {as_of}."


def export_chart(figure, path, *, source, as_of):
    """Export a 1456-pixel-wide PNG, or equivalent vector PDF/SVG, with source disclosure."""
    import matplotlib as mpl

    path = Path(path)
    if path.suffix.lower() not in {".png", ".pdf", ".svg"}:
        raise ValueError("Use PNG, PDF or SVG for report charts")
    caption = report_footer(source=source, as_of=as_of)
    width, height = figure.get_size_inches()
    figure.set_size_inches(1456 / EXPORT_DPI, height / width * 1456 / EXPORT_DPI)
    figure.tight_layout(rect=(0, .12, 1, .95))
    footer = figure.text(
        .025, .025, textwrap.fill(caption, width=115), fontsize=8.5,
        color=COLORS["slate"], ha="left", va="bottom",
    )
    try:
        with mpl.rc_context({"savefig.bbox": None}):
            figure.savefig(path, dpi=EXPORT_DPI, facecolor=COLORS["paper"])
    finally:
        footer.remove()
    return path


def html_styles():
    """Opt-in A4/HTML typography and tokens; browser font files must be supplied separately."""
    tokens = {**COLORS, **{f"series-{i}": color for i, color in enumerate(SERIES, 1)}}
    variables = "\n".join(f"  --{name}: {value};" for name, value in tokens.items())
    return ":root {\n" + variables + """
  --font-display: "Cormorant Garamond", "Noto Serif SC", serif;
  --font-body: "Inter", "Noto Sans SC", sans-serif;
  --font-label: "Antic", "Noto Sans SC", sans-serif;
}
@page { size: A4 portrait; margin: 22mm 25mm; }
body { background: var(--paper); color: var(--ink); font: 17px/1.6 var(--font-body);
       max-width: 75ch; margin: 2rem auto; padding: 0 1rem; text-align: left; }
h1, h2, h3 { font-family: var(--font-display); text-align: left; }
h1 { font-size: 40px; font-weight: 600; line-height: 1.1; }
h2 { font-size: 30px; font-weight: 600; line-height: 1.2; }
h3 { font-size: 22px; font-weight: 500; line-height: 1.3; }
a { color: var(--deep-sky); text-decoration: underline; }
.eyebrow, th { font: 12px/1.4 var(--font-label); text-transform: uppercase; letter-spacing: .08em; }
.view-in-brief { background: var(--sky-wash); padding: 1rem; }
.chart-title { font-family: var(--font-body); font-weight: 600; }
figure { margin: 1.5rem 0; border: 0; }
figure img { width: 100%; }
figcaption, .report-footer { font: 13px/1.5 var(--font-body); color: var(--slate); }
table { width: 100%; border-collapse: collapse; }
th { border-bottom: 1px solid var(--ink); text-align: left; }
td { border-bottom: 1px solid var(--linen); font: 500 14px/1.4 var(--font-body); }
.numeric { text-align: right; font-variant-numeric: tabular-nums; }
.gain { color: var(--gain-text); }
.loss { color: var(--loss-text); }
@media print {
  body { margin: 0; padding: 0; max-width: none; font-size: 10.5pt; background: var(--white); }
  h1 { font-size: 40pt; } h2 { font-size: 30pt; } h3 { font-size: 22pt; }
  td { font-size: 9.5pt; } figcaption, .report-footer { font-size: 8.5pt; }
}
"""
