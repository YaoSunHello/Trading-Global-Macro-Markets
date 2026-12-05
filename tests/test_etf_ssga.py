"""Synthetic fixtures only: no issuer files are committed."""
import pandas as pd
import pytest

from macrodb.etf import ssga
from research_library.etf import returns

DATES = pd.bdate_range("2025-01-01", periods=5)


def test_split_needs_share_count_confirmation():
    nav = pd.Series([100.0, 101.0, 4.04, 4.08, 4.10], index=DATES)
    shares = pd.Series([10, 10, 250, 250, 251], index=DATES)
    assert returns.detect_splits(nav, shares) == {DATES[2]: 25.0}
    assert returns.detect_splits(nav, pd.Series(10, index=DATES)) == {}  # a crash is not a split


def test_total_return_adjusts_split_and_reinvests_distribution():
    nav = pd.Series([100.0, 100.0, 50.0, 49.0, 49.0], index=DATES)
    original = nav.copy()
    adjusted, levels = returns.total_return(nav, {DATES[2]: 2.0}, pd.Series({DATES[3]: 1.0}))
    assert list(adjusted) == [50.0, 50.0, 50.0, 49.0, 49.0]
    assert levels.iloc[-1] == pytest.approx(1.0)  # price fall equals the distribution
    pd.testing.assert_series_equal(nav, original)


def test_distribution_before_split_is_scaled():
    nav = pd.Series([100.0, 98.0, 49.0], index=DATES[:3])
    _, levels = returns.total_return(nav, {DATES[2]: 2.0}, pd.Series({DATES[1]: 2.0}))
    assert levels.iloc[-1] == pytest.approx(1.0)


def test_factsheet_parsing_takes_net_and_latest_date():
    text = """ISIN IE000TEST0001
Index Name Example Capped
35/20 Index
Index Ticker EXMPL
TER 0.15%
Income Treatment Accumulation
30 September 2025
31 October 2025
Performance
 Index Fund Gross Difference Fund Net Difference
Annualised Returns (%)
1 Year 14.22 14.31 0.08 14.14 -0.09
10 Year - - - - -
Cumulative Performance (%)
"""
    parsed = ssga.parse_factsheet(text)
    assert parsed["as_of"] == pd.Timestamp("2025-10-31")
    assert parsed["facts"]["index_name"] == "Example Capped 35/20 Index"
    assert parsed["published"] == [{"as_of": parsed["as_of"], "years": 1, "fund_pct": 14.14, "benchmark_pct": 14.22}]
