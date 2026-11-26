import json

import numpy as np
import pandas as pd

from research.market_regime.actual_delivery_v13 import BASELINE, DOCUMENTS
from research.market_regime.actual_run import research_instruments
from research.market_regime.one_page import write_one_page_v13
from research.market_regime.price_panel import descriptive_panel
from research.market_regime.spec import REGIMES


def identities():
    return research_instruments(json.loads((BASELINE / "inventory.json").read_text()),
        json.loads((BASELINE / "source_metadata.json").read_text()),
        json.loads(DOCUMENTS["identity_review"].read_text()), own_currency=True,
        circularity_record=json.loads(DOCUMENTS["circularity_record"].read_text()))


def test_verified_partial_scope_cash_currency_and_single_circularity_record():
    instruments, rows = identities()
    assert rows.source_verified.sum() == 35
    assert set(rows.loc[~rows.source_verified, "instrument_id"]) == {"ETF08", "ETF33", "ETF39"}
    assert rows.set_index("instrument_id").loc["ETF35", "cash_currency"] == "EUR"
    assert rows.set_index("instrument_id").loc["ETF29", "cash_currency"] == "GBP"
    assert rows.set_index("instrument_id").loc["ETF38", "listing_start"] >= "2013-07-29"
    assert rows.circularity.isin(["direct", "proxy_direct"]).sum() == 8
    for instrument in instruments:
        if instrument.currency != "USD":
            assert instrument.return_basis == "own_currency"
            assert not instrument.fx_series_id
            assert instrument.cash_currency == instrument.currency


def test_price_only_native_gap_cannot_create_return_or_funded_metrics():
    dates = pd.bdate_range("2024-01-02", periods=4)
    closes = dates.tz_localize("UTC") + pd.Timedelta(hours=21)
    schedule = pd.DataFrame({"close": closes, "open": closes - pd.Timedelta(hours=6)}, index=dates)
    labels = pd.DataFrame({"regime": "GOLDILOCKS", "valid": True, "stressed": False}, index=dates)
    prices = {"1": pd.DataFrame({"level": [100., np.nan, 102., 103.], "close_ts": closes,
                                 "observation_date": dates})}
    metrics, intervals = descriptive_panel(prices, labels, schedule)
    assert intervals.raw_return.notna().sum() == 1
    assert "sharpe" not in metrics and not metrics.ranked.any()
    assert not metrics.sufficient.any()


def test_derived_jpy_direction_preserves_raw_database_and_zero_is_unavailable(tmp_path, monkeypatch):
    from research.market_regime import price_panel
    (tmp_path / "lists").mkdir()
    (tmp_path / "lists/Forex.json").write_text(json.dumps({"instrumentDisplayDatas": [
        {"instrumentID": 5, "symbolFull": "USDJPY", "instrumentDisplayName": "USD/JPY"}]}))
    source = pd.DataFrame({"observation_date": pd.bdate_range("2024-01-02", periods=3),
                           "value": [150., 153., 0.], "ambiguous": [None] * 3})
    original = source.copy()
    class FakeDB:
        def __init__(self, **kwargs):
            self.con = self
        def execute(self, *args):
            return self
        def fetchdf(self):
            return source.copy()
        def close(self):
            pass
    monkeypatch.setattr("macrodb.MacroDB", FakeDB)
    monkeypatch.setattr("research.market_regime.etoro_acquisition.verified_snapshot",
                        lambda path: (tmp_path, {"5": {}}))
    prices, provenance, rows = price_panel.load_prices(tmp_path, "2026-11-25T22:00Z")
    pd.testing.assert_frame_equal(source, original)
    assert list(prices["5"].source_level) == [150., 153., 0.]
    assert prices["5"].level.iloc[1] / prices["5"].level.iloc[0] - 1 == np.float64(150. / 153. - 1)
    assert pd.isna(prices["5"].level.iloc[2])
    assert rows.display_label.iloc[0] == "JPY vs USD"


def test_support_heatmap_mixed_groups_have_no_overlapping_text():
    import matplotlib.pyplot as plt
    from matplotlib.text import Text
    from research.market_regime.performance_plot import bubble_heatmap
    instruments, _ = identities()
    members = instruments[:6]
    metrics = pd.DataFrame([{
        "instrument_id": i.instrument_id, "sample": "own_life", "overlay": "all", "variant": "base",
        "comparison_group": "funded_total_return", "regime": r, "annualized_volatility": .15,
        "eligible_for_ranking": True, "sharpe": .5, "risk_adjusted_eligible": True,
        "first_date": pd.Timestamp("2011-04-07"), "last_date": pd.Timestamp("2026-11-24"),
        "first_return_start": pd.Timestamp("2011-04-08"), "n_native_intervals": 1132,
        "n_unique_label_sessions": 1103, "n_episodes": 25}
        for i in members for r in REGIMES[1:]])
    fig = bubble_heatmap(metrics, members, sample="own_life", overlay="all", variant="base",
                         comparison_group="funded_total_return", run_id="TEST FIXTURE",
                         synthetic=False)
    try:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        texts = [t for t in fig.findobj(Text) if t.get_visible() and t.get_text()]
        for index, text in enumerate(texts):
            a = text.get_window_extent(renderer)
            for other in texts[index + 1:]:
                b = other.get_window_extent(renderer)
                width = min(a.x1, b.x1) - max(a.x0, b.x0)
                height = min(a.y1, b.y1) - max(a.y0, b.y0)
                assert min(width, height) < 1, (text.get_text(), other.get_text())
    finally:
        plt.close(fig)


def test_v13_pdf_fixture_disclosures_counts_intervals_and_layout(tmp_path):
    import pymupdf
    _, rows = identities()
    dates = pd.bdate_range("2011-04-07", periods=6)
    labels = pd.DataFrame({"regime": list(REGIMES[1:]) + ["UNDEFINED"],
                           "valid": [True] * 5 + [False], "stressed": [False, True, False, True, False, None]},
                          index=dates)
    metrics = pd.DataFrame([{"instrument_id": row.instrument_id, "sample": "own_life", "overlay": "all",
                             "variant": "base", "regime": regime, "sharpe": .5,
                             "annualized_volatility": .15, "sufficient": True, "n_unique_label_sessions": 300}
                            for row in rows[rows.source_verified].itertuples() for regime in REGIMES[1:]])
    top = rows[rows.source_verified].head(5).assign(sharpe=.5, n_unique_label_sessions=300, n_episodes=5,
                                                  sharpe_ci_low=-.2, sharpe_ci_high=1.2)
    bottom = rows[rows.source_verified].tail(5).assign(sharpe=.5, n_unique_label_sessions=300, n_episodes=5,
                                                     sharpe_ci_low=-.2, sharpe_ci_high=1.2)
    pi = pd.DataFrame({"instrument_id": [str(i) for i in range(43)], "ticker": [f"PRICE{i}" for i in range(43)]})
    pm = pd.DataFrame([{"instrument_id": key, "regime": regime, "sufficient": False}
                       for key in pi.instrument_id for regime in REGIMES[1:]])
    current = {"status": "ASOF_ASSESSMENT", "regime": "EARLY_RECESSION", "stressed": True,
               "as_of_utc": "2026-11-25T22:00:00+00:00", "state_age_sessions": 5,
               "persisted_state_start": "2026-11-19", "G": -.6, "I": -.8, "S": 2.2, "G_mean63": .1}
    path = tmp_path / "test-fixture-only.pdf"
    write_one_page_v13(path, labels, metrics, rows, current, top, bottom, price_metrics=pm, price_identities=pi)
    pymupdf.TOOLS.set_small_glyph_heights(True)
    try:
        with pymupdf.open(path) as pdf:
            assert len(pdf) == 1
            page = pdf[0]; text = page.get_text()
            for phrase in ("35 OF 38", "Highest conditional Sharpe", "Lowest conditional Sharpe", "90% interval",
                           "State age: 5", "not an official recession", "insufficient history", "IEMB",
                           "own-currency excess", "identity pending"):
                assert phrase in text
            spans = [s for b in page.get_text("dict")["blocks"] if "lines" in b for l in b["lines"] for s in l["spans"]]
            assert all(page.rect.contains(pymupdf.Rect(s["bbox"])) for s in spans)
            for i, span in enumerate(spans):
                for other in spans[i + 1:]:
                    overlap = pymupdf.Rect(span["bbox"]) & pymupdf.Rect(other["bbox"])
                    assert overlap.is_empty or min(overlap.width, overlap.height) < .7, (
                        span["text"], other["text"], overlap)
    finally:
        pymupdf.TOOLS.set_small_glyph_heights(False)
