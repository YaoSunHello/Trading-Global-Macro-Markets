import pandas as pd
import pytest

from research.etf_screening import build_factual_table as table


def test_assets_parse_each_issuer_form():
    assert table.assets_millions("USD 8,444,352,357") == (pytest.approx(8444.352357), "USD")
    assert table.assets_millions("23.26 B GBP") == (pytest.approx(23260.0), "GBP")
    assert table.assets_millions("US$4,093.01") == (pytest.approx(4093.01), "USD")
    assert table.assets_millions("89,402") == (pytest.approx(89402.0), None)
    assert table.assets_millions(None) == (None, None)


def test_dates_income_and_structure_normalisation():
    assert table.parse_date("25/Sept/2013") == pd.Timestamp("2013-09-25")
    assert table.parse_date("07-Jul-2015") == pd.Timestamp("2015-07-07")
    assert table.parse_date("23 July 2019") == pd.Timestamp("2019-07-23")
    assert table.normalise_income("Quarterly Distribution") == "Distributing"
    assert table.normalise_income("Capitalizing") == "Accumulating"
    assert table.structure("Indirect Replication (Swap)") == "Synthetic"
    assert table.structure("Physical Optimised") == "Physical"


def test_tracking_columns_pick_windows_and_keep_basis():
    rows = pd.DataFrame([
        {"isin": "A", "ticker": "A", "years": y, "end": "2026-11-26", "status": "ok", "td_bp": 10.0 * y,
         "te_daily_bp": 1.0, "te_weekly_bp": 2.0, "te_monthly_bp": 3.0 * y, "basis": "calculated"} for y in (1, 3, 5)
    ] + [{"isin": "B", "ticker": "B", "years": 3, "end": "2026-10-31", "status": None, "td_bp": 5.0,
          "te_daily_bp": None, "te_weekly_bp": None, "te_monthly_bp": None, "basis": "issuer_reported"}])
    result = table.tracking_columns(rows).set_index("isin")
    assert result.loc["A", "td_5y_bp"] == 50 and result.loc["A", "te_5y_monthly_bp"] == 15
    assert result.loc["B", "td_basis"] == "issuer_reported" and pd.isna(result.loc["B", "td_1y_bp"])


def test_checklist_covers_all_51_funds():
    checklist = table.read_checklist()
    assert len(checklist) == 51 and checklist["isin"].is_unique


def test_every_segment_has_a_peer_group_and_merges_cover_listed_segments():
    import yaml
    config = yaml.safe_load(table.SEGMENTS.read_text())
    segments = {s["segment_id"]: s["peer_group"] for s in config["segments"]}
    assert len(segments) == 50 and all(segments.values())
    members = [m for group in config["peer_groups"] for m in group["member_segments"]]
    assert sorted(members) == sorted(segments) and len(members) == len(set(members))
    for group in config["peer_groups"]:
        assert all(segments[m] == group["peer_group"] for m in group["member_segments"])


def test_every_asset_class_has_an_uncalibrated_evaluation_profile():
    import yaml
    profile = yaml.safe_load(table.PROFILE.read_text())
    classes = {s["asset_class"] for s in yaml.safe_load(table.SEGMENTS.read_text())["segments"]}
    standards = profile["evaluation_standards"]
    assert set(standards) == classes
    assert all(standard["tolerance_anchors"] is None for standard in standards.values())
    assert all(standard["required_metrics"] for standard in standards.values())
