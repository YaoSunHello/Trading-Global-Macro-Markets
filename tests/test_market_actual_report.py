from dataclasses import replace
import json

import numpy as np
import pandas as pd
import pytest

from research.market_regime.live_snapshot import continue_state, known_versions, prior_state, save_live_snapshot
from research.market_regime.marketregime import classify
from research.market_regime.one_page import write_one_page
from research.market_regime.performance_data import load_central_inputs, native_returns, risk_free_events, usd_levels
from research.market_regime.performance_report import regime_episodes
from research.market_regime.ranking import rank_candidates
from test_market_performance import instrument


def test_asof_excludes_later_ingestion_before_revision_selection():
    old = pd.DataFrame({"ingested_at": ["2026-11-25T20:00Z"], "value": [1]})
    future = pd.DataFrame({"ingested_at": ["2026-11-25T21:00Z", "2026-11-26T20:00Z"], "value": [9, 99]})
    cutoff = "2026-11-25T21:00Z"
    pd.testing.assert_frame_equal(known_versions(old, cutoff),
                                  known_versions(pd.concat([old, future], ignore_index=True), cutoff))


def test_central_asof_selects_old_known_revision_and_records_prelisting_exclusion(monkeypatch):
    asset = instrument(listing_start="2024-01-03")
    benchmark = replace(asset, instrument_id="TEST_BENCH", role="benchmark", price_series_id="TEST_BENCH.level")
    frame = pd.DataFrame({
        "observation_date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-03"]),
        "value": [100., 101., 102., 999.], "bronze_id": [1, 2, 3, 4], "pit_reliable": False,
        "provider_id": "fixture", "source_series_id": "fixture", "field_id": "level", "dq_status": "ok",
        "ingested_at": pd.to_datetime(["2024-01-09T19:00Z"] * 3 + ["2024-01-09T22:00Z"]),
        "availability_ts": pd.to_datetime(["2024-01-09T19:00Z"] * 3 + ["2024-01-09T22:00Z"]),
    })
    class FakeDB:
        def __init__(self, **kwargs):
            pass

        def get(self, identity, **kwargs):
            assert kwargs["vintage"] == "all"
            return frame.copy()

        def close(self):
            pass
    monkeypatch.setattr("macrodb.MacroDB", FakeDB)
    prices, _, provenance = load_central_inputs((asset,), benchmark, end="2024-01-04",
                                                as_of="2024-01-09T21:00Z")
    assert list(prices[asset.instrument_id].level) == [101., 102.]
    assert provenance[asset.instrument_id + "_excluded_prelisting"].value.iloc[0] == 100.


def test_bulk_risk_free_vintage_keeps_latest_native_null_not_an_earlier_quote():
    dates = pd.to_datetime(["2001-01-02", "2001-01-03", "2001-01-04", "2001-01-05"])
    available = pd.to_datetime(["2001-01-05T23:00Z"] * 3 + ["2001-01-08T23:00Z"])
    versions = pd.DataFrame({"series_id": "US.TBILL.3M.DISCOUNT", "observation_date": dates,
                             "usable_ts": available, "bronze_id": [1, 2, 3, 4], "value": [2., 3., np.nan, 2.5],
                             "max_stale": 5, "reconstructed": False, "pit_reliable": True,
                             "original_availability_ts": available, "ingested_at": available})
    events = risk_free_events(versions)
    assert len(events) == 2
    assert pd.isna(events.discount_decimal.iloc[0])
    assert events.usable_ts.iloc[0] == available[0]
    assert events.discount_decimal.iloc[1] == .025


def test_current_continuation_preserves_pending_dwell_and_disallows_second_tick():
    dates = pd.bdate_range("2026-11-16", periods=7)
    scores = pd.DataFrame({"G": 1., "I": [-1., -1., 1., 1., 1., 1., 1.],
                           "S": 0., "G_mean63": 0.,
                           "active_input_identities": [json.dumps({"g_spx": str(i)}) for i in range(7)]}, index=dates)
    prior = classify(scores.iloc[:6])
    assert prior.regime.iloc[-1] == "GOLDILOCKS"
    assert continue_state(prior, scores.iloc[[6]]).regime.iloc[0] == "OVERHEATING"
    with pytest.raises(ValueError, match="new session"):
        continue_state(prior, scores.iloc[[5]])


def test_unknown_monitoring_session_resets_state_instead_of_skipping_dwell(tmp_path):
    calendar = pd.bdate_range("2026-11-19", periods=4)
    scores = pd.DataFrame({"G": 1., "I": -1., "S": 0., "G_mean63": 0.,
                           "active_input_identities": '{"g_spx":"first"}'}, index=calendar[:2])
    accepted = classify(scores)
    prior, records, gaps = prior_state(tmp_path / "runs/example/live_snapshot", accepted, calendar,
                                       pd.Timestamp("2026-11-24T22:00Z"), calendar[3])
    assert list(gaps) == [calendar[2]]
    assert records == []
    current = scores.iloc[[-1]].copy()
    current.index = calendar[[3]]
    current["I"] = 1.
    assert continue_state(prior, current).regime.iloc[0] == "OVERHEATING"


def test_live_cutoff_before_accepted_initialization_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="not a historical live"):
        save_live_snapshot(tmp_path / "not-created", "2011-04-07T21:00Z")
    assert not (tmp_path / "not-created").exists()


def test_proxy_direct_exclusion_is_a_supporting_rerun():
    from research.market_regime.analysis import analyze
    from research.market_regime.performance_spec import PerformanceSpec
    dates = pd.bdate_range("2024-01-02", periods=5)
    schedule = pd.DataFrame({"open": dates.tz_localize("UTC") + pd.Timedelta(hours=14, minutes=30),
                             "close": dates.tz_localize("UTC") + pd.Timedelta(hours=21)}, index=dates)
    labels = pd.DataFrame({"regime": "GOLDILOCKS", "valid": True, "stressed": False,
                           "live_inputs": '["SPX.close"]'}, index=dates)
    asset = instrument(listing_start="2024-01-02", circularity="proxy_direct", excluded_inputs=("SPX.close",))
    benchmark = replace(asset, instrument_id="TEST_BENCH", price_series_id="TEST_BENCH.level",
                        role="benchmark", circularity="none", excluded_inputs=())
    prices = pd.DataFrame({"observation_date": dates, "close_ts": schedule.close.to_numpy(),
                           "level": [100., 101., 99., 100., 103.]})
    rf = pd.DataFrame({"usable_ts": schedule.open.to_numpy(), "discount_decimal": 0.})
    called = []
    def relabel(excluded):
        called.append(tuple(excluded))
        return labels.assign(regime="OVERHEATING", live_inputs="[]")
    result = analyze((asset,), {asset.instrument_id: prices}, {}, labels, schedule, rf, dates,
                     benchmark, prices, relabel=relabel, spec=PerformanceSpec(bootstrap_draws=2))
    assert called == [("SPX.close",)]
    base = result["metrics"].query("sample == 'own_life' and overlay == 'all' and variant == 'base'")
    alternate = result["metrics"].query("sample == 'own_life' and overlay == 'all' and variant == 'ex_own'")
    assert base.loc[base.regime.eq("GOLDILOCKS"), "n_days"].iloc[0] == 4
    assert alternate.loc[alternate.regime.eq("OVERHEATING"), "n_days"].iloc[0] == 4


def test_timeline_keeps_actual_end_dates_and_separates_undefined():
    dates = pd.to_datetime(["2011-04-07", "2011-04-08", "2011-04-11", "2011-04-12"])
    labels = pd.DataFrame({"regime": ["GOLDILOCKS", "UNDEFINED", "GOLDILOCKS", "OVERHEATING"],
                           "valid": [True, False, True, True]}, index=dates)
    episodes = regime_episodes(labels)
    assert list(episodes.start) == [dates[0], dates[2], dates[3]]
    assert list(episodes.end) == [dates[0], dates[2], dates[3]]


def ranking_fixture(n=6):
    identities = pd.DataFrame({"instrument_id": [f"E{i}" for i in range(n)],
                               "display_label": ["Beta", "alpha", "Gamma", "Delta", "Epsilon", "Zeta"][:n],
                               "isin": [str(i) for i in range(n)], "ticker": [f"T{i}" for i in range(n)],
                               "currency": "USD", "source_verified": True})
    metrics = pd.DataFrame({"instrument_id": identities.instrument_id, "sample": "own_life", "overlay": "all",
                            "variant": "base", "regime": "GOLDILOCKS", "sufficient": True,
                            "risk_adjusted_eligible": True, "sharpe": [1., 1., -1., -2., 3., -.9][:n]})
    return metrics, identities


def test_rank_ties_and_disjoint_lowest_first_bottom():
    metrics, identities = ranking_fixture()
    top, bottom, ranked = rank_candidates(metrics, identities, "GOLDILOCKS")
    assert list(top.instrument_id) == ["E4", "E1", "E0"]
    assert list(bottom.instrument_id) == ["E3", "E2", "E5"]
    assert set(top.instrument_id).isdisjoint(bottom.instrument_id)
    assert len(ranked) == 6
    metrics.loc[0, "sufficient"] = False
    identities.loc[1, "source_verified"] = False
    identities.loc[2, "currency"] = "GBP"
    metrics.loc[3, "sharpe"] = np.nan
    top, bottom, ranked = rank_candidates(metrics, identities, "GOLDILOCKS")
    assert len(top) == len(bottom) == 1
    assert len(ranked) == 2


def test_unapproved_fx_stays_unavailable_not_assumed_usd():
    asset = replace(instrument(), currency="GBP", fx_series_id="", fx_direction="")
    prices = pd.DataFrame({"observation_date": pd.to_datetime(["2026-11-23", "2026-11-24"]),
                           "close_ts": pd.to_datetime(["2026-11-23T16:30Z", "2026-11-24T16:30Z"]),
                           "level": [100., 110.]})
    returns = native_returns(prices, asset)
    assert returns.raw_return.isna().all()
    assert returns.return_status.eq("fx_missing").all()
    with pytest.raises(ValueError, match="explicit identity"):
        usd_levels(prices, asset, pd.DataFrame({"quote_ts": prices.close_ts, "value": [1.2, 1.3]}))


@pytest.mark.parametrize("live_status", ["ASOF_ASSESSMENT", "CURRENT_UNAVAILABLE"])
def test_one_page_pdf_includes_38_exposures_and_within_page_bounds(tmp_path, live_status):
    fitz = pytest.importorskip("pymupdf")
    fitz.TOOLS.set_small_glyph_heights(True)
    from research.market_regime.spec import REGIMES
    dates = pd.bdate_range("2011-04-07", periods=6)
    labels = pd.DataFrame({"regime": list(REGIMES[1:]) + ["UNDEFINED"],
                           "stressed": [False, True, False, True, False, None],
                           "valid": [True] * 5 + [False]}, index=dates)
    identities = pd.DataFrame({"instrument_id": [f"TEST_{i:02}" for i in range(38)],
                               "display_label": [f"Example long developed-market exposure {i}" for i in range(38)],
                               "ticker": [f"T{i}" for i in range(38)], "asset_class": ["Equity"] * 19 + ["Bond"] * 19,
                               "currency": ["USD"] * 23 + ["GBP"] * 15})
    metrics = pd.DataFrame([{"instrument_id": key, "sample": "own_life", "overlay": "all", "variant": "base",
                             "regime": r, "sharpe": .5, "annualized_volatility": .15, "sufficient": True}
                            for key in identities.instrument_id[:23] for r in REGIMES[1:]])
    current = {"status": live_status, "regime": "GOLDILOCKS", "stressed": False,
               "as_of_utc": "2026-11-25T21:00:00+00:00", "G": 1., "I": -1., "S": .5,
               "persisted_state_start": "2026-11-20", "last_valid_dated_regime": "GOLDILOCKS",
               "last_valid_date": "2026-11-24"}
    if live_status == "CURRENT_UNAVAILABLE":
        current.update(G=np.nan, I=np.nan, S=np.nan, stressed=None)
    path = tmp_path / "report.pdf"
    top = identities.iloc[:5].assign(sharpe=.5, n_unique_label_sessions=300, n_episodes=5)
    bottom = identities.iloc[-5:].assign(sharpe=.1, n_unique_label_sessions=300, n_episodes=5)
    write_one_page(path, labels, metrics, identities, current, top, bottom)
    with fitz.open(path) as pdf:
        assert len(pdf) == 1
        assert pdf[0].rect.width > pdf[0].rect.height
        text = pdf[0].get_text()
        assert all(name in text for name in identities.display_label)
        assert "Rule-based timeline, not clustering" in text
        assert "FX pending" in text
        if live_status == "CURRENT_UNAVAILABLE":
            assert "G=N/A" in text
            assert "As-of regime:" not in text
        spans = [span for block in pdf[0].get_text("dict")["blocks"] if "lines" in block
                 for line in block["lines"] for span in line["spans"]]
        title = next(fitz.Rect(s["bbox"]) for s in spans if s["text"] ==
                     "OWN-LIFE USD EXCESS RETURNS | CONDITIONAL SHARPE")
        headers = [fitz.Rect(s["bbox"]) for s in spans if s["text"] in {
            "Goldilocks", "Overheating", "Stagflation", "Early", "Late", "recession"}
            and s["bbox"][0] > .30 * pdf[0].rect.width and s["bbox"][1] > .35 * pdf[0].rect.height]
        assert all(not title.intersects(box) for box in headers)
        rows = [fitz.Rect(s["bbox"]) for s in spans if s["text"] in set(identities.display_label)
                and s["bbox"][2] < .8 * pdf[0].rect.width]
        rows.sort(key=lambda box: box.y0)
        assert all(not a.intersects(b) for a, b in zip(rows, rows[1:]))
        if live_status == "ASOF_ASSESSMENT":
            last = next(fitz.Rect(s["bbox"]) for s in spans if s["text"] == identities.display_label.iloc[-1]
                        and s["bbox"][0] > .8 * pdf[0].rect.width)
            note = next(fitz.Rect(s["bbox"]) for s in spans if s["text"] ==
                        "Not short trades or investment advice.")
            assert not last.intersects(note)
        for block in pdf[0].get_text("dict")["blocks"]:
            if "lines" in block:
                assert fitz.Rect(block["bbox"]) in pdf[0].rect
    fitz.TOOLS.set_small_glyph_heights(False)
