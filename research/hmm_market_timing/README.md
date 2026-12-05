# Daily HMM market timing · exploratory v1

Open `01_hmm_regime_forecast_v1.ipynb`. The user confirmed **five** latent
states. Allocation backtesting is reserved for v2.

From the repository root, with Python 3.12:

```sh
python -m venv .venv-hmm312
.venv-hmm312/bin/python -m pip install -e '.[hmm-study,dev]'
PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.run
PYTHONPATH=src:. .venv-hmm312/bin/python -m pytest tests/test_hmm_research.py tests/test_market_regime.py -q
```

Select that environment as the Jupyter kernel. The notebook defaults to
creating a fresh experiment. Its alternate inspection mode uses the most
recent completed local run. Each experiment retains its exact data, code,
configuration, dependency identities, preprocessing and fitted parameters.
No model or source collection runs on import.

`study_plan.yaml` records the pre-outcome methodology and reuse search;
`data_requirements.yaml`, `data_catalog.csv` and `gap_assessment.json` retain
the read-only inventory evidence. `src/research_library/hmm.py` contains the
registered numerical components; `run.py` orchestrates the study and
`data.py` adapts existing source preparation to missing local raw archives.
The original detector and sealed releases are unchanged.

The retained inventory was generated with `macrodb catalog-report` and
`macrodb assess-data`. The v1 requirements subsequently removed SPY because
allocation is out of scope; the same completed catalog snapshot was reassessed
through `macrodb.research.assess_gaps`, with its new requirements hash retained.
No new downloads were necessary for this historical experiment. Stored Yahoo
series are reused, not replaced by notebook-local downloads. Stale latest
endpoints remain visible; forecasts with incomplete inputs or undefined labels
are not scored. Data are not presented as fresh live forecasts.

Expected pre-inception gaps in copper/gold and breakevens cannot be repaired
by downloading invented earlier history. The preserved Brent release floor
restricts the all-feature sample. Missing Yahoo raw response bodies are listed
in each run's input identity record; source replay remains incomplete even
though the exact consumed Silver versions are frozen.

The study uses summed five-category Brier loss (0–2), on identical valid dates
for all benchmarks. Transition windows and target-session transition dates
are reported separately. Overlapping forecasts, correlated features, seed
sensitivity, Gaussian assumptions and revision bias remain limitations.
Passing engineering tests or lower 21-session Brier loss is not evidence of
lower portfolio drawdown. No approved research release is published here.

Notebook charts register licensed local fonts and reuse `research_reporting`.
Notebook prose follows the local Jupyter UI font. No PDF is produced.

## Five-horizon extension

`02_hmm_forecast_horizons_v1.ipynb` and `HORIZON_COMPARISON.md` compare tomorrow,
one week, one month, three months and six months using the exact original
fits. The v1 notebook and outputs are preserved. Reproduce with:

```sh
PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.horizon_comparison
```

The primary comparison uses common forecast dates and both simple benchmarks,
with paired block uncertainty, yearly and transition subsets, and all
nonoverlapping forecast offsets. One month is the provisional next-stage
candidate; no horizon passes the strict full support gate. See the findings
for why this is not a validated regime-change or allocation signal.

## Preliminary portfolio v2 · FX omitted by owner instruction

`03_hmm_portfolio_v2_native.ipynb` and `V2_NATIVE_RESULTS.md` reuse the original
35 verified ETFs and their observed native-currency adjusted returns. The
pre-outcome choices are in `v2_study_plan.yaml`. No US replacements or FX
conversion were introduced. This is not an actual base-currency unhedged
account simulation. Reproduce with:

```sh
PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.portfolio_v2
```

The monthly blend reduces SPY drawdown but fails the full success criteria.
Its growth trails the rule comparator at the primary cost assumption, time
under water does not improve, and the capped-SPY control has higher growth
and lower drawdown. See the retained diagnostics rather than interpreting
lower drawdown alone as investment success.

## Paired, transition-timing and parameter diagnostics

`04_hmm_paired_timing_sensitivity.ipynb` and `DIAGNOSTIC_RESULTS.md` compare
HMM probabilities with matched fixed-initial and expanding training frequencies,
audit retrospective market-turn lags, and test 2/3-state HMMs with 3/10-year
trailing estimation windows. The plan was frozen in `diagnostic_study_plan.yaml`.

```sh
PYTHONPATH=src:. .venv-hmm312/bin/python -m research.hmm_market_timing.diagnostics
```

The paired block-bootstrap Sharpe and Sortino differences do not establish a
positive incremental HMM edge. The 172 new refits do not reveal a reliable
positive alternative. Timing shows late defensive/risk-on crossings but cannot
causally attribute the full SPY growth gap. The diagnostic initially exposed
turning-point boundary/censor issues; the final run corrects those measurements
without changing trading/model thresholds, and retains the earlier run.
The full ten-year-window subperiod starts on 15 April 2021.

This uses the same original ETF native-currency approximation, with FX omitted.
It is not the exact studentized Ledoit-Wolf test, an alpha finding or an
independent holdout. Presentation-only charts can be generated for a fresh run
with `python -m research.hmm_market_timing.diagnostic_report`; existing
presentation folders are preserved.

## Input-market risk validation

See [05_hmm_input_risk_validation.ipynb](05_hmm_input_risk_validation.ipynb) and the [study/results index](risk_filter_validation/README.md). This isolates HMM information versus an all-input matched risk baseline; it does not rerun allocations.

## Simple three-state volatility test

Open [06_hmm_three_state_volatility.ipynb](06_hmm_three_state_volatility.ipynb) for the one-month HMM-versus-persistence comparison. [Results](three_state_volatility/README.md).

## Minimally transformed market inputs

[07_hmm_minimal_inputs_volatility.ipynb](07_hmm_minimal_inputs_volatility.ipynb) tests daily returns, VIX and basis-point changes against the unchanged-volatility benchmark only. [Results](minimal_input_volatility/README.md).

## Risk direction classification

[08_hmm_risk_direction.ipynb](08_hmm_risk_direction.ipynb) tests increase/stable/decrease probabilities against always stable. [Results and block-sensitivity caveat](direction_classification/README.md).
