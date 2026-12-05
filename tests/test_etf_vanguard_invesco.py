"""Synthetic fixtures only: no issuer files are committed."""
import pandas as pd
import pytest

from macrodb.etf import invesco, vanguard


def test_vanguard_prices_parse_sept_and_currency_prefix(tmp_path):
    path = tmp_path / "Historical Prices - X.xlsx"
    pd.DataFrame([["This file was downloaded", None, None], ["Date", "NAV (USD)", "Market price (GBP)"],
                  ["17 Sept 2026", "US$139.3041", "£106.77"], ["16 Sept 2026", "US$138.0", "£105.0"]]
                 ).to_excel(path, header=False, index=False)
    nav, column = vanguard.read_prices(path)
    assert column == "NAV (USD)" and nav.iloc[-1] == 139.3041 and nav.index[-1] == pd.Timestamp("2026-09-17")


def test_vanguard_distributions_and_holdings(tmp_path):
    dist = tmp_path / "Distribution History - X.xlsx"
    pd.DataFrame([["Type", "Distribution amount (per unit)", "Ex-dividend date"],
                  ["Income", "US$0.3096", "17 Sept 2026"], ["Income", "US$0.30", "18 Jun 2026"]]
                 ).to_excel(dist, header=False, index=False)
    amounts, kinds = vanguard.read_distributions(dist)
    assert kinds == ["Income"] and amounts[pd.Timestamp("2026-09-17")] == 0.3096
    hold = tmp_path / "Holdings details - X.xlsx"
    pd.DataFrame([["As at 31 Oct 2026", None], ["Ticker", "Holding name", "% of market value"],
                  ["AAPL", "Apple", "60.5%"], [None, "Cash", "39.5%"], ["Total allocation..."]]
                 ).to_excel(hold, header=False, index=False)
    as_of, table = vanguard.read_holdings(hold)
    assert as_of == pd.Timestamp("2026-10-31") and table["weight_pct"].sum() == pytest.approx(100)


CUMULATIVE = ("As of 31 October 2026 Cumulative performance as at 31 October 2026 (%) 1Y 3Y 5Y 10Y Fund inception "
              "ETF 10.00 33.10 61.05 159.37 800.00 Index 9.00 29.50 53.86 136.74 700.00 "
              "Calendar year performance (%) 2025 2024 2023 2022 2021 2020 2019 2018 2017 2016 "
              "ETF 1.00 2.00 3.00 4.00 5.00 6.00 7.00 8.00 9.00 10.00 Index 1.00 2.00 3.00 4.00 5.00 6.00 7.00 8.00 9.00 10.00 "
              "Standardised rolling 12 month performance (%) 10.25 10.24 10.23 10.22 10.21 10.20 10.19 10.18 10.17 10.16 "
              "10.26 10.25 10.24 10.23 10.22 10.21 10.20 10.19 10.18 10.17 "
              "ETF 10.00 10.00 10.00 10.00 10.00 10.00 10.00 10.00 10.00 10.00 "
              "Index 9.00 9.00 9.00 9.00 9.00 9.00 9.00 9.00 9.00 9.00 Source")


def test_invesco_factsheet_annualises_cumulative_and_checks_rolling():
    parsed = invesco.parse_factsheet(CUMULATIVE)
    assert parsed["cumulative"][1] == {"years": 3, "fund_pct": 33.1, "benchmark_pct": 29.5}
    assert invesco.annualise(33.1, 3) == pytest.approx(10.0, abs=0.01)
    checks = invesco.rolling_consistency(parsed)
    assert len(checks) == 8 and all(check["consistent"] for check in checks)


def test_invesco_rolling_inconsistency_is_detected():
    parsed = invesco.parse_factsheet(CUMULATIVE.replace("ETF 10.00 33.10", "ETF 10.00 40.00"))
    assert not all(check["consistent"] for check in invesco.rolling_consistency(parsed))


def test_invesco_weights_read_fraction_and_date(tmp_path):
    path = tmp_path / "Top_10_exposures-holdings.xlsx"
    pd.DataFrame([["Fund", None, None], ["Data as of 30/11/2026", None, None], ["Full name", "ISIN", "Weight"],
                  ["A", "US0000000001", 0.6], ["B", "US0000000002", 0.4], ["Important Information", None, None]]
                 ).to_excel(path, header=False, index=False)
    as_of, table = invesco.read_weights(path)
    assert as_of == pd.Timestamp("2026-11-30") and table["weight_pct"].sum() == pytest.approx(100)
