# Compact evidence from repeated VIX runs

These are historical research results, not current recommended strategies.
On 2026-11-27, three repeated contango/cash runs were consolidated here from
`../runs/`. Their summaries, frozen configurations, metrics, charts, and unique
files are retained. Bulk payloads were removed only where their SHA-256
matched the same relative file in the complete representative below.
The compact folders are not standalone replay bundles.

| Compact archive | Complete representative under `../runs/` | Method |
|---|---|---|
| `20261123T170040-278c71ad/` | `20261123T191305-9be13125/` | Previous-session VIX < VIX3M selects candidate; otherwise cash |
| `20261123T170125-bf69e4de/` | `20261123T191305-9be13125/` | Same contango/cash method |
| `20261123T185614-c2ef62cb/` | `20261123T191305-9be13125/` | Same contango/cash method |

Two other distinct methods remain complete and were not consolidated:

- `../runs/20261123T185556-backwardation-etf-92d1eac6/`: candidate in
  backwardation, otherwise cash.
- `../runs/20261123T192228-2c9d55cb/`: candidate in backwardation, otherwise
  SPY; the current notebook/runner's method.

Frozen metadata may record different original code/configuration hashes even
when exported observations and results match. Keep those records rather than
claiming the entire runs were identical. The older runs used dirty working
trees; their hashes alone do not recover uncommitted historical source.

See [retention and reconstruction guidance](../../../docs/WORKSPACE_RETENTION.md).
