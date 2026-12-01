import pandas as pd
import pytest

pytest.importorskip("pymupdf")
from research.etf_screening import foundation_report as report  # noqa: E402


def test_report_text_carries_no_development_names():
    words = [text for pair in report.PROCESS for text in pair]
    words += [text for row in report.SCREENS for text in row]
    joined = " ".join(words).lower()
    for banned in (".yaml", ".py", ".csv", "config/", "register", "draft"):
        assert banned not in joined


def test_coverage_counts_come_from_the_table_and_must_cover_every_fund():
    columns = ["issuer", "nav_start", "td_basis", "holding_lines"]
    rows = [("iShares", "2020-01-01", "calculated", 10), ("iShares", None, "issuer_reported", 0),
            ("Invesco", None, "issuer_reported", 5)]
    counts = {row["issuer"]: row for row in report.coverage(pd.DataFrame(rows, columns=columns))}
    assert counts["iShares"]["funds"] == 2 and counts["iShares"]["nav"] == 1 and counts["iShares"]["index"] == 1
    assert counts["Invesco"]["holdings"] == 1 and counts["Vanguard"]["funds"] == 0
    with pytest.raises(ValueError):  # an issuer the report does not list would silently drop a fund
        report.coverage(pd.DataFrame(rows + [("Other", None, "issuer_reported", 1)], columns=columns))
