"""Reusable A4 portrait pages with embedded licensed fonts and vector charts."""
from io import BytesIO
from pathlib import Path

from . import COLORS, report_footer

FACES = {
    "body": "inter/Inter-Regular.ttf",
    "numbers": "inter/Inter-Medium.ttf",
    "strong": "inter/Inter-SemiBold.ttf",
    "title": "cormorant-garamond/CormorantGaramond-SemiBold.ttf",
    "heading": "cormorant-garamond/CormorantGaramond-Medium.ttf",
    "label": "antic/Antic-Regular.ttf",
}


class A4Report:
    width_mm, height_mm, margin_mm = 210, 297, 25

    def __init__(self, font_directory, *, source, as_of, title, footer=None):
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen.canvas import Canvas

        self.unit = 72 / 25.4
        self.fonts = {}
        for role, relative in FACES.items():
            name = "Yao-" + role
            pdfmetrics.registerFont(TTFont(name, str(Path(font_directory) / relative)))
            self.fonts[role] = name
        self.buffer = BytesIO()
        self.canvas = Canvas(self.buffer, pagesize=A4, initialFontName=self.fonts["body"])
        self.canvas.setTitle(title)
        self.canvas.setAuthor("Yao's Secret")
        # Default keeps the shared source/as-of disclosure; callers may supply an
        # explicit one-sentence disclaimer when sources/as-of appear elsewhere.
        self.footer = footer.strip() if footer and footer.strip() else report_footer(source=source, as_of=as_of)
        self.pages = 0
        self.overlays = []

    def wrap(self, text, width, *, size=10.5, role="body"):
        from reportlab.pdfbase.pdfmetrics import stringWidth

        lines = []
        for paragraph in str(text).split("\n"):
            current = ""
            for word in paragraph.split():
                proposed = (current + " " + word).strip()
                if current and stringWidth(proposed, self.fonts[role], size) > width * self.unit:
                    lines.append(current)
                    current = word
                else:
                    current = proposed
            lines.append(current)
        return lines

    def text(self, x, y, text, *, size=10.5, role="body", color="ink", align="left", tracking=0):
        from reportlab.pdfbase.pdfmetrics import stringWidth

        text = str(text)
        width = stringWidth(text, self.fonts[role], size) + max(len(text) - 1, 0) * tracking
        if align == "right":
            x -= width / self.unit
        elif align == "center":
            x -= width / (2 * self.unit)
        if x < 24.8 or x + width / self.unit > 185.2 or y < 22 or y + size / self.unit > 275:
            raise ValueError(f"Text outside A4 margins: {text}")
        obj = self.canvas.beginText(x * self.unit, (297 - y) * self.unit - .8 * size)
        obj.setFont(self.fonts[role], size)
        obj.setFillColor(COLORS.get(color, color))
        obj.setCharSpace(tracking)
        obj.textOut(text)
        self.canvas.drawText(obj)

    def paragraph(self, x, y, text, *, width=None, size=10.5, role="body", color="ink", leading=1.6):
        width = (120 if size >= 10.5 and role == "body" else 160) if width is None else width
        lines = self.wrap(text, width, size=size, role=role)
        for line in lines:
            self.text(x, y, line, size=size, role=role, color=color)
            y += size * leading / self.unit
        return y

    def line(self, y, *, color="linen", x=25, width=160):
        self.canvas.setStrokeColor(COLORS[color])
        self.canvas.setLineWidth(.5)
        self.canvas.line(x * self.unit, (297 - y) * self.unit,
                         (x + width) * self.unit, (297 - y) * self.unit)

    def number(self, right, y, value, *, size=9.5, color="ink"):
        from reportlab.pdfbase.pdfmetrics import stringWidth

        value = str(value)
        font = self.fonts["numbers"]
        digit = max(stringWidth(c, font, size) for c in "0123456789")
        widths = [digit if c.isdigit() else stringWidth(c, font, size) for c in value]
        x = right - sum(widths) / self.unit
        for char, width in zip(value, widths):
            actual = stringWidth(char, font, size)
            self.text(x + (width - actual) / (2 * self.unit), y, char,
                      size=size, role="numbers", color=color)
            x += width / self.unit

    def page(self, label, title, subtitle="", *, cover=False):
        if self.pages:
            self.canvas.showPage()
        self.pages += 1
        self.canvas.setFillColor(COLORS["paper"])
        self.canvas.rect(0, 0, 210 * self.unit, 297 * self.unit, fill=1, stroke=0)
        self.text(25, 22, label.upper(), size=11, role="label", tracking=.88)
        y = self.paragraph(25, 35, title, size=40 if cover else 30,
                           role="title", leading=1.1)
        if subtitle:
            y = self.paragraph(25, y + 5, subtitle, color="slate", size=10.5 if cover else 8.5)
        self.paragraph(25, 265, self.footer, size=8.5, color="slate", leading=1.15)
        self.number(185, 258, self.pages, size=8.5, color="slate")
        return y + 8

    def brief(self, y, text):
        lines = self.wrap(text, 120)
        height = 12 + len(lines) * 10.5 * 1.6 / self.unit
        self.canvas.setFillColor(COLORS["sky-wash"])
        self.canvas.rect(25 * self.unit, (297 - y - height) * self.unit,
                         160 * self.unit, height * self.unit, stroke=0, fill=1)
        self.text(30, y + 3, "The view in brief", size=11, role="strong")
        self.paragraph(30, y + 10, text, width=120)
        return y + height + 8

    def heading(self, y, title):
        self.text(25, y, title, size=22, role="heading")
        return y + 10

    def chart(self, y, figure, *, height=70):
        buffer = BytesIO()
        figure.savefig(buffer, format="pdf", facecolor=COLORS["white"])
        self.overlays.append((self.pages - 1, (25, y, 185, y + height), buffer.getvalue()))
        return y + height

    def save(self, path):
        import pymupdf as fitz

        self.canvas.save()
        document = fitz.open(stream=self.buffer.getvalue(), filetype="pdf")
        for page, bounds, content in self.overlays:
            chart = fitz.open(stream=content, filetype="pdf")
            document[page].show_pdf_page(fitz.Rect(*(v * self.unit for v in bounds)), chart, 0)
            chart.close()
        document.save(str(path), garbage=4, deflate=True)
        document.close()
        return path


class CiCiA4Report(A4Report):
    """Preferred future brand; identical layout/fonts to legacy A4Report.

    The original class retains its historical author metadata for reproducible
    legacy callers. New reports select this explicit branding contract.
    """

    def __init__(self, font_directory, *, source, as_of, title, footer=None):
        from . import BRAND_EN
        super().__init__(font_directory, source=source, as_of=as_of, title=title, footer=footer)
        self.canvas.setAuthor(BRAND_EN)
