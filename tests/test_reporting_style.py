import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
from pypdf import PdfReader
import pytest

import research_reporting as reporting


def test_chart_style_is_scoped_even_when_rendering_fails(monkeypatch):
    monkeypatch.setattr(reporting, "font_status", lambda: {"Inter": True})
    original = matplotlib.rcParams.copy()
    with pytest.raises(RuntimeError, match="render failed"):
        with reporting.chart_style():
            assert matplotlib.rcParams["axes.grid.axis"] == "y"
            assert not matplotlib.rcParams["axes.spines.top"]
            raise RuntimeError("render failed")
    assert dict(matplotlib.rcParams) == dict(original)


def test_missing_brand_font_is_disclosed_and_can_block_publication(monkeypatch):
    monkeypatch.setattr(reporting, "font_status", lambda: {"Inter": False})
    with pytest.warns(UserWarning, match="typography is not fully applied"):
        with reporting.chart_style():
            pass
    with pytest.raises(RuntimeError, match="Inter is unavailable"):
        with reporting.chart_style(require_fonts=True):
            pytest.fail("A final export must not silently substitute the brand font")


def test_chart_export_keeps_fixed_image_width_and_source_disclosure(tmp_path, monkeypatch):
    monkeypatch.setattr(reporting, "font_status", lambda: {"Inter": True})
    with reporting.chart_style():
        matplotlib.rcParams["savefig.bbox"] = "tight"
        figure, axis = plt.subplots()
        try:
            axis.plot([1, 2, 3], [3, 1, 2])
            for extension in ("png", "pdf", "svg"):
                reporting.export_chart(
                    figure, tmp_path / f"report.{extension}",
                    source="Fixture observations", as_of="2026-11-25",
                )
            with Image.open(tmp_path / "report.png") as image:
                assert image.width == 1456
            text = PdfReader(tmp_path / "report.pdf").pages[0].extract_text()
            assert "Personal views, not investment advice." in text
            assert "Fixture observations" in text
            assert "2026-11-25" in text
            assert (tmp_path / "report.svg").read_text().lstrip().startswith("<?xml")
            with pytest.raises(ValueError, match="source and explicit as-of"):
                reporting.export_chart(figure, tmp_path / "missing.png", source="", as_of="")
            assert not (tmp_path / "missing.png").exists()
            assert not figure.texts
        finally:
            plt.close(figure)
