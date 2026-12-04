import numpy as np
import pandas as pd
import pytest

from research.etf_screening import scoring

CFG = scoring.load_scoring()


def fund(ticker, segment="EQ-US-LARGE", td=0.0, te=3.0, fee=0.07, basis="calculated", asset_class="equity", **extra):
    row = {"ticker": ticker, "isin": ticker, "segment": segment, "asset_class": asset_class, "td_3y_bp": td, "td_1y_bp": np.nan,
           "te_3y_monthly_bp": te, "fee_pct": fee, "td_basis": basis, "reader_flags": ""}
    row.update(extra)
    return row


def test_anchored_rating_hits_the_anchors_and_clips():
    anchors = [5, 15, 30]
    assert scoring.anchored_rating(5, anchors) == 5
    assert scoring.anchored_rating(15, anchors) == 3
    assert scoring.anchored_rating(30, anchors) == 1
    assert scoring.anchored_rating(0, anchors) == 5 and scoring.anchored_rating(99, anchors) == 1
    assert scoring.anchored_rating(10, anchors) == pytest.approx(4.0)
    assert np.isnan(scoring.anchored_rating(np.nan, anchors))


def test_positive_tracking_difference_is_not_penalised_but_large_ones_are_flagged():
    out = scoring.score_efficiency(pd.DataFrame([fund("A", td=40.0, fee=0.07)]), CFG).iloc[0]
    assert out["td_rating"] == 5 and "check_return_basis" in out["score_flags"]
    out = scoring.score_efficiency(pd.DataFrame([fund("B", td=3.0, fee=0.07)]), CFG).iloc[0]
    assert "check_return_basis" not in out["score_flags"]


def test_missing_tracking_error_rescales_weights_and_lowers_confidence():
    out = scoring.score_efficiency(pd.DataFrame([fund("A", td=-5.0, te=np.nan, fee=0.07, basis="issuer_reported")]), CFG).iloc[0]
    assert out["elements_used"] == "td+ocf"
    assert out["efficiency_rating"] == pytest.approx((5 * 0.5 + 5 * 0.2) / 0.7, abs=0.01)
    assert "efficiency_incomplete:te_missing" in out["score_flags"] and out["confidence"].startswith("low")


def test_no_inputs_means_not_scored_never_zero_or_three():
    row = fund("A", td=np.nan, te=np.nan, fee=np.nan)
    out = scoring.score_efficiency(pd.DataFrame([row]), CFG).iloc[0]
    assert np.isnan(out["efficiency_rating"]) and out["efficiency_action"] == "Insufficient evidence"


def test_action_bands_follow_the_rating():
    assert scoring.action_for(4.2, CFG)[1] == "Use"
    assert scoring.action_for(3.0, CFG)[1] == "Use"
    assert scoring.action_for(2.5, CFG)[1] == "Look for alternatives"
    assert scoring.action_for(1.4, CFG)[1] == "Seek better ETFs"


def test_scoring_one_fund_does_not_change_when_another_is_added_to_a_small_segment():
    base = scoring.score_efficiency(pd.DataFrame([fund("A", td=-12.0, te=6.0, fee=0.15)]), CFG).iloc[0]
    both = scoring.score_efficiency(pd.DataFrame([fund("A", td=-12.0, te=6.0, fee=0.15), fund("B", td=-1.0, te=2.0, fee=0.05)]), CFG)
    assert both.loc[both.ticker == "A", "efficiency_rating"].iloc[0] == base["efficiency_rating"]
    assert set(both["rating_method"]) == {"anchored"}


def test_segment_with_ten_funds_switches_to_percentile_ratings():
    funds = [fund(f"F{i}", td=-float(i), te=float(i), fee=0.05 + 0.01 * i) for i in range(10)]
    out = scoring.score_efficiency(pd.DataFrame(funds), CFG)
    assert set(out["rating_method"]) == {"percentile"}
    assert out.loc[out.ticker == "F0", "efficiency_rating"].iloc[0] == 5
    assert out.loc[out.ticker == "F9", "efficiency_rating"].iloc[0] == 1


def test_unknown_asset_class_is_rejected():
    with pytest.raises(ValueError, match="no anchors"):
        scoring.score_efficiency(pd.DataFrame([fund("A", asset_class="crypto")]), CFG)


def test_every_asset_class_in_the_dictionary_has_anchors():
    import yaml
    from research.etf_screening.universe import CONFIG
    classes = {a["asset_class"] for a in yaml.safe_load((CONFIG / "asset_classes.yaml").read_text())["asset_classes"]}
    assert classes <= set(CFG["anchors"])
    for anchors in CFG["anchors"].values():
        for a5, a3, a1 in anchors.values():
            assert a5 < a3 < a1


def test_segment_override_replaces_asset_class_anchors_for_that_segment_only():
    cfg = scoring.load_scoring()
    cfg["anchors_by_segment"] = {"EQ-EM-X": {"te": [10, 20, 40]}}
    rows = pd.DataFrame([fund("A", segment="EQ-EM-X", te=14.0), fund("B", segment="EQ-US-LARGE", te=14.0)])
    out = scoring.score_efficiency(rows, cfg).set_index("ticker")
    assert out.loc["A", "te_rating"] > out.loc["B", "te_rating"]
    assert out.loc["A", "td_rating"] == out.loc["B", "td_rating"]


def test_borderline_flag_marks_funds_whose_verdict_moves_under_scaled_anchors():
    cfg = scoring.load_scoring()
    # fee 0.20 and TE 8 sit exactly on rating 3 and TD shortfall 15bp on rating 3: any anchor change moves the verdict
    on_the_line = fund("EDGE", td=-15.0, te=8.0, fee=0.20)
    clear_pass = fund("GOOD", td=0.0, te=2.0, fee=0.05)
    out = scoring.with_diagnostics(pd.DataFrame([on_the_line, clear_pass]), cfg).set_index("ticker")
    assert bool(out.loc["EDGE", "borderline"]) and "tighter" in out.loc["EDGE", "borderline_note"]
    assert not bool(out.loc["GOOD", "borderline"])


def test_no_fee_alternative_drops_the_fee_element_and_is_reported_beside_the_score():
    cfg = scoring.load_scoring()
    out = scoring.with_diagnostics(pd.DataFrame([fund("A", td=0.0, te=2.0, fee=0.60)]), cfg).iloc[0]
    assert out["rating_no_fee"] > out["efficiency_rating"]          # an expensive fund loses nothing once the fee is removed
    assert out["efficiency_rating"] == scoring.score_efficiency(pd.DataFrame([fund("A", td=0.0, te=2.0, fee=0.60)]), cfg).iloc[0]["efficiency_rating"]


def test_unverified_return_basis_is_flagged():
    row = fund("A", return_basis="unverified")
    assert "return_basis_unverified" in scoring.score_efficiency(pd.DataFrame([row]), CFG).iloc[0]["score_flags"]
    row = fund("B", return_basis="net_total_return")
    assert "return_basis_unverified" not in scoring.score_efficiency(pd.DataFrame([row]), CFG).iloc[0]["score_flags"]
