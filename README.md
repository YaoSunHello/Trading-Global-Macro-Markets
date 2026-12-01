# Systematic macro trading research

Turn paper-based hypotheses into reproducible evidence about macro trading
signals and strategies. The workflow connects source research, a shared economic
and market database, statistical signal evaluation, portfolio backtests, and
graphical reports explaining what worked, what failed, and why.

**Current stage:** building and checking a consistent backtesting framework and
defining a rigorous research methodology. Existing studies and engineering
checks are a foundation, not proof that the framework is fully validated or
that any strategy will be profitable. This is ongoing, collaborative research
and engineering work, not a live trading system.

## Reporting identity

[Yao's Secret theme](yao-secret-theme.md) is the source of truth for the visual
identity of **all new reports and report components**: warm Paper backgrounds,
Ink text, restrained Sky accents, fixed chart colours, typography, and formats.
Preserve this file and any supporting fonts, templates, and reusable styling
during cleanup. Styling must never change a signal, backtest assumption,
benchmark, sample, or reported result.

The shared `src/research_reporting/` component provides scoped Matplotlib
defaults, PNG/PDF/SVG chart export, source/as-of/disclaimer captions, palette
and heatmap primitives, font checks, and opt-in HTML/A4 CSS. For example:

```python
from research_reporting import chart_style, export_chart, register_fonts
import matplotlib.pyplot as plt

register_fonts("assets/fonts")  # licensed local Inter/Cormorant/Antic faces; no download
with chart_style():  # use require_fonts=True when final typography must be enforced
    fig, ax = plt.subplots()
    ax.plot(dates, values)  # supplied by the research; styling never selects data
    ax.set(title="A factual takeaway", ylabel="Measure and units")
    export_chart(fig, "chart.png", source="Actual source", as_of="YYYY-MM-DD")
    plt.close(fig)
```

**Applied now:** new VIX runner wealth charts and notebook drawdown charts use
the same themed renderer, with unchanged numerical series and 1456-pixel-wide
PNG export. New VIX runs record the theme and implementation hashes and font
availability. Existing report files and sealed historical runs are unchanged.

**New themed PDFs:** the market-regime snapshot and full ETF/price-series
analysis now have a separate A4 portrait presentation revision using embedded
Inter, Cormorant Garamond and Antic, from the unchanged theme specification.
See [the reports and offline reproduction command](docs/THEMED_MARKET_REPORTS.md).
The shared PDF template is registered as `yao_a4_report@1.0.0`.

**Still needed:** supply Noto Chinese fonts when generating Chinese reports,
migrate other legacy inflation/pairs/HTML/PDF generators, and review integration
into the monthly publisher. The English fonts are bundled locally under
`assets/fonts/`, not installed system-wide; register them before rendering.
The hash-pinned monthly publisher remains on its reviewed A2 landscape format;
the new PDFs do **not** silently replace that reviewed configuration.
CSS and colour helpers alone do not make a report compliant. See
[reporting style: implementation and alignment](docs/REPORTING_STYLE.md).

## Research workflow and standards

**Check existing assets -> assess gaps -> reuse or extend components -> run
research -> validate -> publish an approved research version.**

Before collecting data, implementing a feature, or launching a new study, read
the [study/findings index](research/studies.yaml), search the
[versioned component registry](research/components.yaml), and assess actual
local coverage using the existing central registrations:

```bash
python -m macrodb.cli catalog-report
python -m macrodb.cli assess-data research/templates/data_requirements.yaml \
  --out data/reports/example-gap-assessment.json
```

These commands are read-only and never fetch data. The catalog records sources,
fields, frequencies, coverage, storage and update modes. Exit 2 from the gap
screen means action/review is needed; a reuse candidate still needs calendar,
vintage and study-specific quality checks. Refresh only identified gaps where
the provider supports it; document unavoidable full requests/backfills.

Use the [study/release templates](research/templates/), document reused/added
assets and why any new implementation is needed, and resolve supported
components through `research_library` with **name, version and parameters**.
Shared fitting code is separate from fitted artifacts, which require training
periods, preprocessing and split/refit provenance.

[The full workflow and promotion criteria](docs/REUSE_FIRST_RESEARCH.md) and
[repository instructions](AGENTS.md) make these checks part of everyday work.
Future finalized versions belong in [research/releases/](research/releases/README.md).
None of the existing studies has been retroactively approved under this policy.
Human research approval requires reproducible evidence, robustness/limitations,
style review and dated applicability conditions; it is **not live-trading
authorization**. Publish new versions rather than overwriting old conclusions.

1. Define the economic mechanism, signal, universe, timing, primary outcomes,
   benchmarks, and failure criteria before inspecting performance. Record
   exploratory alternatives separately; do not silently tune a frozen study.
2. Enrich the shared database and ingestion pipeline first. Research consumes
   stored data rather than independently downloading replacement inputs.
   Preserve source responses, observation versions, availability clocks,
   quality flags, and explicit missing-data decisions.
3. Use consistent, disclosed price, currency, cash, sizing, execution, and cost
   assumptions within each comparison. Include appropriate benchmarks and
   transaction costs where portfolios are simulated. Not all older studies
   share one engine or the same assumptions.
4. Guard against look-ahead and survivorship bias. Availability filtering,
   later-session execution, fixed-universe disclosures, and versioned inputs
   help, but reconstructed market history is not a genuine historical vintage
   archive. Current-membership samples do not establish survivorship-free results.
5. Examine statistical and economic significance, dependence, multiple
   comparisons, sample size, sensitivity, and out-of-sample evidence as the
   study permits. Some studies implement cycle/block uncertainty and robustness
   checks; others are explicitly descriptive. There is no universal
   significance or holdout-validation gate today.
6. Report performance, risk, drawdowns, regime dependence, exposure, costs,
   robustness, and failure cases, not just headline returns. Retain the frozen
   definitions, input identities, limitations, and conclusions needed to
   reproduce and interpret the evidence.

The [signal design guide](docs/SIGNAL_DESIGN_GUIDE.md) describes the engineering
contract; individual study documents remain authoritative for their methods.

## What exists today

| Component | Implemented scope and status |
|---|---|
| `src/macrodb/` | DuckDB, raw-response archive, versioned Bronze/Silver observations, reference data, provider adapters, quality reports, and Parquet exports. Signals and portfolio logic stay downstream. |
| `src/signal_backtest/` | Availability-aware inputs, signal-only forward outcomes, fixed-allocation sizing, optional Backtrader execution, cost/fill ledgers, performance summaries, and frozen run provenance. Includes a hand-calculated offline example. |
| `src/research_reporting/` | Shared presentation primitives derived from `yao-secret-theme.md`; adopted by VIX chart generation, not yet by every legacy report. |
| `src/research_reporting/pdf.py`, `assets/fonts/` | Reusable English A4 PDF layout and licensed embedded fonts; applied to the separate themed market-regime/ETF presentation. |
| `src/research_library/`, `research/components.yaml` | Searchable versioned references and provenance for selected existing calculations; no duplicate formulas or automatic scientific validation. |
| `research/inflation_states/` | Inflation-state detection, revision/delay diagnostics, Treasury outcomes, sensitivity tables, figures, and findings. |
| `research/policy_cycles/`, `hiking_cycles/`, `equity_treasury/` | Database-backed studies of policy states, hiking-cycle completion, and cyclical/defensive equity relative strength versus Treasury outcomes. Each retains its own frozen specification and limitations. |
| `research/vix_regime/` | Six independent ETF/SPY rotation backtests using the shared simulator, comparison plots, drawdowns, and descriptive signal results. |
| `research/market_regime/` | Frozen regime diagnostics, conditional ETF comparisons, saved-input replay, and one-page PDF delivery with monthly refresh orchestration. Conditional historical performance is not itself a tradable portfolio backtest. |
| `research/pairs_regime/` | Exploratory pairs-trading notebook with its own engine and disclosed current-membership bias; not migrated into the shared simulator. |

Statistical outputs do not establish a validated leading signal. Synthetic
examples demonstrate implementation behavior, not market evidence. No live
broker integration, general portfolio optimizer, or broadly validated strategy
library is claimed.

## Workspace map

| Path | Contents |
|---|---|
| `config/` | Provider, series, reference, and monthly-delivery configuration |
| `data/` | Local database, unique raw inputs, current Parquet snapshots, quality reports, and backtest runs; gitignored |
| `research/` | Study code, notebooks, pinned diagnostic baselines, and local run archives |
| `research/studies.yaml`, `research/templates/`, `research/releases/` | Existing-study discovery, reusable planning/manifests, and protected future versioned research releases |
| `results/` | Retained findings, frozen definitions, audit tables, and figures for the earlier macro studies |
| `docs/` | Methodology, schema, source reviews, implementation contracts, and historical handoffs |
| `tests/` | Offline unit and integration checks |
| `tools/` | Preserved PDF rendering/layout helpers, outside disposable scratch space |
| `tmp/`, `output/` | Local scratch/previews and auxiliary exports; not the source of truth |

Keep `tests/`: it protects timing, calculations, reproducibility, and rendering
contracts. `tools/` is optional for the core pipeline, but preserves useful
manual PDF helpers. `tmp/` is not required by the applications; it can be
recreated when needed. The obsolete validation logs and empty folder were
removed after their meaningful result was confirmed in the delivery notes.

Research papers, reference books, final PDFs, and unique acquisition evidence
are retained. Historical handoffs describe their original stage and can be
superseded by current configuration and publication records.
See [workspace retention and cleanup](docs/WORKSPACE_RETENTION.md) before
removing generated files.

## Environment and data

Python 3.10+ is declared in `pyproject.toml`. From the workspace root:

```bash
python3 -m venv .venv-monthly
.venv-monthly/bin/python -m pip install -e '.[dev,backtest,vix-study,monthly-report]'
source .venv-monthly/bin/activate
```

An existing working `.venv-monthly` can be reused. Optional extras supply
Backtrader, exchange calendars, plotting, and PDF validation; core MacroDB does
not require portfolio-execution or PDF dependencies. The exploratory pairs
notebook has additional notebook-specific imports; it is not an installed CLI.

The local database and credentials are **not included in Git**. Restore them
from your own protected copy or populate the database using configured
providers. Keep API keys in the ignored `.env` or environment, never in code,
reports, or cleanup manifests. `MACRODB_HOME` and `MACRODB_CONFIG` override the
default `data/` and `config/` directories.

```bash
# Create/synchronize a new database; ingest only the selected enabled providers.
python -m macrodb.cli init
python -m macrodb.cli ingest --provider ecb treasury
python -m macrodb.cli build-silver
python -m macrodb.cli report
python -m macrodb.cli export
```

These example providers alone do not supply every study's inputs. Consult
[provider limitations](docs/PROVIDERS.md),
[onboarding](docs/ONBOARDING.md), and the relevant study's data requirements
before a refresh. Ingestion uses incremental catch-up by default; `--full` is
for explicitly needed history, not routine cleanup. DuckDB is single-writer.

Only FRED/ALFRED supplies true vintages for supported series; some long daily
series are current-history only. Yahoo histories are unofficial and restated;
Stooq can be blocked. Missing sources and conservative availability assumptions
must remain visible. eToro currently requests its latest 1,000 candles rather
than strictly new dates. See [schema](docs/SCHEMA.md) and
[appendix source status](docs/SYSTEMATIC_TRADING_SOURCES.md).

## Running research and reports

Run commands from the workspace root with the environment activated. Offline
examples require no database or network and create a fresh, uniquely named
directory under `data/backtests/` when `--out` is omitted:

```bash
python -m signal_backtest --mode signal
python -m signal_backtest
python -m signal_backtest --signal-mode incremental
python -m pytest -q
```

The first command evaluates signals; the next two also simulate portfolios.
Each run writes frozen provenance and readable reports.
See the [signal research user guide](docs/SIGNAL_PROFITABILITY_USER_GUIDE.md)
and [backtesting API/assumptions](docs/SIGNAL_BACKTESTING.md).

Database-backed study entry points:

```bash
PYTHONPATH=src:. python -m research.inflation_states
PYTHONPATH=src:. python -m research.inflation_states.report
PYTHONPATH=src:. python -m research.policy_cycles
PYTHONPATH=src:. python -m research.hiking_cycles
PYTHONPATH=src:. python -m research.equity_treasury
PYTHONPATH=src:. python -m research.vix_regime --reconstruct-market-availability
```

The earlier macro studies write into their existing `results/` directories;
preserve reviewed outputs before deliberately rerunning them. The VIX runner
creates a new run and explicitly labels reconstructed availability.
Study methods and interpretation:
[inflation](docs/INFLATION_STATES.md),
[policy](docs/POLICY_CYCLES.md), [hiking](docs/HIKING_CYCLES.md),
[equity/Treasury](docs/EQUITY_TREASURY.md), and [VIX](docs/VIX_REGIME.md).

Monthly market-regime delivery:

```bash
./monthly-report --check
./monthly-report
./monthly-report --month 2026-10
```

`--check` validates setup and pinned artifacts without refreshing data. A normal
run refreshes inputs, computes, renders, validates, and publishes only on
success. See [monthly operations](docs/MONTHLY_REPORTING.md). The current
configuration targets the sealed 35-measured-ETF baseline dated 2026-11-25;
identity/source gaps and research limitations remain. The expanded live monthly
refresh has not been independently end-to-end verified. Existing archived
delivery and replay checks must not be presented as that verification.

Latest publication: `research/market_regime/monthly_runs/latest.pdf` and
`latest.json`; retained fixed delivery:
`research/market_regime/final_report/report_final.pdf`. Publication receipts
record their actual cutoff; an old PDF is not fresh research.

## Ongoing development

The next work is methodological and engineering validation: reconcile
assumptions across studies, strengthen bias and robustness checks, review
source/identity gaps, and verify expanded refresh/report execution. Existing
tests check concrete behavior, not universal methodological correctness.

Over time the shared foundation should support broader paper-driven strategy
research, portfolio construction, and risk-management experiments. Those are
future research directions, not implemented or validated capabilities inferred
from the current descriptive studies.
