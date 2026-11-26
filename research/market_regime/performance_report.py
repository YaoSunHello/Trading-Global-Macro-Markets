"""Actual persisted-label timelines and readable, paginated research PDFs."""
import textwrap

import numpy as np
import pandas as pd

from .spec import REGIMES

ROW_NAMES = ("Goldilocks", "Overheating", "Stagflation", "Early recession", "Late recession")
COLORS = ("#168c7d", "#e39c35", "#8e5aab", "#c44e52", "#477eb8")


def accepted_window(labels):
    f = labels.sort_index().copy()
    if f.index.has_duplicates or not isinstance(f.index, pd.DatetimeIndex):
        raise ValueError("Timeline requires unique dated persisted labels")
    first = f.index[f.valid.eq(True)].min()
    if pd.isna(first):
        raise ValueError("No valid persisted labels for the timeline")
    f = f.loc[first:]
    if not f.loc[f.valid.eq(True), "regime"].isin(REGIMES[1:]).all():
        raise ValueError("Unknown persisted regime")
    return f


def regime_episodes(labels):
    f = accepted_window(labels)
    changes = f.regime.ne(f.regime.shift()) | f.valid.ne(f.valid.shift())
    rows = []
    for _, g in f.groupby(changes.cumsum(), sort=False):
        if g.valid.eq(True).all():
            rows.append({"regime": g.regime.iloc[0], "start": g.index[0], "end": g.index[-1],
                         "sessions": len(g)})
    return pd.DataFrame(rows)


def timeline_figure(labels):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.patches import Patch

    f = accepted_window(labels)
    episodes = regime_episodes(f)
    fig, (ax, stress) = plt.subplots(2, 1, figsize=(11.7, 8.3), sharex=True,
                                    gridspec_kw={"height_ratios": [5, 1]})
    for row, (regime, name, color) in enumerate(zip(REGIMES[1:], ROW_NAMES, COLORS)):
        for episode in episodes[episodes.regime.eq(regime)].itertuples():
            start = mdates.date2num(episode.start)
            end = mdates.date2num(episode.end + pd.Timedelta(days=1))
            ax.broken_barh([(start, end - start)], (row - .27, .54), facecolors=color)
    ax.set_yticks(range(5), ROW_NAMES, fontsize=12)
    ax.set_ylim(4.7, -.7)
    ax.set_title("Rule-based regime timeline - accepted persisted labels\n"
                 f"{f.index[0]:%d %b %Y} to {f.index[-1]:%d %b %Y}; detector v1.2 / 1.2-S1",
                 fontsize=15, pad=15)
    states = f.stressed.astype("boolean").where(f.valid.eq(True))
    change = states.ne(states.shift()).fillna(True) | states.isna() | states.shift().isna()
    for _, g in f.assign(_stress=states).groupby(change.cumsum(), sort=False):
        if g._stress.notna().all():
            start = mdates.date2num(g.index[0])
            end = mdates.date2num(g.index[-1] + pd.Timedelta(days=1))
            stress.broken_barh([(start, end - start)], (-.3, .6),
                              facecolors="#c44e52" if bool(g._stress.iloc[0]) else "#d9e1e7")
    stress.set_yticks([0], ["Stress"], fontsize=12)
    stress.set_ylim(-.7, .7)
    for date in f.index[~f.valid.eq(True)]:
        for axis in (ax, stress):
            axis.axvspan(date, date + pd.Timedelta(days=1), facecolor="white",
                         edgecolor="#999999", hatch="///", linewidth=.3)
    stress.xaxis.set_major_locator(mdates.YearLocator())
    stress.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    stress.set_xlim(pd.Timestamp(f.index[0].year, 1, 1),
                    pd.Timestamp(f.index[-1].year + 1, 1, 1) - pd.Timedelta(days=1))
    stress.set_xlabel("Calendar year", fontsize=12)
    stress.tick_params(axis="x", labelsize=10)
    for axis in (ax, stress):
        axis.grid(axis="x", alpha=.15)
        axis.tick_params(length=0)
    stress.legend(handles=[Patch(color="#c44e52", label="Stressed"),
                           Patch(color="#d9e1e7", label="Calm"),
                           Patch(facecolor="white", edgecolor="#999999", hatch="///", label="Undefined")],
                  loc="upper left", bbox_to_anchor=(0, -.45), ncol=3, fontsize=10, frameon=False)
    fig.text(.04, .035, "Segments cover actual first/last labelled sessions inclusive; no episodes bridge undefined days.\n"
             f"White/hatched gaps: {int((~f.valid.eq(True)).sum())} post-start source-null sessions under conservative input rules.\n"
             "Non-trading days at episode boundaries can also be blank. No pre-April-2011 or invented 2008 labels.\n"
             "Rule-based states, not clustering; relative market impulses, not official recessions/CPI levels. History is not PIT.",
             fontsize=9)
    fig.subplots_adjust(left=.19, right=.97, top=.83, bottom=.23, hspace=.24)
    return fig


def text_page(title, paragraphs, *, footer=""):
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(11.7, 8.3))
    fig.text(.055, .92, title, fontsize=19, weight="bold", va="top")
    y = .83
    for paragraph in paragraphs:
        wrapped = textwrap.fill(str(paragraph), 110, break_long_words=False)
        lines = wrapped.count("\n") + 1
        fig.text(.055, y, wrapped, fontsize=11, va="top", linespacing=1.4)
        y -= lines * .029 + .028
    if y < .06:
        raise ValueError("Report text exceeds one readable page; paginate it")
    fig.text(.055, .025, footer, fontsize=8, color="#555555")
    return fig


def table_page(title, frame, *, footer="", widths=None, wraps=None):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(11.7, 8.3))
    ax.axis("off")
    ax.set_title(title, fontsize=16, weight="bold", loc="left", pad=22)
    data = frame.fillna("Unavailable").astype(str)
    for column, width in zip(data.columns, wraps or [30] * len(data.columns)):
        data[column] = data[column].map(lambda s: textwrap.fill(s, width, break_long_words=False))
    table = ax.table(cellText=data.values, colLabels=data.columns,
                     colWidths=widths, cellLoc="left", bbox=[0, .05, 1, .91])
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    for (row, _), cell in table.get_celld().items():
        cell.set_linewidth(.3)
        cell.set_edgecolor("#d0d5da")
        if row == 0:
            cell.set_facecolor("#e5edf2")
            cell.set_text_props(weight="bold")
        elif row % 2 == 0:
            cell.set_facecolor("#f5f7f9")
    fig.subplots_adjust(left=.045, right=.955, top=.87, bottom=.075)
    fig.text(.045, .025, footer, fontsize=8, color="#555555")
    return fig


def identity_table(instruments):
    return pd.DataFrame([{"Exposure": i.display_label, "Ticker": i.ticker or i.instrument_id,
                          "Legal name": i.name, "ISIN": i.isin or "Not applicable",
                          "Trading line": i.trading_line or f"{i.calendar}; {i.currency}; {i.price_series_id}"}
                         for i in instruments])


def write_performance_pdf(directory, labels, instruments, tables, chart_files):
    """Called only by the gated real-data runner, never for development fixtures."""
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    directory = directory.resolve()
    with PdfPages(directory / "report.pdf") as pdf:
        def save(fig):
            pdf.savefig(fig)
            plt.close(fig)
        save(text_page("Actual regime-performance research", [
            "Accepted persisted labels; actual centrally stored ETF/index history only. "
            "No simulated instruments, proxy-history splices or tuned thresholds.",
            "Own-life and common-window; calm, stressed and all days; base and direct-exposure exclusion reruns. "
            "Primary charts use the baseline execution lag. The extra-session check is retained in metrics.csv.",
            "Sharpe colour uses fixed +/-2 limits; bubble area is annual excess volatility. "
            "Cells need 250 unique governing label sessions and three persisted episodes. "
            "Unsupported data are unavailable, not simulated.",
            "Rule-based labels describe relative market impulses, not clustering or official recessions. "
            "Reconstructed history is not point-in-time reliable. No 2008 labels or empirical 2008 validation."],
            footer=directory.name))
        save(timeline_figure(labels))
        identities = identity_table(instruments)
        identities.to_csv(directory / "identities.csv", index=False)
        for start in range(0, len(identities), 8):
            save(table_page(f"Supporting instrument identities - page {start // 8 + 1}",
                            identities.iloc[start:start + 8], widths=[.23, .09, .36, .14, .18],
                            wraps=[30, 12, 43, 15, 25], footer=directory.name))
        for name in chart_files:
            fig, ax = plt.subplots(figsize=(11.7, 8.3))
            ax.imshow(plt.imread(directory / "plots" / name))
            ax.axis("off")
            fig.subplots_adjust(left=.01, right=.99, bottom=.01, top=.99)
            save(fig)
        metrics = tables["metrics"].merge(identities[["Exposure"]].assign(
            instrument_id=[i.instrument_id for i in instruments]), on="instrument_id", validate="many_to_one")
        primary = metrics[metrics.execution_lag.eq(0) & metrics.overlay.eq("all")]
        for identity, g in primary.groupby(["sample", "overlay", "variant", "execution_lag"], sort=False):
            subset = g[["Exposure", "regime", "sharpe", "sortino", "alpha_std",
                        "n_unique_label_sessions", "n_episodes", "sufficient"]].copy()
            for col in ("sharpe", "sortino", "alpha_std"):
                subset[col] = subset[col].map(lambda x: f"{x:.2f}" if np.isfinite(x) else "Unavailable")
            subset.columns = ["Exposure", "Regime", "Sharpe", "Sortino", "Alpha/std", "Labels", "Episodes", "Sufficient"]
            for start in range(0, len(subset), 12):
                save(table_page(" / ".join(map(str, identity)), subset.iloc[start:start + 12],
                                widths=[.27, .17, .09, .09, .11, .08, .08, .11],
                                wraps=[31, 20, 12, 12, 12, 10, 10, 12], footer=directory.name))
