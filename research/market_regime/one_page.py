"""Readable, actual-only landscape research report."""
import textwrap

import numpy as np
import pandas as pd

from .performance_report import accepted_window, regime_episodes
from .run import COLORS
from .spec import REGIMES

PAGE_INCHES = (23.3858, 16.5354)  # A2 landscape.


def write_one_page(path, labels, metrics, identities, current, top, bottom):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    from matplotlib.cm import ScalarMappable

    fig = plt.figure(figsize=PAGE_INCHES, facecolor="white")
    fig.text(.035, .965, "GLOBAL MACRO | ACTUAL ETF RESEARCH", fontsize=25, weight="bold", color="#17324d")
    fresh = current["status"] == "ASOF_ASSESSMENT"
    regime = current["regime"] if fresh else current["last_valid_dated_regime"]
    name = regime.replace("_", " ").title()
    state = f"As-of regime: {name}" if fresh else f"LIVE UNAVAILABLE | Last valid: {name} ({current['last_valid_date']})"
    def score(key):
        value = current.get(key)
        return f"{value:.2f}" if value is not None and np.isfinite(value) else "N/A"
    stress = ("STRESSED" if current["stressed"] else "CALM") if fresh else "current stress unavailable"
    fig.text(.035, .934, state + " | " + stress, fontsize=21, weight="bold")
    fig.text(.035, .912, f"Cutoff: {current['as_of_utc']} UTC | State start: "
             f"{current.get('persisted_state_start', 'unavailable')} | Input observation dates: "
             f"{current.get('live_feature_observation_range', 'see saved freshness.csv')} | Not an opening trade signal.",
             fontsize=12)
    fig.text(.035, .889, f"Growth G={score('G')} (63-update mean {score('G_mean63')}): "
             "equity + cyclical/defensive + copper/gold blocks.   "
             f"Inflation I={score('I')}: breakeven + oil blocks.   Stress S={score('S')}: maximum risk proxy.",
             fontsize=12)
    fig.text(.035, .869, "Growth/inflation signs use +/-0.25 hysteresis; regime changes require 5 sessions. "
             "Weak growth + low inflation splits at G vs its 63-update mean. Stress enters above 2; exits after 5 at/below 2.",
             fontsize=11)
    fig.text(.035, .849, "Initial persistence state is the accepted reconstructed/non-PIT history. "
             "Only final source versions first seen and available before this cutoff enter the as-of snapshot; source lags retained.",
             fontsize=11, color="#59626a")

    history = accepted_window(labels)
    ax = fig.add_axes([.16, .713, .645, .116])
    strip = fig.add_axes([.16, .677, .645, .019], sharex=ax)
    episodes = regime_episodes(history)
    for row in episodes.itertuples():
        start = mdates.date2num(row.start)
        end = mdates.date2num(row.end + pd.Timedelta(days=1))
        y = list(REGIMES[1:]).index(row.regime)
        ax.broken_barh([(start, end - start)], (y - .33, .66),
                      facecolors=COLORS[row.regime], edgecolors="none")
    states = history.stressed.astype("string").fillna("undefined")
    groups = states.ne(states.shift()).cumsum()
    for _, group in history.groupby(groups, sort=False):
        status = group.stressed.iloc[0]
        color = "#c73e47" if pd.notna(status) and bool(status) else "#e4e9ed" if pd.notna(status) else "white"
        start = mdates.date2num(group.index[0])
        end = mdates.date2num(group.index[-1] + pd.Timedelta(days=1))
        strip.broken_barh([(start, end - start)], (0, 1), facecolors=color, edgecolors="none")
    ax.set_yticks(range(5), [r.replace("_", " ").title() for r in REGIMES[1:]], fontsize=11)
    ax.set_ylim(4.5, -.5)
    ax.set_xlim(history.index[0], history.index[-1] + pd.Timedelta(days=1))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.tick_params(axis="x", labelsize=11)
    ax.grid(axis="x", color="#e8ecef", linewidth=.5)
    strip.set_yticks([.5], ["Stress"], fontsize=11)
    strip.set_ylim(0, 1)
    strip.tick_params(axis="x", bottom=False, labelbottom=False)
    for axes in (ax, strip):
        for spine in axes.spines.values():
            spine.set_visible(False)
    fig.text(.035, .657, f"Rule-based timeline, not clustering | {history.index[0].date()} to "
             f"{history.index[-1].date()} | White gaps: {int((~history.valid).sum())} undefined sessions "
             "+ any non-trading boundary gaps. Red strip = stress; grey = calm. No invented 2008 labels.", fontsize=11)

    matrix = fig.add_axes([.30, .102, .47, .498])
    cmap, norm = plt.get_cmap("RdYlGn"), Normalize(-2, 2)
    base = metrics[(metrics["sample"] == "own_life") & metrics.overlay.eq("all") & metrics.variant.eq("base")]
    n = len(identities)
    for y, identity in enumerate(identities.itertuples()):
        if y % 2 == 0:
            matrix.axhspan(y - .5, y + .5, color="#f6f8fa", zorder=0)
        if y and identity.asset_class != identities.iloc[y - 1].asset_class:
            matrix.axhline(y - .5, color="#7d8b96", linewidth=1)
        matrix.text(-.68, y, identity.display_label, fontsize=11, ha="right", va="center")
        for x, r in enumerate(REGIMES[1:]):
            cell = base[base.instrument_id.eq(identity.instrument_id) & base.regime.eq(r)]
            available = len(cell) and pd.notna(cell.sharpe.iloc[0])
            if not available:
                text = "FX pending" if identity.currency != "USD" else "N/A"
                matrix.text(x, y, text, ha="center", va="center", fontsize=9, color="#79848e")
                continue
            cell = cell.iloc[0]
            area = float(cell.annualized_volatility) / .10 * 45
            matrix.scatter(x - .10, y, s=area, c=[cmap(norm(cell.sharpe))], edgecolors="#6b7380",
                           linewidths=.4, alpha=.8)
            flag = "" if bool(cell.sufficient) else "*"
            matrix.text(x + .10, y, f"{cell.sharpe:.2f}{flag}", ha="center", va="center", fontsize=9.2, weight="bold")
    matrix.set_xlim(-.55, 4.55)
    matrix.set_ylim(n - .5, -.5)
    matrix.set_xticks(range(5), ["Goldilocks", "Overheating", "Stagflation", "Early\nrecession", "Late\nrecession"], fontsize=12)
    matrix.xaxis.tick_top()
    matrix.set_yticks([])
    matrix.tick_params(length=0)
    for name, group in identities.groupby("asset_class", sort=False):
        matrix.text(-3.40, float(np.mean(group.index)), textwrap.fill(name.replace("/", "/\n"), 14),
                    fontsize=9.5, ha="left", va="center", weight="bold", color="#637380")
    for spine in matrix.spines.values():
        spine.set_visible(False)
    fig.text(.035, .641, "EXPOSURES | IDENTITIES IN CSV", fontsize=11, weight="bold")
    fig.text(.30, .641, "OWN-LIFE USD EXCESS RETURNS | CONDITIONAL SHARPE", fontsize=12, weight="bold")
    colorbar = fig.add_axes([.784, .45, .007, .17])
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), cax=colorbar, ticks=[-2, -1, 0, 1, 2])
    colorbar.tick_params(labelsize=9)
    fig.text(.784, .633, "Sharpe", fontsize=10)
    fig.text(.818, .632, "CURRENT-REGIME CANDIDATES", fontsize=12, weight="bold")
    def rank_panel(table, title, y, color):
        fig.text(.818, y, title, fontsize=16, weight="bold", color=color)
        fig.text(.818, y - .012, "23 USD only | own-life, unequal histories", fontsize=9.5,
                 color="#59626a", va="top")
        if not fresh:
            fig.text(.818, y - .026, "No current ranking:\nfresh regime unavailable.", fontsize=11)
            return
        if table.empty:
            fig.text(.818, y - .026, "Insufficient eligible evidence.\nNo names forced into this list.", fontsize=11)
        for number, row in enumerate(table.itertuples(), 1):
            line_y = y - .031 - (number - 1) * .038
            wrapped = textwrap.fill(row.display_label, 44)
            fig.text(.818, line_y, wrapped, fontsize=11, weight="bold", va="top")
            offset = (13.2 * (wrapped.count("\n") + 1) + 6) / (PAGE_INCHES[1] * 72)
            fig.text(.818, line_y - offset, f"{row.ticker} | Sharpe {row.sharpe:.2f} | n={row.n_unique_label_sessions}, "
                     f"ep={row.n_episodes}", fontsize=8.5, color="#59626a", va="top")
    rank_panel(top, "TOP: favour candidates", .606, "#247a51")
    rank_panel(bottom, "BOTTOM: avoid / underweight", .358, "#b04447")
    fig.text(.818, .127, "Not short trades or investment advice.\nNo weights, trading-cost optimisation\nor validated allocation strategy implied.\n"
             "eToro / investment eligibility unverified.\nOwn-life ranking; unequal histories.", fontsize=10, color="#59626a",
             va="top")
    measured = identities.currency.eq("USD").sum()
    fig.text(.035, .085, "Colour = Sharpe, fixed -2/+2; bubble AREA = annual excess volatility. "
             "* insufficient sample. FX pending = no USD conversion; no conversion policy silently assumed.", fontsize=10)
    fig.text(.035, .067, f"ACTUAL: {measured}/38 fund lines measured; 15 FX pending; full-scope common window unavailable. "
             "Indices N/A: broad commodities, gold, silver, metals, energy, grains, softs, livestock, USD/EUR/JPY (unselected).",
             fontsize=11)
    fig.text(.035, .051, "Minimum ranking cell: 250 unique governing label sessions + 3 episodes. Fixed 252 annualisation; "
             "USD bill subtracted once. Adjusted fund history includes distributions; no double counting, proxy splicing or simulated funds.",
             fontsize=11)
    fig.text(.035, .036, "Retrospective, reconstructed/non-PIT labels from April 2011; 2008 qualitative only. "
             "Calm/stress and extra-session checks are supporting evidence. Source-family exclusion sensitivities are unapproved; "
             "they never alter the primary ranks.",
             fontsize=11)
    fig.text(.035, .017, "A2 LANDSCAPE, ONE PAGE | Supporting: metrics.csv, identities.csv, coverage.csv, rankings.csv, "
             "live_snapshot/, inputs/, manifest.json beside this PDF.", fontsize=11, color="#59626a")
    fig.savefig(path, format="pdf")
    plt.close(fig)


def write_one_page_v13(path, labels, metrics, identities, current, top, bottom, *,
                       price_metrics=None, price_identities=None, stress_note="See stress-matched supporting rankings."):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    from matplotlib.cm import ScalarMappable

    fig = plt.figure(figsize=PAGE_INCHES, facecolor="white")
    verified = int(identities.source_verified.sum())
    scope = f"PARTIAL: {verified} OF 38 ETFs" if verified < 38 else "38 OF 38 ETFs"
    fig.text(.035, .963, f"GLOBAL MACRO | {scope}",
             fontsize=24, weight="bold", color="#17324d")
    fresh = current["status"] == "ASOF_ASSESSMENT"
    name = current.get("regime", current.get("last_valid_dated_regime", "UNAVAILABLE")).replace("_", " ").title()
    state = (f"As-of regime: {name} | {'STRESSED' if current['stressed'] else 'CALM'}" if fresh else
             f"LIVE UNAVAILABLE | Last valid: {name} ({current.get('last_valid_date', 'N/A')})")
    fig.text(.035, .932, state, fontsize=20, weight="bold")
    fig.text(.035, .911, "Market-implied; not an official recession or a CPI statement. "
             f"State age: {current.get('state_age_sessions', 'N/A')} XNYS sessions.", fontsize=11.5)
    fig.text(.035, .889, f"As of {current['as_of_utc']} | State start: {current.get('persisted_state_start', 'N/A')}",
             fontsize=10.5)
    def score(key):
        value = current.get(key)
        return f"{value:.2f}" if value is not None and np.isfinite(value) else "N/A"
    fig.text(.035, .869, f"G={score('G')} (63-update mean {score('G_mean63')}): equity/cyclicals/copper-gold. "
             f"I={score('I')}: breakeven/oil. S={score('S')}: maximum risk proxy.", fontsize=10.5)
    fig.text(.035, .85, "Signs: +/-0.25 hysteresis; 5-session persistence. Weak G/low I: Early if G<=mean; Late if G>mean.",
             fontsize=10.3)
    fig.text(.035, .833, "Stress enters above 2; exits after 5 sessions at/below 2. Final, lag-respecting inputs; not an opening signal.",
             fontsize=10.3)
    history = accepted_window(labels)
    ax = fig.add_axes([.145, .717, .475, .102])
    strip = fig.add_axes([.145, .69, .475, .014], sharex=ax)
    for row in regime_episodes(history).itertuples():
        start, end = mdates.date2num(row.start), mdates.date2num(row.end + pd.Timedelta(days=1))
        y = list(REGIMES[1:]).index(row.regime)
        ax.broken_barh([(start, end - start)], (y - .32, .64), facecolors=COLORS[row.regime], edgecolors="none")
    states = history.stressed.astype("string").fillna("undefined")
    for _, group in history.groupby(states.ne(states.shift()).cumsum(), sort=False):
        status = group.stressed.iloc[0]
        color = "#c73e47" if pd.notna(status) and bool(status) else "#e4e9ed" if pd.notna(status) else "white"
        start, end = mdates.date2num(group.index[0]), mdates.date2num(group.index[-1] + pd.Timedelta(days=1))
        strip.broken_barh([(start, end - start)], (0, 1), facecolors=color, edgecolors="none")
    ax.set_yticks(range(5), [r.replace("_", " ").title() for r in REGIMES[1:]], fontsize=10)
    ax.set_ylim(4.5, -.5)
    ax.set_xlim(pd.Timestamp(history.index[0].year, 1, 1), history.index[-1] + pd.Timedelta(days=1))
    ax.xaxis.set_major_locator(mdates.YearLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.tick_params(axis="x", labelsize=9); ax.grid(axis="x", color="#e8ecef", linewidth=.5)
    strip.set_yticks([.5], ["Stress"], fontsize=10); strip.set_ylim(0, 1)
    strip.tick_params(axis="x", bottom=False, labelbottom=False)
    for axes in (ax, strip):
        for spine in axes.spines.values():
            spine.set_visible(False)
    fig.text(.035, .671, f"Rule-based timeline, not clustering | {history.index[0].date()} to {history.index[-1].date()} | "
             f"White gaps: pre-sample / {int((~history.valid).sum())} undefined sessions / non-trading boundaries.", fontsize=9.5)
    fig.text(.035, .656, "Red = stressed; grey = calm. Accepted reconstructed/non-PIT labels; no invented 2008 labels.",
             fontsize=9.5)
    for table, title, x, color in ((top, "Highest conditional Sharpe", .655, "#247a51"),
                                    (bottom, "Lowest conditional Sharpe", .823, "#b04447")):
        fig.text(x, .959, title, fontsize=13, weight="bold", color=color, va="top")
        fig.text(x, .94, "Own-life | unequal histories | research only", fontsize=8.5, color="#59626a", va="top")
        if not fresh or table.empty:
            fig.text(x, .912, "Insufficient eligible evidence;\nno names forced into the list.", fontsize=10, va="top")
        for number, row in enumerate(table.itertuples()):
            y = .913 - number * .044
            dagger = "\u2020" if row.circularity in {"direct", "proxy_direct"} else ""
            fig.text(x, y, textwrap.fill(row.display_label + dagger, 33), fontsize=10.2, weight="bold", va="top")
            fig.text(x, y - .022, f"{row.ticker} [{row.currency}] | S {row.sharpe:.2f} | "
                     f"n={row.n_unique_label_sessions}, ep={row.n_episodes}", fontsize=8.2, va="top", color="#59626a")
            fig.text(x, y - .033, f"90% interval [{row.sharpe_ci_low:.2f}, {row.sharpe_ci_high:.2f}]",
                     fontsize=8.5, va="top")
    fig.text(.655, .684, "Sharpe differences among ranks 1-8 are within estimation error\n"
             "(23-fund review caution; intervals shown, not a trading forecast).", fontsize=9.3, va="top")
    titles = ["Goldilocks", "Overheating", "Stagflation", "Early\nrecession", "Late\nrecession"]
    base = metrics.query("sample == 'own_life' and overlay == 'all' and variant == 'base'")
    cmap, norm = plt.get_cmap("RdYlGn"), Normalize(-2, 2)
    matrix = fig.add_axes([.235, .155, .385, .469])
    for y, identity in enumerate(identities.itertuples()):
        if y % 2 == 0:
            matrix.axhspan(y - .5, y + .5, color="#f6f8fa", zorder=0)
        dagger = "\u2020" if identity.circularity in {"direct", "proxy_direct"} else ""
        matrix.text(-.64, y, f"{identity.display_label}{dagger} [{identity.currency}]",
                    fontsize=9, ha="right", va="center")
        for x, regime in enumerate(REGIMES[1:]):
            cell = base[base.instrument_id.eq(identity.instrument_id) & base.regime.eq(regime)]
            if cell.empty or pd.isna(cell.sharpe.iloc[0]):
                matrix.text(x, y, "identity pending" if not identity.source_verified else "N/A",
                            fontsize=7.9, ha="center", va="center", color="#79848e")
                continue
            c = cell.iloc[0]
            matrix.scatter(x - .27, y, s=float(c.annualized_volatility) / .1 * 18,
                           c=[cmap(norm(c.sharpe))], edgecolors="#6b7380", linewidths=.4, alpha=.85)
            matrix.text(x + .11, y, f"{c.sharpe:.2f}{'' if c.sufficient else '*'} ({c.n_unique_label_sessions})",
                        fontsize=8.5, ha="center", va="center")
    def finish(axes, n, size):
        axes.set_xlim(-.55, 4.55); axes.set_ylim(n - .5, -.5)
        axes.set_xticks(range(5), titles, fontsize=size); axes.xaxis.tick_top()
        axes.set_yticks([]); axes.tick_params(length=0)
        for spine in axes.spines.values():
            spine.set_visible(False)
    finish(matrix, len(identities), 10.2)
    fig.text(.035, .641, "ACTUAL ETF CONDITIONAL SHARPE | own-life | number (unique label sessions)",
             fontsize=11, weight="bold")
    if price_metrics is not None and price_identities is not None:
        p = fig.add_axes([.755, .155, .21, .469])
        for y, identity in enumerate(price_identities.itertuples()):
            if y % 2 == 0:
                p.axhspan(y - .5, y + .5, color="#f6f8fa", zorder=0)
            p.text(-.66, y, getattr(identity, "display_label", identity.ticker), fontsize=8.8, ha="right", va="center")
            for x, regime in enumerate(REGIMES[1:]):
                cell = price_metrics[price_metrics.instrument_id.eq(identity.instrument_id) &
                                     price_metrics.regime.eq(regime)].iloc[0]
                if not cell.sufficient:
                    p.text(x, y, "insufficient history", fontsize=7.3, ha="center", va="center", color="#79848e")
                    continue
                p.scatter(x - .29, y, s=cell.raw_annualized_volatility / .1 * 8,
                          c=[cmap(Normalize(-.3, .3)(cell.annualized_mean_raw))],
                          edgecolors="#6b7380", linewidths=.3, alpha=.8)
                p.text(x + .11, y, f"{100 * cell.annualized_mean_raw:.1f} ({cell.n_unique_label_sessions})",
                       fontsize=7.5, ha="center", va="center")
        finish(p, len(price_identities), 8.6)
    fig.text(.655, .641, "eToro PRICE SERIES | annual mean % (n) | NOT Sharpe / ranked", fontsize=10.4, weight="bold")
    colorbar = fig.add_axes([.235, .127, .385, .007])
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), cax=colorbar, orientation="horizontal", ticks=[-2, -1, 0, 1, 2])
    colorbar.tick_params(labelsize=8)
    fig.text(.035, .127, "ETF colour: Sharpe, fixed -2/+2", fontsize=9.3)
    fig.text(.655, .127, "Price colour: annual mean, fixed -30/+30%; bubble area: raw volatility.", fontsize=9.3)
    notes = [
        "USD: 3-month bill excess. [GBP/EUR]: own-currency excess (approximates USD-hedged); SONIA ACT/365; EONIA to 2021 then ESTR ACT/360. Overnight/bill tenor mismatch; no FX; pence /100.",
        f"Stress-matched: {stress_note} | Own-life/common-window, calm/stressed and extra-session comparisons retained in supporting tables.",
        "Six bond funds (IHYU, IEMB, LQDE, IGLO, IDTL, SDIG): distribution adjustments unverified; issuer-event mismatches include IEMB. Event checks do not validate adjusted-close arithmetic.",
        "\u2020 direct/proxy-direct source circularity: one run/record classification; exclusions are sensitivities, never primary rank filters. * <250 sessions or <3 episodes; bubble AREA = excess volatility.",
        "PARTIAL: EQQQ, SEML, EEXF identities unverified and withheld. Price-only bars: 25 Nov open snapshot excluded; latest-1,000 history MERGED, rolls/financing unverified; not funded returns.",
        "Lowest means lowest conditional Sharpe, not short trades. No investment/eToro eligibility approval or validated allocation strategy. Historical inputs/availability reconstructed and non-PIT; genuine releases never backdated.",
        "ONE-PAGE A2 LANDSCAPE | Supporting metrics, identity/distribution tables, native intervals, live input snapshot, frozen code/method and SHA-256 manifest accompany this report.",
    ]
    for y, note in zip(np.linspace(.096, .017, len(notes)), notes):
        fig.text(.035, y, note, fontsize=9.1, va="top", color="#59626a")
    fig.savefig(path, format="pdf")
    plt.close(fig)
