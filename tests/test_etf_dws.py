"""Synthetic fixtures only: no issuer files are committed."""
import pandas as pd

from macrodb.etf import dws


def test_history_reads_footnoted_header_and_change_note(tmp_path):
    path = tmp_path / "HistoricalData.xlsx"
    pd.DataFrame([
        ["**** On 30.11.2023 the ETF changed its underlying benchmark to X", None, None],
        ["ISIN", "LU000TEST0001", None], ["Currency", "EUR", None],
        ["Date", "NAV", "Index Level****"],
        ["02.01.2025", 101.0, None], ["01.01.2025", 100.0, 1000.0],
    ]).to_excel(path, header=False, index=False)
    data = dws.read_history(path, "LU000TEST0001")
    assert list(data["nav"]) == [100.0, 101.0] and list(data["index"]) == [1000.0]
    assert data["currency"] == "EUR" and "changed" in data["benchmark_change_note"]


def test_product_page_uses_annualised_and_calendar_not_rolling_table():
    seven = " ".join(f"{v}.00%" for v in range(1, 8))
    eleven = " ".join(["9.00%"] * 11)
    ten = " ".join(f"{v}.50%" for v in range(10))
    years = " ".join(str(y) for y in range(2016, 2026))
    text = f"""Fund all-in fee (TER) = 0.12%  Distribution policy Capitalizing
Share class currency USD Share class launch date 22/07/2014
Investment methodology Direct Replication Portfolio structure Optimised
Total return (USD) {ten} From Nov 2016 to Nov 2017
Annualised Source: DWS 30/11/2025
Total return (USD) {seven} Benchmark (USD) {seven}
Total return (USD) {eleven} Benchmark (USD) {eleven}
Total return (USD) {ten} Benchmark (USD) {ten} Tracking difference
1Y 2Y 3Y 4Y 5Y 10Y Since launch YTD 1M 3M 6M 1Y 2Y 3Y 4Y 5Y 10Y Since launch {years} """
    page = dws.parse_product_page(text)
    assert page["facts"]["ter"] == "0.12" and page["facts"]["method"] == "Direct Replication"
    assert [(r["years"], r["fund_pct"]) for r in page["annualised"]] == [(1, 1.0), (3, 3.0), (5, 5.0), (10, 6.0)]
    assert page["annualised"][0]["as_of"] == pd.Timestamp("2025-11-30")
    assert page["calendar"][1] == {"year": 2017, "fund_pct": 1.5, "benchmark_pct": 1.5}
