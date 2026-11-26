"""Pre-results researcher ranking rules; no optimisation or simulated fillers."""
import numpy as np


def rank_candidates(metrics, identities, regime, *, sample="own_life", overlay="all", variant="base"):
    eligible = metrics[(metrics.regime == regime) & (metrics["sample"] == sample) &
                       (metrics.overlay == overlay) & (metrics.variant == variant) &
                       metrics.sufficient.eq(True) & metrics.risk_adjusted_eligible.eq(True) &
                       np.isfinite(metrics.sharpe)]
    eligible = eligible.merge(identities, on="instrument_id", validate="one_to_one")
    basis = eligible.get("return_basis")
    comparable = eligible.currency.eq("USD") if basis is None else (
        eligible.currency.eq("USD") | basis.eq("own_currency"))
    eligible = eligible[comparable & eligible.source_verified.eq(True)]
    eligible["_display_sort"] = eligible.display_label.str.casefold()
    eligible = eligible.sort_values(["sharpe", "_display_sort", "isin", "ticker"],
                                    ascending=[False, True, True, True], kind="stable")
    eligible["rank"] = np.arange(len(eligible)) + 1
    k = min(5, len(eligible) // 2)
    top = eligible.iloc[:k].copy()
    bottom = eligible.iloc[-k:].sort_values(["sharpe", "_display_sort", "isin", "ticker"],
                                          ascending=[True, True, True, True], kind="stable") if k else eligible.iloc[:0]
    return tuple(frame.drop(columns="_display_sort") for frame in (top, bottom, eligible))
