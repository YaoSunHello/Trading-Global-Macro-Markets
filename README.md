# macrodb — historical financial & economic database

Provider-agnostic, free-data-first database for quantitative research. DuckDB + Parquet,
Bronze → Silver (+ shared reference data). **Gold, signals, features and backtests are out of scope.**

> The database defines the data. Provider adapters determine how to acquire it. Downstream research determines how to use it.

```bash
python3 -m pip install -e '.[dev]'     # or: PYTHONPATH=src
macrodb init && macrodb ingest --provider ecb treasury && macrodb build-silver && macrodb report
python3 -m pytest                       # 97 tests, no network needed
```

| Doc | Contents |
|---|---|
| [docs/SCHEMA.md](docs/SCHEMA.md) | ER diagram, table semantics, point-in-time model, DQ flags |
| [docs/PROVIDERS.md](docs/PROVIDERS.md) | provider status, selection record, **limitations** |
| [docs/ONBOARDING.md](docs/ONBOARDING.md) | add a dataset / add a provider / daily use / Python API |
| [docs/SIGNAL_DESIGN_GUIDE.md](docs/SIGNAL_DESIGN_GUIDE.md) | engineering contract for future strategy work: signal intent, position sizing, Backtrader execution and acceptance checks |
| [docs/VIX_REGIME.md](docs/VIX_REGIME.md) | six independent VIX-regime candidate/SPY tests, frozen baseline, timing and data limitations |
| [docs/MONTHLY_REPORTING.md](docs/MONTHLY_REPORTING.md) | monthly refresh/report command, archived runs and final-export integration requirements |

Layout: `config/` (providers, reference, catalog) · `src/macrodb/` (schema.sql, providers/, ingest, silver, access,
reports, cli) · `tests/` · `data/` (gitignored: DuckDB, raw archive, Parquet, reports).

## Monthly market-regime report

Run `./monthly-report` from this folder. It selects the local environment,
refreshes actual research inputs, computes the current assessment and historical
ETF comparison, and publishes `research/market_regime/monthly_runs/latest.pdf`
after validation. Current reviewed coverage is partial: 23/38 fund lines; FX
and index gaps remain explicit. Use `./monthly-report --check` for setup checks.
See [tomorrow's handoff](docs/TOMORROW_HANDOFF.md) and [monthly operations](docs/MONTHLY_REPORTING.md).

## Deliverable map

1. Schema docs → `docs/SCHEMA.md` · 2. Reference tables → `ref_*` · 3. Bronze → `bronze_observation` ·
4. Silver → `silver_observation` · 5. Adapters → `providers/` (FRED/ALFRED, ECB, Treasury, Yahoo, Stooq) ·
6. Registry → `config/providers.yaml`, `registry.py` · 7. Raw archive → `archive.py`, `prov_raw_response` ·
8. Access → `MacroDB` · 9. Point-in-time → `MacroDB.as_of/vintages`, `availability_*` · 10. Reports → `reports.py` ·
11. Tests → `tests/` · 12. Onboarding → `docs/ONBOARDING.md`.

## Known limitations (details in docs/PROVIDERS.md)

* FRED/ALFRED adapter is live-verified (key via `.env`/`FRED_API_KEY`). Long daily series (>2000 vintage dates, e.g. DGS10) are stored as current values only, without vintages.
* Stooq is currently blocked by a JS challenge; Yahoo is unofficial/personal-use. Both are disabled by default.
* IG, Trading 212, BLS, BEA, Bank of England adapters are not implemented.
* Only FRED/ALFRED provides true vintages; other providers are point-in-time from first ingestion only and are
  flagged `pit_reliable = FALSE`.
* Daily completeness uses weekdays, ignoring exchange holidays.
* Single-writer DuckDB; no concurrent ingestion.

## Inflation-state study (Coding Task 3)

`research/inflation_states/` reframes the question from "predict Treasury returns" to "can inflation level and momentum
states be detected in real time, how stable are they, and do Treasury outcomes differ across them". The earlier factor-vs-Treasury-return forecasting work was removed as irrelevant to section 5.1. Methodology and hypotheses: `docs/INFLATION_STATES.md`.

```bash
PYTHONPATH=src:. python3 -m research.inflation_states          # freeze definitions -> detection -> outcomes -> figures
PYTHONPATH=src:. python3 -m research.inflation_states.report   # results/inflation_states/FINDINGS.md + hypothesis_scorecard.csv
```

Outputs are in `results/inflation_states/` (state history with availability provenance, detection-quality and robustness
tables, conditional Treasury outcomes, drawdown episodes, figures, `FINDINGS.md`). Definitions are frozen and hashed
(`spec_frozen.json`) before outcomes are computed; the outcome stage refuses to run if they change.

## Policy-cycle study (section 5.2)

`research/policy_cycles/` reconstructs official scheduled decisions and intermeeting target changes from
February 1994, classifies four real-time policy states, and evaluates model-estimated 2Y/8Y forward excess
returns plus one fixed long-only 8Y-duration-versus-bills rule. Sources, timing assumptions, costs, cycle
inference limits, the reserved split and the single inflation comparison are documented in
[docs/POLICY_CYCLES.md](docs/POLICY_CYCLES.md). Findings: `results/policy_cycles/FINDINGS.md`.

```bash
PYTHONPATH=src python3 -m macrodb.cli ingest --provider fred fomc
PYTHONPATH=src python3 -m macrodb.cli build-silver
PYTHONPATH=src:. python3 -m research.policy_cycles
```

Policy target series and source-backed FOMC events are ingested centrally by `macrodb` before research.
The study reads DuckDB only; result CSVs are audit exports, not standalone input datasets.

## Hiking-cycle completion study (section 5.3)

`research/hiking_cycles/` compares buying duration at the first scheduled hold with one frozen,
numerical-only completion filter using real-time CPI, ECI wages and long-term expected inflation.
Missing required inputs block activation; communications classification is explicitly deferred.
Methodology: [docs/HIKING_CYCLES.md](docs/HIKING_CYCLES.md).
Findings and frozen inputs: `results/hiking_cycles/`.

```bash
PYTHONPATH=src:. python3 -m research.hiking_cycles
```

## Equity relative strength and Treasury outcomes

`research/equity_treasury/` tests one fixed 42-session cyclical/defensive sector total-return
feature against forward Treasury excess returns and yield changes. SYN8Y/three months is primary;
other targets, horizons and subgroup results are exploratory. Definitions and input hashes freeze
before outcomes, with the existing reserved-cycle split and whole-cycle uncertainty gate.
The [methodology](docs/EQUITY_TREASURY.md) documents the proxy, reconstructed market availability
and data gaps; [findings](results/equity_treasury/FINDINGS.md) distinguish weak descriptive
associations from validated leading information. The feature is a candidate in
`research/signal_pool.yaml`; portfolio allocation rules are unchanged.

```bash
PYTHONPATH=src:. python3 -m research.equity_treasury.run --freeze-only
PYTHONPATH=src:. python3 -m research.equity_treasury
```

## Systematic Trading appendix data sources

Appendix A's eight sources were audited; see [source status and refresh commands](docs/SYSTEMATIC_TRADING_SOURCES.md).
OECD US composite leading indicators are connected and loaded. Kenneth French monthly factor mappings and
an adapter are available but disabled pending a successful download from this environment.

## Reusable signal evaluation and portfolio simulation

`src/signal_backtest/` is a separate downstream package governed by
[the signal design guide](docs/SIGNAL_DESIGN_GUIDE.md). It provides point-in-time
snapshots, validated rules, signal-only forward labels, all-asset fixed sizing,
optional Backtrader execution, guarded performance metrics and frozen run provenance.
Existing studies and their frozen artifacts are unchanged.

```bash
python3 -m pip install -e '.[dev,backtest]'  # Backtrader pinned; core macrodb does not require it
python3 -m signal_backtest --mode signal --out data/backtests/demo-signal
python3 -m signal_backtest --out data/backtests/demo-portfolio
python3 -m signal_backtest --signal-mode incremental --out data/backtests/demo-incremental
```

These offline examples demonstrate correctness, not profitability; each run needs
a new output directory. Start with the
[signal profitability user guide](docs/SIGNAL_PROFITABILITY_USER_GUIDE.md) for
running your own rule and interpreting its signal and net portfolio reports.
[Engineering/API details](docs/SIGNAL_BACKTESTING.md)
cover timing, sizing, order lifecycles, metric definitions and an explicitly
reconstructed local-MacroDB option.
