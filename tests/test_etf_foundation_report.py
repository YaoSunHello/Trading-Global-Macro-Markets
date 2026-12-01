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


def _funds():
    rows = [("A1", "IE0000000001", "iShares", "equity", "EQ-US-LARGE", 0.07, "Physical"),
            ("A2", "IE0000000002", "iShares", "government_bond", "GOV-US-1-3", 0.07, "Physical"),
            ("S1", "IE0000000003", "State Street", "equity_sector", "SEC-US-TECH", 0.15, "Physical"),
            ("V1", "IE0000000004", "Vanguard", "equity", "EQ-DM-LMC", 0.07, "Physical"),
            ("V2", "IE0000000005", "Vanguard", "equity", "EQ-GLOBAL-LMC", 0.14, "Physical"),
            ("X1", "IE0000000006", "Xtrackers", "equity", "EQ-DM-LMC", 0.12, "Physical"),
            ("X2", "LU0000000007", "Xtrackers", "money_market", "MM-EUR", 0.10, "Synthetic"),
            ("I1", "IE0000000008", "Invesco", "equity", "EQ-US-LARGE", 0.05, "Synthetic")]
    return pd.DataFrame(rows, columns=["ticker", "isin", "issuer", "asset_class", "segment", "fee_pct", "structure"])


def test_issuer_table_splits_by_asset_class_and_reads_domicile_from_isin():
    rows = {row["issuer"]: row for row in report.issuer_summary(_funds())}
    assert rows["iShares"]["Equity"] == 1 and rows["iShares"]["Bonds"] == 1
    assert rows["Xtrackers"]["domicile"] == "Ireland, Luxembourg" and rows["Xtrackers"]["Cash"] == 1
    assert rows["Vanguard"]["nature"] == "Low-cost core, 0.07%-0.14%"
    assert rows["Invesco"]["company"] == "Invesco"
    with pytest.raises(ValueError):  # an issuer the report does not list would silently drop a fund
        extra = pd.concat([_funds(), _funds().iloc[[0]].assign(issuer="Other")], ignore_index=True)
        report.issuer_summary(extra)


def test_scope_rows_cover_every_segment_once_and_list_the_selected_etfs():
    segments = ["EQ-US-LARGE", "EQ-DM-LMC", "EQ-GLOBAL-LMC", "EQ-EM-LMC", "SEC-US-TECH", "GOV-US-1-3", "MM-EUR", "MM-USD",
                "IL-US", "CR-USD-IG", "STY-GLOBAL-VALUE", "EQ-US-SMALL"]
    funds = _funds()
    with pytest.raises(ValueError):  # a segment without a row, or funds outside the segments, is an error
        report.scope_rows(funds, segments + ["NEW-SEGMENT"])
    covered = report.scope_rows(funds, segments)
    assert sum(int(row[2][0].split()[0]) for row in covered) == len(funds)
