# Signal generation and strategy engineering guide

Adopted 23 November 2026 as the engineering contract for future strategy work.
Signal generation, position sizing and execution are separate components.
Backtrader runs the timeline; each component sees only information available at
that point. This guides downstream strategy work; the database retains its
existing responsibility for data, provenance and availability.

## 1. Signal generation: express the hypothesis

Each rule produces a time series per asset. These may be stored as time × asset
matrices, but each value must have a clear meaning.

| Output | Required meaning |
|---|---|
| `score` | Raw model value, with documented units and direction |
| `entry_long`, `exit_long` | Explicit Boolean conditions |
| `entry_short`, `exit_short` | Explicit conditions where shorting is supported |
| `valid` | Whether required inputs are available and sufficiently fresh |
| `available_at` | Earliest time the signal may be consumed |

Rules:

- Use database inputs filtered by their availability timestamps, not just observation dates.
- Freeze thresholds, lookbacks and decision frequency before evaluating performance.
- Keep missing/invalid distinct from neutral, and neutral distinct from exit.
- Specify conflicting-condition precedence, repeated-entry behavior and reversal behavior.
- Do not let signal generation depend on current holdings unless the hypothesis explicitly requires it. Holding-dependent stops belong in trading/risk logic.

Signals can be computed beforehand or incrementally inside Backtrader. Both
implementations should produce the same values at each decision time, without
access to future observations.

## 2. Position sizing: convert intent into requested exposure

Sizing takes the signal, current portfolio state and a declared sizing policy.

Start with a simple baseline: fixed allocation per active asset, subject to
portfolio limits. Evaluate volatility scaling or other sizing methods as separate
configurations, not hidden improvements to the signal.

The policy must declare:

| Decision | Examples |
|---|---|
| Size interpretation | Target units, target notional or target portfolio weight |
| Exposure limits | Per-asset maximum, gross/net limits, leverage |
| Shared-capital allocation | Pro-rata allocation or deterministic priority |
| Rebalancing | Entry/exit only, scheduled, or tolerance-based |
| Operational constraints | Lot sizes, cash reserve, costs, shorting permissions |
| Invalid-signal response | Retain, reduce or exit under an explicit policy |

Calculate all assets’ desired exposures together before issuing orders.
Otherwise, asset iteration order can unintentionally decide which trades get
the cash.

For example, target units can be calculated from target weight and portfolio
equity using a currently observable reference price. The eventual fill price is
unknown, so retain a cash buffer and handle rejected or partially filled orders.

## 3. Backtrader execution: reconcile targets with reality

At each decision event:

```text
Available database information
    → signal conditions
    → desired exposures across assets
    → portfolio constraints
    → reconcile holdings and pending orders
    → submit/cancel orders
    → broker fills
    → update actual positions and cash
```

Track pending orders to avoid duplicate submissions. Specify execution timing
explicitly; a close-derived signal normally cannot trade at that same close.
Record requested exposure separately from actual holdings.

## 4. Minimum acceptance checks

Before trusting a strategy:

- Truncating future data must not change earlier signals or decisions.
- Missing/stale inputs must trigger the declared policy.
- Repeated signals must not accidentally accumulate positions.
- Competing trades must respect shared cash and exposure limits.
- Fill timing, costs, cash and position accounting must reconcile.

The reusable interface is therefore: a signal rule supplies intent; a sizing
policy supplies desired exposure; Backtrader determines what actually executes.
Neither a buy/sell signal nor a target-weight matrix needs to be mandatory for
every strategy.
