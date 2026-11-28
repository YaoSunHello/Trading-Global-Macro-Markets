import json
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf
import pytest

from research_reporting import register_fonts
from research_reporting.pdf import A4Report
from research.market_regime.themed_report import DEFAULT_SOURCE, generate, load_evidence

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "assets/fonts"


def test_local_brand_fonts_resolve_exact_requested_weights():
    from matplotlib import font_manager

    register_fonts(FONTS)
    for family, weight, file in (
        ("Inter", 400, "Inter-Regular.ttf"), ("Inter", 500, "Inter-Medium.ttf"),
        ("Inter", 600, "Inter-SemiBold.ttf"),
        ("Cormorant Garamond", 600, "CormorantGaramond-SemiBold.ttf"),
    ):
        selected = font_manager.findfont(
            font_manager.FontProperties(family=family, weight=weight), fallback_to_default=False,
        )
        assert Path(selected).name == file


def test_a4_template_embeds_fonts_guards_margins_and_aligns_digit_centers(tmp_path):
    report = A4Report(FONTS, source="Fixture", as_of="2026-11-25", title="Fixture report")
    report.page("Test note", "A factual title", cover=True)
    report.number(185, 180, "0123456789")
    with pytest.raises(ValueError, match="outside A4 margins"):
        report.text(25, 270, "This would clip the bottom margin", size=30)
    pdf = tmp_path / "report.pdf"
    report.save(pdf)
    with pymupdf.open(pdf) as document:
        page = document[0]
        assert page.rect.width == pytest.approx(210 * 72 / 25.4, abs=.01)
        chars = [
            char for block in page.get_text("rawdict")["blocks"]
            for line in block.get("lines", []) for span in line["spans"]
            if span["font"] == "Inter-Medium"
            for char in span["chars"] if abs(char["origin"][1] - (180 * 72 / 25.4 + .8 * 9.5)) < .1
            and char["c"].isdigit()
        ]
        assert "".join(char["c"] for char in chars) == "0123456789"
        centers = [(char["bbox"][0] + char["bbox"][2]) / 2 for char in chars]
        np.testing.assert_allclose(np.diff(centers), np.diff(centers)[0], atol=.02)
        assert "Personal views, not investment advice." in page.get_text()
        assert any(
            span["font"].startswith("Cormorant")
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", []) for span in line["spans"]
        )


@pytest.mark.skipif(not DEFAULT_SOURCE.exists(), reason="Protected local baseline is not distributed in Git")
def test_themed_reports_preserve_all_displayed_cells_and_frozen_ranks(tmp_path):
    source = load_evidence(DEFAULT_SOURCE)
    output = tmp_path / "themed-version"
    manifest = generate(DEFAULT_SOURCE, output)
    evidence = json.loads((output / "displayed-evidence.json").read_text())
    assert not manifest["new_data_collection"] and not manifest["methodology_changed"]
    primary = source["metrics"].query("sample == 'own_life' and overlay == 'all' and variant == 'base'")
    funds = [item for item in evidence if item["panel"] == "funds"]
    prices = [item for item in evidence if item["panel"] == "prices"]
    assert len(funds) == 38 * 5 and len(prices) == 43 * 5
    for item in funds + prices:
        frame = source["price_metrics"] if item["panel"] == "prices" else primary
        selected = frame[frame.instrument_id.eq(item["instrument_id"]) & frame.regime.eq(item["regime"])]
        if not item["displayed"]:
            assert selected.empty or (
                not bool(selected.iloc[0].sufficient) if item["panel"] == "prices"
                else pd.isna(selected.iloc[0].sharpe)
            )
            continue
        row = selected.iloc[0]
        assert item["value"] == row["annualized_mean_raw" if item["panel"] == "prices" else "sharpe"]
        assert item["n_unique_label_sessions"] == row.n_unique_label_sessions
        assert item["volatility"] == row["raw_annualized_volatility" if item["panel"] == "prices"
                                           else "annualized_volatility"]
    for title, filename in (("Highest conditional Sharpe", "top_candidates"),
                            ("Lowest conditional Sharpe", "bottom_candidates")):
        shown = [item for item in evidence if item["panel"] == title]
        assert [item["instrument_id"] for item in shown] == source[filename].instrument_id.tolist()
        for item, row in zip(shown, source[filename].itertuples()):
            assert (item["sharpe"], item["sharpe_ci_low"], item["sharpe_ci_high"]) == (
                row.sharpe, row.sharpe_ci_low, row.sharpe_ci_high)
    for filename, expected in manifest["reporting"]["pages"].items():
        with pymupdf.open(output / filename) as document:
            assert len(document) == expected
            for page in document:
                assert page.rect.width == pytest.approx(210 * 72 / 25.4, abs=.01)
                assert page.rect.height == pytest.approx(297 * 72 / 25.4, abs=.01)
                assert "Personal views, not investment advice." in page.get_text()
                for block in page.get_text("dict")["blocks"]:
                    for line in block.get("lines", []):
                        for span in line["spans"]:
                            assert "DejaVu" not in span["font"] and "Helvetica" not in span["font"]
                            x0, y0, x1, y1 = span["bbox"]
                            assert x0 >= 24.5 * 72 / 25.4 and x1 <= 185.5 * 72 / 25.4
                            assert y0 >= 21 * 72 / 25.4 and y1 <= 276 * 72 / 25.4
