"""Standard matplotlib fallback: the requested dataviz skill is not installed."""
import textwrap

import numpy as np
import pandas as pd

from .performance_spec import PerformanceSpec
from .spec import REGIMES


def bubble_area(volatility, spec=PerformanceSpec()):
    return np.asarray(volatility) / .10 * spec.bubble_area_at_10pct


def bubble_heatmap(metrics, instruments, *, sample, overlay, variant, comparison_group,
                   run_id, synthetic, spec=PerformanceSpec()):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

    table = metrics[(metrics["sample"] == sample) & metrics.overlay.eq(overlay) &
                    metrics.variant.eq(variant) & metrics.comparison_group.eq(comparison_group)]
    members = sorted([i for i in instruments if i.comparison_group == comparison_group and
                      (variant == "base" or i.circularity in {"direct", "proxy_direct"})],
                     key=lambda i: (i.asset_class, i.sub_asset_class, i.name))
    columns = list(REGIMES[1:]) + (["ALL_STRESSED"] if overlay == "stressed" else [])
    fig, ax = plt.subplots(figsize=(max(13, len(columns) * 2), max(4.5, len(members) * .85 + 2.4)))
    cmap = LinearSegmentedColormap.from_list("red_to_teal", ["#b2182b", "#f7f7f7", "#168c7d"])
    norm = TwoSlopeNorm(vmin=-spec.color_limit, vcenter=0, vmax=spec.color_limit)
    positions, ticklabels, y = [], [], 0.
    for instrument in members:
        positions.append(y)
        marker = "\u2020" if instrument.circularity in {"direct", "proxy_direct"} else ""
        if not synthetic and not instrument.display_label:
            raise ValueError("Empirical heatmap needs the researcher's exposure label")
        ticklabels.append(textwrap.fill(
            f"{instrument.display_label or instrument.name}{marker} [{instrument.currency}]", 40))
        for x, regime in enumerate(columns):
            selected = table[table.instrument_id.eq(instrument.instrument_id) & table.regime.eq(regime)]
            if selected.empty:
                continue
            row = selected.iloc[0]
            vol = row.annualized_volatility
            area = float(bubble_area(vol, spec)) if np.isfinite(vol) else 70.
            eligible = bool(row.eligible_for_ranking)
            if eligible:
                ax.scatter([x], [y], s=area, c=[row.sharpe], cmap=cmap, norm=norm, edgecolors="black", linewidths=.5)
                clipped = "*" if abs(row.sharpe) > spec.color_limit else ""
                value = f"{row.sharpe:.2f}{clipped}"
            else:
                ax.scatter([x], [y], s=area, facecolors="none", edgecolors="#999999", linewidths=1)
                value = "n/a"
            first = pd.Timestamp(row.first_date).strftime("%Y-%m-%d") if pd.notna(row.first_date) else "no data"
            ax.text(x, y, value, ha="center", va="center", fontsize=9,
                    color="black" if eligible else "#777777")
            ax.text(x, y + .30, f"n={row.n_native_intervals} / u={row.n_unique_label_sessions}\ne={row.n_episodes} | {first}",
                    ha="center", va="top", fontsize=8)
        first_rows = table[table.instrument_id.eq(instrument.instrument_id)].first_return_start.dropna()
        start = pd.Timestamp(first_rows.min()).strftime("%Y-%m-%d") if len(first_rows) else "no data"
        ax.text(len(columns) - .35, y, f"first hold {start}", fontsize=8, va="center")
        y += 1.15
    ax.set_xticks(range(len(columns)), [r.replace("_", " ").title() for r in columns])
    ax.set_yticks(positions, ticklabels)
    ax.set_xlim(-.6, len(columns) + 1.)
    ax.set_ylim(y + .15, -.5)
    ax.tick_params(length=0)
    ax.grid(axis="x", alpha=.15)
    title = "SYNTHETIC FIXTURE - NOT EMPIRICAL" if synthetic else "Conditional descriptive performance"
    ax.set_title(f"{title}\n{comparison_group} | {sample} | {overlay} | {variant}", pad=18)
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    if table.risk_adjusted_eligible.any():
        fig.colorbar(sm, ax=ax, pad=.02, fraction=.025, label="Sharpe (fixed limits +/-2; * clipped)")
        for vol in (.05, .15, .30):
            ax.scatter([], [], s=float(bubble_area(vol, spec)), facecolors="none",
                       edgecolors="black", label=f"{vol:.0%} annual excess volatility")
        ax.legend(loc="upper left", bbox_to_anchor=(0, -.16), ncol=3, fontsize=8, frameon=False, labelspacing=2)
    dates = table.first_date.dropna()
    ends = table.last_date.dropna()
    date_range = f"{dates.min()} to {ends.max()}" if len(dates) else "No eligible coverage"
    fig.text(.01, .01, f"{run_id} | performance {spec.version}; detector {spec.detector_version} unchanged | "
             f"{date_range}\n252 native intervals/year assumption; bootstrap concatenates cell days; "
             "grey: <250 unique labels / <3 episodes or non-funded definition. Dagger: direct/proxy-direct source circularity.\n"
             "n=native intervals, u=unique label sessions, e=episodes. Dates are governing labels; side is first native hold.\n"
             "NOT PIT; regime names are relative market impulses, not CPI levels/recession declarations. "
             "USD rows: USD excess; GBP/EUR: own-currency excess (approximates USD-hedged); cash tenors differ.",
             fontsize=7, va="bottom")
    fig.subplots_adjust(left=.30, right=.90, top=.80, bottom=.28)
    return fig


def write_base_heatmaps(directory, metrics, instruments, *, run_id):
    import matplotlib.pyplot as plt
    from dataclasses import replace
    directory.mkdir()
    members = sorted(instruments, key=lambda i: (i.asset_class, i.sub_asset_class, i.display_label))
    for sample in ("own_life", "common_window"):
        for start in range(0, len(members), 6):
            fig = bubble_heatmap(metrics, members[start:start + 6], sample=sample, overlay="all",
                                 variant="base", comparison_group="funded_total_return",
                                 run_id=run_id, synthetic=False,
                                 spec=replace(PerformanceSpec(), bubble_area_at_10pct=70))
            fig.savefig(directory / f"{sample}_page{start // 6 + 1}.png", dpi=160)
            plt.close(fig)


def write_heatmaps(directory, metrics, instruments, *, run_id, synthetic, spec=PerformanceSpec()):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    directory.mkdir()
    files = []
    for group in sorted(metrics.comparison_group.unique()):
        variants = metrics.loc[metrics.comparison_group.eq(group), "variant"].unique()
        for variant in variants:
            for sample in ("own_life", "common_window"):
                for overlay in ("all", "stressed", "calm"):
                    members = sorted([i for i in instruments if i.comparison_group == group and
                                      (variant == "base" or i.circularity in {"direct", "proxy_direct"})],
                                     key=lambda i: (i.asset_class, i.sub_asset_class, i.display_label or i.name))
                    for start in range(0, len(members), 6):
                        fig = bubble_heatmap(
                            metrics, members[start:start + 6], sample=sample, overlay=overlay, variant=variant,
                            comparison_group=group, run_id=run_id, synthetic=synthetic, spec=spec)
                        suffix = f"_page{start // 6 + 1}" if len(members) > 6 else ""
                        path = directory / f"{group}_{variant}_{sample}_{overlay}{suffix}.png"
                        fig.savefig(path, dpi=160)
                        plt.close(fig)
                        files.append(path.name)
    return files
