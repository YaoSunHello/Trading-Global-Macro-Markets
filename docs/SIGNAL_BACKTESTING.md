# Reusable signal evaluation and portfolio backtesting

`docs/SIGNAL_DESIGN_GUIDE.md` is the governing contract. `src/signal_backtest/`
implements downstream research without changing MacroDB or migrating any frozen
study. A working simulator is not empirical evidence that a signal is useful.

For a step-by-step research workflow, configurable local-data example and report
interpretation, see the [signal profitability user guide](SIGNAL_PROFITABILITY_USER_GUIDE.md).

## Install and run

Core MacroDB and signal-only evaluation do not import Backtrader. Portfolio mode
requires the optional pinned dependency:

```bash
python3 -m pip install -e '.[dev,backtest]'

# Offline deterministic example: signal labels only.
python3 -m signal_backtest --mode signal --out data/backtests/demo-signal

# Same rule and inputs: labels plus portfolio sizing and execution.
signal-backtest --out data/backtests/demo-portfolio

# Same rule evaluated incrementally at each close.
signal-backtest --signal-mode incremental --out data/backtests/demo-incremental

# Indicator batch calculation; the broker is still event-driven.
signal-backtest --runonce --out data/backtests/demo-runonce

python3 -m pytest -q tests/test_signal_pipeline.py
```

Every output directory must be new. Repeating a command with an existing
directory fails, rather than overwriting anything. Omitting `--out` creates a
timestamped, uniquely named directory under gitignored `data/backtests/`.
The fixture uses no API keys, network, existing database or real securities.

Backtrader `1.9.78.123` was exercised on Python 3.13.2 with pandas 2.2.3 and
NumPy 2.2.4. Other allowed dependency versions require their own checks. Upstream
Backtrader emits Python deprecation warnings; the latest PyPI release is old.
It is GPLv3+, relevant to distribution of an integrated product.

## Component boundaries

| Module | Responsibility |
|---|---|
| `inputs.py` | MacroDB adapter, bounded snapshots, freshness and universe membership |
| `signals.py` | Validated signal contract, common rule, precomputed/incremental generation |
| `market.py` | Observed OHLCV, session clocks and corporate-action conventions |
| `evaluation.py` | Future labels, conditional means, score slopes/rank association, cycle gates |
| `sizing.py` | Persistent desired exposure and all-asset constrained fixed allocation |
| `execution.py` | Optional Backtrader broker, pending-order reconciliation, lifecycle/fill ledger |
| `reporting.py` | Guarded net performance and readable summary |
| `provenance.py`, `pipeline.py` | Freeze/configuration/input/code identities and exclusive run artifacts |
| `example.py` | Offline hand calculation and optional local-database integration |

There is no parameter search, automatic threshold selection, volatility scaling,
or implicit portfolio policy in signal-only evaluation.

## Timing and point-in-time inputs

External timestamps must be timezone-aware and are normalized to UTC. Bare dates
and naive decision timestamps are rejected. Only the MacroDB storage boundary
interprets its naive TIMESTAMP values as UTC.

* **Observation time** describes the economic period or price bar.
* **Availability time** controls when a version becomes visible.
* **Decision time** is an explicitly scheduled session close.
* **Submission time** is that close, after generation and sizing.
* **Fill time** is a later session open. Broker notifications are delivered on
  the simulation's session-close callback and have a separate timestamp.

Snapshot boundaries are inclusive: `effective_available_at <= decision_ts` and
`observation_date <= decision_ts`. Revisions are selected after this filter, per
observation, ordered by availability and Bronze identity. Quality is checked
after selecting the revision: a later missing restatement hides the old value.
No interpolation or forward filling is performed.

Each `InputRequirement` names a series, an explicit maximum age and optionally a
provider. Freshness is measured from the latest observation or availability,
as declared. Missing latest observations and stale histories remain invalid;
they are not replaced by an older, apparently valid observation.

`from_macrodb` reads all versions with `quality="all"`. Omitted providers resolve
to the highest-priority **registry mapping**, not whichever provider happens to
have data in a future sample. The resolved provider is recorded. Prefer explicit
providers for reproducible studies.

`InputPolicy` defaults to excluding ingestion-only, estimated and reconstructed
inputs. Day-granular ALFRED vintages become usable at the **following calendar-day
midnight America/New_York**, including DST; this is a flagged clock reconstruction
and requires `allow_reconstructed=True`. It is not a verified publication clock.
Ingestion-only history becomes usable at its actual stored availability only
when explicitly permitted; permission does not backdate it. Estimates require
actual creation/ingestion timestamps and cannot appear earlier, even if a
reconstruction is configured. All consumed Bronze identities and input hashes
are recorded in the signals.

A rule receives a `Snapshot`, not a database connection, broker, future bar
array or label table. Its `history(series)` returns only currently visible
versions. Precomputation repeatedly calls the same rule on bounded snapshots;
incremental mode calls it at the corresponding Backtrader callback.

### Universe

`Universe` supports a declared fixed asset list, a current snapshot, or explicitly
provided historical membership intervals with `effective_from`, `effective_to`
and `available_at`. Membership revisions are bounded by availability, and
intervals are `[effective_from, effective_to)`.

The repository's `ref_instrument_attribute` S&P 500 membership is a **current
snapshot**, not historical membership. It must not be applied retrospectively.
No adapter fabricates historical membership from it. Supply a genuine historical
membership source centrally before conducting constituent-level historical
research; a fixed current list carries survivorship limitations.

## Rule and signal contract

Implement `SignalRule` with `definition`, `configuration()` and
`evaluate(snapshot, asset_id)`. `MomentumRule` is one fixed, observation-count
lookback demonstration; it measures endpoint fractional return, not annualized
momentum. Missing observations within its required window invalidate it.

`SignalDefinition` declares asset-to-input mappings, rule/version, decision
frequency and supported outputs:

* `score`, with units and direction;
* `long_conditions` (`entry_long`, `exit_long`);
* `short_conditions` (`entry_short`, `exit_short`).

At least one output type is required, not all three. Unsupported values are null.
Evaluators reject unavailable output types. Fixed sizing requires Boolean
conditions; it never invents a threshold for a score-only rule.

Each signal row includes `decision_ts`, `asset_id`, the supported outputs,
`valid`, `invalid_reason`, `available_at`, `rule_id`, `rule_version`,
`input_lineage`, `input_hash` and `availability_warnings`. Invalid rows carry
null actionable outputs and a nonempty reason. Valid neutral conditions are
false; an exit is explicit. Zero score is not automatically an exit.

Rules are holdings-independent. Position-dependent stops belong in a future
explicit trading/risk policy, not hidden inside the signal hypothesis.
Multi-input rules can access additional series declared in the input adapter.

## Signal-only evaluation

`EvaluationSpec` explicitly names own-asset outcome targets, session horizons,
decision frequency, label conventions, optional benchmark, Boolean analyses and
continuous-score analysis. It currently supports observed price outcomes, not
synthetic Treasury models or cross-asset target searches.

* `next_open`, horizon H: start at the first open strictly after the decision;
  end at that session's close plus H-1 sessions. H=1 is next-session
  open-to-close.
* `next_close`, horizon H: start at the first close strictly after the decision;
  end H sessions later. H=1 is next-close-to-following-close.

Both use `end_price / start_price - 1`. Benchmark-relative outcomes subtract the
benchmark return on the **identical timestamps**, not a shifted benchmark
window. Missing benchmark endpoints remain missing. Tail labels are censored,
not zero. Raw prices produce price returns; consistent adjusted prices embed
the declared dividend/corporate-action convention.

Outputs include complete label endpoints, conditional means for true/false
conditions, unconditional means, continuous OLS slopes and Spearman-style rank
correlations, valid/invalid counts, missing benchmark labels and censoring.
These are descriptive, not trading returns or validated forecasts.

Overlapping horizons are not treated as independent observations. Default
`descriptive_only` emits no intervals or p-values. Optional
`whole_cycle_bootstrap` requires explicit nonoverlapping `CyclePeriod` records,
at least **six complete, fully observed independent cycles and 36 eligible
observations per analysis cell**. Invalid scheduled signals, incomplete market
coverage and cycle-crossing endpoints do not qualify. `fully_observed` must be
supported by the study's cycle audit; it is not inferred from row count.

Mean intervals use equal-weight cycle means; slope intervals resample complete
cycles and retain their overlapping observations. The uncertainty-subset
estimate is separate from the full descriptive estimate. Unsupported cells
remain without intervals. Supported intervals are uncertainty descriptions,
not automatic predictive-validation verdicts. Whole cycles are assigned to
design/reserved by cycle start when cycle metadata is supplied. Portfolio
reporting boundaries may not split a declared cycle.

## Sizing and portfolio constraints

`PositionSizer.plan(signals, PortfolioState)` operates on all assets together.
`FixedAllocationSizer` uses targets as **fractions of observable current equity**;
other size interpretations are explicitly rejected by this baseline.
Custom sizing implementations provide `configuration()` and `plan()`, and can
be supplied as `run_pipeline(..., position_sizer=...)`. Their configuration is
frozen before outcomes; the execution boundary validates timestamps, all-asset
coverage, lots, short permissions and portfolio limits. Unsafe plans fail rather
than being silently resized. Custom policies are explicit study extensions, not
automatic optimizations.

`SizingSpec` declares allocation magnitudes, optional per-asset allocations,
per-asset/gross/net limits, reserve, cost buffer, leverage and short permissions,
lot sizes, sharing, rebalancing, invalid response and trading-intent policies.

Allocations are capped downward, never automatically scaled up. Gross budget is
`min(gross_limit, (permitted_leverage - cash_reserve)/(1 + cost_buffer))`.
`pro_rata` shares constrained capital proportionally; `sorted_priority` allocates
in sorted asset-ID order. Net caps reduce the offending side. Units are rounded
toward zero to declared lots, with tolerance for machine-rounding at integer
boundaries. The cost buffer is an explicit sizing assumption, not a fee deducted
again from returns. Reserves cannot guarantee solvency across future price gaps.

Desired weights/units persist independently of actual positions and pending
orders. Default repeated-entry `ignore` does not accumulate or resize a
persistent target. `rebalance` can explicitly refresh a repeated entry.
`on_change` resizes when constrained desired weights change; `scheduled`
rebalances every N **decision events**, subject to weight tolerance.
Persistent units are also rechecked together at observable current prices:
portfolio limits override retention/rebalancing preferences when necessary.
Artifacts distinguish nominal `target_weight` from unit-implied
`requested_weight` and record constraint overrides. Unrepresentable net limits
after lot rounding are rejected, not silently renormalized upward.

Invalid handling:

* `retain`: retain the previous requested units, without invalid-data rebalancing;
* `reduce`: multiply persistent desired weight by the declared fraction **on each
  invalid decision**; restore only through a changed intent;
* `exit`: request flat exposure.

Default conflict precedence is `exit`: same-side entry+exit suppresses entry;
simultaneous long+short entries request flat. Alternatives `error`, `long` and
`short` are explicit. Under directional preference, that entry can override a
same-side exit. Reversals can be ignored, rejected, or `close_then_reverse`.
Short entries require permission; absence of short outputs cannot be silently
interpreted as a short signal.

The current pipeline starts in cash. It does not import live broker holdings.
Requested constraints do not guarantee realized weights stay inside limits
after market moves; both requested and marked realized exposure are exported.

## Execution

Backtrader is imported only inside `run_portfolio`. Supported order execution is
non-cheating `market_next_open`; cheat-on-close/open settings are rejected.
Both precomputed/incremental signal modes and `runonce=False/True` are tested.

Price feeds require synchronized, complete sessions with explicit open and close
timestamps. Mixed calendars, missing prices and invalid OHLC are rejected
instead of interpolated. Sizing reads only current close prices, current equity
and holdings. Future opens/highs/lows are used only by the broker's later fills.

The ledger tracks each broker order by asset and reference, with local stable
references in artifacts. It handles Submitted, Accepted, Partial, Completed,
Canceled, Expired, Rejected and Margin. Cumulative broker fills become incremental
fill rows without double-counting notional or commissions.

Unchanged targets with outstanding orders do not produce new orders. Changed
targets first request cancellation and await notification before replanning.
Default failures block resubmission until desired units change; an explicit
`next_decision` retry policy is available. Reconciliation also runs between
scheduled signal dates so a staged close/reversal can complete.

All reductions are planned first. Additions wait until reductions and required
cancellations are resolved. This conservative two-phase plan can delay an
addition by an extra session; it does not spend anticipated sale proceeds.
Reversals close the old side before opening the new side.
Between scheduled decisions, a staged addition is deferred if its persistent
target has become unsafe at current observable prices/equity. Such deferrals
are exported in `execution_blocks.csv`; reductions may still proceed. The next
decision can produce a newly constrained plan.

Commissions are absolute fractions of fill notional; slippage is an explicit
fraction at the next open. Default slippage caps within OHLC; disabling the cap
leaves an order unmatched if the simulated slippage exceeds the bar range.
Optional volume participation caps each order's per-bar fill and respects lots.
It is not a shared volume budget, queue, spread model or market-impact model.
With daily bars it uses total session volume, not verified volume available at
the opening instant; this is a declared fill-model approximation.
Default fills ignore volume. Market orders do not implement expiry; Expired and
Rejected lifecycle handling is tested directly, while Margin, Partial and
Canceled are also tested through actual Backtrader broker runs.

Cash interest, financing and borrow charges are zero/not modeled. Leverage
permission configures simulated broker buying power, not realistic financing.
Sale proceeds settle immediately in this simulator, not on an exchange T+1/T+2 schedule.
Short availability, borrow recalls, derivatives settlement, exchange auctions,
intraday stops and asynchronous feeds are not implemented. No terminal exit is
forced: open holdings and pending orders are reported.

Never use SYN2Y/SYN8Y Treasury return models as tradable quotes. Existing outcome
models remain in their old studies.

## Price data and optional local MacroDB example

Raw OHLC requires an explicit no-splits-in-sample convention and reports
price-only returns, excluding dividends. A consistently adjusted OHLC feed must
apply the **same adjustment factor to every price field**, with compatible
volume units. It embeds dividends and corporate actions in adjusted-price units;
it does not reproduce historical raw share lots or actual dividend payments.

When local Yahoo OHLCV and adjusted closes exist:

```bash
signal-backtest --local-symbol SPY --sessions 60 \
  --reconstruct-market-availability --mode signal \
  --out data/backtests/local-spy-signal

signal-backtest --local-symbol SPY --sessions 60 \
  --reconstruct-market-availability \
  --out data/backtests/local-spy-portfolio
```

These commands download nothing and open MacroDB read-only. They reject missing
selected fields and absent series. Original adjusted-close availability is
retained; historical close availability is **explicitly reconstructed**, because
the database does not contain original Yahoo vintages. All OHLC are scaled by
`adj_close / close`, and volume by its inverse. Outputs disclose adjusted-unit
simulation and reconstructed availability. This is not verified real-time
evidence or exact raw-price execution. The fixed SPY instrument does not use
today's S&P 500 membership as historical constituents.

Enrich the central database first when an input is missing; do not download a
second standalone dataset inside a rule.

## Provenance, artifacts and metrics

Definitions, sizing/execution/reporting assumptions, decision inputs, signal
identities, outcome-market identities, universe, dependency versions, Git HEAD,
dirty diff hash and pipeline source hashes are sealed **before labels or
portfolio outcomes are calculated**. Consumers verify the seal and identities.
Changing a configuration/input, tampering with the seal, or changing code or
dependencies after freezing raises an error. Failed runs retain a failure
artifact, not a success summary. Existing study artifacts are never overwritten.

Machine-readable CSVs: signals, labels, coverage, invalid counts, signal
evaluation, requested targets, order events, fills, trades, marked positions,
execution constraint deferrals, equity/cash, daily and monthly returns, benchmark curve and optional period
results. JSONs: frozen specification, run metadata and portfolio performance.
`SUMMARY.md` reports coverage, costs, results and limitations.

Metric definitions:

* Total return = final marked equity / starting cash - 1.
* CAGR uses actual elapsed calendar time (365.25 days/year), only after the
  declared minimum calendar history; default one year.
* Volatility = sample standard deviation of arithmetic session returns times
  sqrt(declared sessions/year); default 252, at least 20 return periods.
* Sharpe subtracts a constant annual effective risk-free rate converted to a
  per-session rate; it does not imply that the broker credits cash interest.
  It is null with insufficient observations or zero volatility.
* Initial baseline is excluded from risk statistics. Maximum drawdown includes
  starting cash and uses running marked-equity peaks.
* Turnover is one-way sum(abs(fill notional)/equity at submission), not annualized.
* Commission is paid cash cost. Adverse slippage is versus the execution-bar
  open, already embedded in fills/PnL; never subtract it twice.
* Benchmark is frictionless buy-and-hold from the first session close on the
  declared price basis, not a cost-matched trading strategy.
* Period results retain full-path holdings, trades and costs. No artificial
  re-entry is charged at a design/reserved boundary.

## Hand calculation and acceptance scope

The offline example uses one-session momentum on two fixture assets. DEMO_B is
neutral. DEMO_A goes from close 10 to 12: fixed 50% of 1000 requests
floor(500/12) = **41 shares**. It buys at the following open:

```text
Buy:  41 × 12.12 = 496.92; commission = 4.9692
Sell: 41 ×  9.90 = 405.90; commission = 4.0590
Final cash/equity = 1000 - 496.92 - 4.9692 + 405.90 - 4.0590
                  = 899.9518
Net return = -10.00482%
```

The exit is generated at close 10 and fills at the later open, not that close.
The same entry's one-session signal-only label is next-open 12 to next-close 12,
return **0%**, with no portfolio policy or costs. This deliberate difference
illustrates the two questions rather than profitability.

Acceptance tests cover future-data perturbation/truncation, publication and
revision boundaries, estimates, MacroDB integration, universe membership,
capability validation, exact label endpoints/censoring, independent-cycle gates,
frozen changes, all execution modes, pro-rata order invariance, invalid policies,
conflicts/reversals, pending/partial/canceled/rejected/margin/expired order
states, next-open timing, cash/position/cost reconciliation and metric sampling.
