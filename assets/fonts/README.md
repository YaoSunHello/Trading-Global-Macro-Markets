# Licensed reporting fonts

Unmodified upstream fonts for English reports, preserved under their included
SIL Open Font Licenses. These are local source assets, not caches.

| Family | Weights | Source |
|---|---|---|
| Inter | 400, 500, 600 | https://github.com/rsms/inter/releases/tag/v4.1 (`extras/ttf/` in `Inter-4.1.zip`) |
| Cormorant Garamond | 400, 500, 600 | https://github.com/CatharsisFonts/Cormorant/tree/master/fonts/ttf |
| Antic | 400 | https://github.com/google/fonts/tree/main/ofl/antic |

`inter/LICENSE.txt`, `cormorant-garamond/OFL.txt`, and `antic/OFL.txt` accompany
the fonts. No font binaries have been modified. Each regenerated report records
the exact file hashes, so later upstream changes cannot silently change it.

Call `research_reporting.register_fonts("assets/fonts")` before Matplotlib
rendering. Preferred typography family names are normalized in the process's
font registry so weights such as Inter Medium resolve within the Inter family.
This does not install fonts system-wide or alter the font files.

The shared A4 PDF template registers these exact faces directly. Its numeric
tables use fixed digit advances and right alignment with Inter 500.
Chinese Noto Serif SC / Noto Sans SC fonts are not bundled yet: Chinese reports
must supply and validate those fonts before publication.
