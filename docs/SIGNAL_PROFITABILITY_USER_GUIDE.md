# User guide: evaluating signal information and strategy profitability

This guide explains how to generate and read reports with the repository's
`signal_backtest` pipeline. It cannot generate a profitable signal on demand.
The output is evidence about a declared rule under declared assumptions, not a
promise of future returns.

There are two different questions:

| Question | Run | Main output |
|---|---|---|
| Does the signal relate to subsequent asset outcomes? | Signal-only evaluation | `signal_evaluation.csv` |
| Does trading it produce attractive net portfolio returns? | Signal evaluation plus portfolio backtest | `performance.json` and `equity_curve.csv` |

A signal can look informative yet lose money after costs, sizing and timing.
A strategy can make money simply by holding a rising market, without its signal
adding useful information.

## 1. Install and confirm the workflow

Run commands from the repository root:

```bash
python3 -m pip install -e '.[dev,backtest]'

# Offline signal-only analysis.
python3 -m signal_backtest --mode signal

# Offline analysis plus a portfolio backtest using the same rule.
python3 -m signal_backtest

# Same calculation with signals generated incrementally during the simulation.
python3 -m signal_backtest --signal-mode incremental
```

Each command prints a new run directory under `data/backtests/`. Open its
`SUMMARY.md`. You can supply `--out data/backtests/my-unique-run`, but that
directory must not already exist. Never overwrite an earlier run.

These commands use five handcrafted sessions, not real market data. The
portfolio should finish at **899.9518 from 1,000**, a **-10.00482%** net return.
The loss is deliberate: this example checks accounting, not investment skill.
CAGR and Sharpe are unavailable because five sessions are insufficient.

**Important:** the demonstration uses **1% commission and 1% slippage per
side**. Those are illustrative stress assumptions, not recommended brokerage
estimates. The CLI currently runs this fixed demonstration; changing a rule,
lookback, sizing or costs requires the Python interface in section 4.

## 2. Write down the hypothesis before looking at results

For each new signal, declare the following:

| Item | Example of a declaration, not a recommendation |
|---|---|
| Asset universe | One observed ETF, SPY |
| Signal hypothesis | Positive trailing momentum precedes stronger subsequent returns |
| Score | Twenty-observation price return, expressed as a fraction |
| Entry and exit | Enter above +2%; exit below -2%; otherwise retain intent |
| Decision schedule | Each selected session close |
| Outcome labels | Next-open to close, over 5, 21 and 63 sessions |
| Allocation | 50% of current equity when active; no shorts or leverage |
| Costs | Commission and slippage separately, based on the intended venue |
| Comparison | Unconditional asset outcomes and frictionless buy-and-hold |
| Data limitations | Historical price availability reconstructed where necessary |

Choose a primary horizon and acceptance criteria in advance. Additional
horizons are exploratory unless explicitly declared otherwise. Do not select
the best threshold, date range or transaction-cost assumption after seeing
returns and then present that choice as an independent test.

The pipeline freezes the configuration and input identities before calculating
outcomes. That protects reproducibility; it does **not** make a hypothesis
preregistered if you have already inspected the same market outcomes.

## 3. Prepare the data centrally

**Enrich MacroDB first.** Research must use the existing database rather than
download an independent dataset inside a signal rule.

For portfolio execution, the selected instruments need complete, synchronized
OHLCV bars and explicit session clocks. The local example also requires
adjusted closes. Synthetic Treasury targets such as SYN2Y/SYN8Y are outcome
models, not executable instrument prices.

For signals, use observation history and the versions available at each
decision. A historical observation date alone does not establish that the value
was known then. Missing or stale inputs must remain identifiable.

The optional local helper reads existing Yahoo series without downloading:

```bash
python3 -m signal_backtest --local-symbol SPY --sessions 252 \
  --reconstruct-market-availability --mode signal

python3 -m signal_backtest --local-symbol SPY --sessions 252 \
  --reconstruct-market-availability
```

These still use the demonstration's one-observation momentum rule and 1%/1%
costs. Use them to confirm local integration, not as a ready-made strategy.

The reconstruction flag is an explicit concession: original Yahoo daily
vintages are unavailable. The helper assumes restated historical adjusted
prices were known at their session closes. It adjusts all OHLC consistently
and scales volume inversely. These are adjusted-unit simulations, not exact
historical raw-share execution or verified real-time evidence.

If required series or fields are missing, enrich the database through the
existing ingestion workflow; see [ONBOARDING.md](ONBOARDING.md). Do not remove
availability checks to obtain a longer backtest.

## 4. Configure your own run through Python

The following is a runnable template using the existing local-data helper and
built-in momentum rule. It reads MacroDB only and creates a new run. It requires
local SPY OHLCV and adjusted-close data; it does not fetch missing data.

The 20-observation lookback, thresholds, horizons and costs below are
**illustrations, not selected profitable parameters**.

```bash
python3 - <<'PY'
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from signal_backtest.evaluation import EvaluationSpec
from signal_backtest.example import local_fixture
from signal_backtest.execution import ExecutionSpec
from signal_backtest.pipeline import run_pipeline
from signal_backtest.reporting import ReportingSpec
from signal_backtest.signals import MomentumRule, SignalDefinition
from signal_backtest.sizing import SizingSpec

inputs, markets, decisions = local_fixture(
    "SPY", sessions=756, reconstruct=True
)

definition = SignalDefinition(
    rule_id="spy_momentum_20obs",
    version="1",
    asset_series={"SPY": "SPY.adj_close"},
    outputs=("score", "long_conditions"),
    score_units="fractional_return",
    score_direction="higher means stronger trailing return",
)
rule = MomentumRule(
    definition,
    lookback=20,
    entry_threshold=0.02,
    exit_threshold=-0.02,
)

evaluation = EvaluationSpec(
    targets=("SPY",),
    horizons_sessions=(5, 21, 63),
    label_start="next_open",
    conditions=("entry_long", "exit_long"),
    continuous=True,
    dependence="descriptive_only",
)
sizing = SizingSpec(
    allocation=0.50,
    per_asset_limit=0.50,
    gross_limit=0.90,
    net_max=0.90,
    cash_reserve=0.10,
    cost_buffer=0.001,
    allow_short=False,
    invalid_response="retain",
    repeated_entry="ignore",
    rebalance="on_change",
)
execution = ExecutionSpec(
    initial_cash=100_000,
    commission_fraction=0.0005,
    slippage_fraction=0.0005,
    signal_mode="precomputed",
)
reporting = ReportingSpec(
    benchmark="SPY",
    sessions_per_year=252,
    annual_risk_free=0.0,
)

out = Path("data/backtests") / (
    datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    + "-spy-momentum-" + uuid4().hex[:8]
)
result = run_pipeline(
    out, rule, inputs, markets, decisions,
    evaluation=evaluation,
    sizing=sizing,
    execution=execution,
    reporting=reporting,
    mode="both",
)
print("Read:", out / "SUMMARY.md")
print("Net portfolio return:", result["performance"]["total_return"])
PY
```

Change `mode="both"` to `mode="signal"` to omit portfolio simulation. Change
`signal_mode` to `"incremental"` to evaluate the same rule at each decision.
Use a new rule version when changing its definition, and retain every run.

### What the example actually does

The score is `latest_price / price_20_observations_earlier - 1`.
`0.02` means 2%, not 0.02%. A score above +2% requests long entry; below -2%
requests exit. Inside that band, both conditions are false: this is **neutral
intent, not a command to close**.

When active, the sizing baseline initially requests approximately half the
portfolio's equity in whole shares. It does not buy another 50% every time the
entry condition remains true. `on_change` does not continuously restore the
portfolio to exactly 50%; requested positions persist, subject to constraints.
The policy retains intent on invalid signals; use `invalid_response="exit"`
only if exiting on missing/stale information is the policy you intend to test.

Here `0.0005` is **5 basis points**, or 0.05%, for each commission/slippage
setting. They are separate costs. `cost_buffer` reduces the sizing budget; it
is not another fee charged to returns.

The outcome horizons do **not** define portfolio holding periods. Signal-only
labels ask what happened over each forward window. The strategy continues to
hold until its exit/trading policy changes.

If you want benchmark-relative **signal labels**, set
`EvaluationSpec(benchmark=...)` to another instrument present in `markets`.
Setting SPY as its own signal-label benchmark would subtract SPY from itself
and produce zero relative outcomes. `ReportingSpec(benchmark="SPY")`, by
contrast, compares the portfolio path with SPY buy-and-hold.

## 5. Read the report in this order

| Artifact | What to check |
|---|---|
| `SUMMARY.md`, `run_metadata.json` | Successful completion, assumptions, reconstructed availability and universe warnings |
| `signal_coverage.csv`, `invalid_signals.csv` | How much of the intended sample is usable, and why observations are excluded |
| `signals.csv` | Scores, actual Boolean conditions, validity, availability and input lineage |
| `labels.csv` | Exact forward endpoints, realized outcomes and tail censoring |
| `signal_evaluation.csv` | Conditional outcomes and continuous-score associations, with sample/dependence gates |
| `performance.json` | Net return, risk metrics, costs, turnover and benchmark comparison |
| `equity_curve.csv`, `periodic_returns.csv`, `monthly_returns.csv` | Portfolio path, drawdowns and concentration of gains |
| `requested_targets.csv`, `positions.csv` | Desired exposure versus actual realized holdings |
| `orders.csv`, `fills.csv`, `execution_blocks.csv` | Order failures, delayed/partial fills, cancellation and unsafe-addition deferrals |
| `trades.csv` | Trade lifecycle and closed-trade net PnL |
| `spec_frozen.json` | Exact configuration, input hashes, code and dependency identity |

`failure.json` means the run failed. Do not treat artifacts from that directory
as a completed profitability report.

### Interpreting signal-only results

Filter `signal_evaluation.csv` by asset, horizon, outcome and sample first.
The `sample="all"` rows overlap the design/reserved rows; do not add them up.
Likewise, horizons reuse decisions and must not be summed as independent
observations.

For `entry_long=true`, compare the mean forward return against
`entry_long=false` and `unconditional`, along with sample counts. An entry
group with positive returns is not necessarily useful if unconditional
returns are just as strong. The evaluator reports the group estimates, not an
automatically validated entry-versus-nonentry difference.

For `continuous_score`, `descriptive_estimate` is an OLS slope. In the template,
both score and returns use fractions: multiply the slope by `0.01` to obtain
the modeled return difference for a **one-percentage-point** score increase.
`rank_correlation` is rank association, not a portfolio Sharpe or trading
return. Exit-condition labels are also subsequent **asset** returns, not
automatically short-trade profits.

Forward labels are gross asset outcomes. They do not include the portfolio's
fees or cash allocation. With `next_open`, H=1 means next-session
open-to-close; H=21 ends at the 21st session's close counting the entry session.
Overlapping labels cannot be compounded into strategy equity.

Default results are descriptive: confidence intervals are absent. Optional
whole-cycle uncertainty requires audited cycle definitions and at least six
complete, covered independent cycles and 36 eligible observations per cell.
Do not treat hundreds of overlapping daily observations as hundreds of
independent experiments.

### Interpreting portfolio profitability

Start with `total_return`, `maximum_drawdown`, commission and slippage, then
examine the benchmark and return path.

* **Total return** includes costs and marked open holdings, not just closed trades.
* **CAGR** requires enough calendar history; default minimum is one year.
* **Volatility and Sharpe** require at least 20 return periods by default.
  Null is "not estimable under the declared gate," not zero.
* **Sharpe** uses the declared annual risk-free assumption. Uninvested broker
  cash still earns zero; that assumption is not interest credited to cash.
* **Turnover** is one-way traded notional relative to equity at submission.
  High turnover can make small-looking transaction costs material.
* **Slippage cost** is already embedded in fill prices and net returns. Do not
  subtract it again.
* **Benchmark return** is frictionless buy-and-hold from the first close. A
  partially invested strategy is not automatically risk-matched to that benchmark.
* **Final equity** can contain open positions; no final liquidation is forced.
  Pending orders and rejected additions can make realized exposure differ from
  what the strategy requested.

Do not decide solely from total return or a high Sharpe. Check whether returns
come from a few trades, one market episode, exposure to the benchmark or
unsupported historical availability.

## 6. Test robustness without turning it into parameter selection

Before outcome inspection, declare a primary configuration and any small,
economically motivated stress checks. Examples include higher costs, a more
conservative invalid-input policy, and a reserved evaluation period. Keep each
configuration and result, including unfavorable outcomes.

To report design/reserved periods through Python, supply the same
timezone-aware boundary to `EvaluationSpec(reserved_from=...)` and
`ReportingSpec(reserved_from=...)`. Choose the boundary before evaluating the
rule. If independent cycles are declared, respect whole-cycle assignments and
do not split a cycle with the portfolio reporting boundary.

Changing the split does not create blind out-of-sample evidence if you have
already seen those outcomes. Repeatedly modifying a rule against a reserved
period contaminates that period.

The engine currently supports daily synchronized bars and next-open market
orders. It does not model financing, stock borrow, settlement delays, exchange
queues or realistic market impact. Volume participation is a per-order
approximation using total session volume, not verified opening liquidity.
These limitations matter when translating attractive backtests into deployment.

## 7. Adding a signal other than momentum

Implement a rule outside `macrodb` with:

1. A `SignalDefinition` declaring its assets, version and supported outputs.
2. `configuration()` returning its complete fixed specification.
3. `evaluate(snapshot, asset_id)` returning supported outputs, validity,
   availability and input lineage from the bounded snapshot.

Use the existing
[`MomentumRule`](../src/signal_backtest/signals.py) as a small example and
[SIGNAL_BACKTESTING.md](SIGNAL_BACKTESTING.md) for the full contract.
Do not give the rule future outcome labels or a full unfiltered price array.

A score-only rule can use continuous evaluation with `conditions=()`, but the
fixed sizing baseline requires explicit Boolean conditions. A conditions-only
rule must set `continuous=False`. Unsupported combinations are rejected rather
than assigned an invented threshold.

For verified point-in-time database inputs, construct
`PointInTimeInputs.from_macrodb(...)` with explicit series/provider requirements
and freshness limits. Build execution prices separately on a declared
corporate-action basis. Do not copy the Yahoo reconstruction into macro release
data: macro vintages, publication clocks and estimates have different timing.
The current S&P 500 membership snapshot is not historical constituent history.

Add deterministic tests for the rule's economic calculation and publication
boundaries, and verify that changing future data does not alter earlier signals.
Then run the existing pipeline acceptance tests:

```bash
python3 -m pytest -q tests/test_signal_pipeline.py
```

## Troubleshooting

| Symptom | Action |
|---|---|
| Existing output directory | Choose a new directory; preserve the old run |
| Unknown series or missing OHLCV | Enrich the central database first |
| No usable historical signals | Check availability policy, source vintages, freshness and warm-up history |
| No trades despite valid signals | Inspect entry conditions, retained intent, lot rounding and exposure constraints |
| Rejected or Margin orders | Inspect future price gaps, sizing buffer and available cash; rejection is not a fill |
| Several Partial notifications | Inspect remaining size and participation; do not count notifications as distinct trades |
| Missing confidence intervals | Check independent-cycle/sample gates; do not replace them with naive IID tests |
| Missing CAGR/Sharpe | Check duration, return count and zero-variance guards |
| Frozen identity mismatch | Start a new run for changed code, inputs or assumptions; do not edit the old seal |

**A responsible conclusion distinguishes three levels:** the implementation
works; the sample shows descriptive signal information; independently
validated evidence supports trading the signal net of realistic costs. This
pipeline enables those investigations but does not automatically establish
the third.
