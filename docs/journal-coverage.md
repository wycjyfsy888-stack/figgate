# Journal & Venue Coverage Ledger

> Auditable, machine-checked specification ledger for all built-in **`figgate`** journal contracts (`src/figgate/specs/*.yaml`).
> Raw tabular export: [`docs/journal-coverage.csv`](./journal-coverage.csv) · Full agent contract: [`JOURNAL.md`](../JOURNAL.md)

| ID | Aliases | Publisher | Single / Double / Max H (mm) | Font (pt) | DPI (Halftone / Line) | Min CVD `ΔE2000` / Gray `ΔL*` | Type-3 Ban & Embed | Preferred Formats | Official Spec |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| `nature` | `nature_double`, `nature_single` | Springer Nature | 89.0 / 183.0 / 247.0 | 5.0–12.0 | 300 / 600 | >= 12.0 / >= 10.0 | Ban + Embed | pdf, eps, svg, png | [Author Guide](https://www.nature.com/nature/for-authors/final-submission) |
| `science` | `science_double`, `science_single` | AAAS | 55.0 / 120.0 / 230.0 | 6.0–12.0 | 300 / 600 | >= 12.0 / >= 10.0 | Ban + Embed | pdf, eps, svg, png | [Author Guide](https://www.science.org/content/page/instructions-preparing-initial-manuscript) |
| `ieee` | `ieee_double`, `ieee_single` | IEEE | 88.9 / 181.9 / 235.0 | 6.0–14.0 | 300 / 600 | >= 12.0 / >= 12.0 | Ban + Embed | pdf, eps, png | [Author Guide](https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/) |
| `neurips` | `iclr`, `icml`, `ml` | ML Conferences (NeurIPS / ICML / ICLR) | 139.7 / 171.45 / 228.6 | 6.0–14.0 | 300 / 300 | >= 12.0 / >= 10.0 | Ban + Embed | pdf, svg, png | [Author Guide](https://neurips.cc/Conferences/2025/PaperInformation/StyleFiles) |
| `cell` | `cell_press` | Elsevier / Cell Press | 85.0 / 174.0 / 230.0 | 6.0–12.0 | 300 / 500 | >= 12.0 / >= 10.0 | Ban + Embed | pdf, eps, svg, png | [Author Guide](https://www.cell.com/figureguidelines) |
| `pnas` | — | National Academy of Sciences | 87.0 / 178.0 / 230.0 | 6.0–12.0 | 300 / 600 | >= 12.0 / >= 10.0 | Ban + Embed | pdf, eps, svg, png | [Author Guide](https://www.pnas.org/author-center/submitting-your-manuscript) |

## Supported Input Artifacts & Deterministic Gates

- **PDF (`.pdf`)**: `FONT-TYPE3`, `FONT-UNEMBEDDED`, `TYPO-SMALL-FONT`, `TYPO-OVERSIZED-FONT`, `LAYOUT-LEGEND-OVERLAP`, `LAYOUT-TEXT-OVERLAP`, `LAYOUT-WHITESPACE-WASTE`, `CVD-COLOR-COLLISION`, `CVD-RAINBOW-CMAP`, `CVD-GRAYSCALE-LOW-CONTRAST`, `GEOM-MULTIPAGE`, `GEOM-WIDTH-MISMATCH`, `GEOM-HEIGHT-EXCEEDED`, `GEOM-LOW-DPI`, `GEOM-EDGE-CLIPPING`
- **SVG (`.svg`)**: `TYPO-SMALL-FONT`, `CVD-COLOR-COLLISION`, `GEOM-WIDTH-MISMATCH`, `GEOM-HEIGHT-EXCEEDED`, `GEOM-EDGE-CLIPPING`
- **Raster (`.png` / `.jpg` / `.jpeg` / `.tif` / `.tiff`)**: `CVD-COLOR-COLLISION`, `CVD-RAINBOW-CMAP`, `CVD-GRAYSCALE-LOW-CONTRAST`, `GEOM-WIDTH-MISMATCH`, `GEOM-HEIGHT-EXCEEDED`, `GEOM-LOW-DPI`, `GEOM-MISSING-DPI-META`, `GEOM-EDGE-CLIPPING`
- **Optional Python Source AST (`--script plot.py`, never executed)**: `STAT-TRUNCATED-BAR-YAXIS`, `STAT-RAINBOW-CMAP`, `STAT-LOW-DPI-SAVEFIG`, `STAT-PDF-FONTTYPE-DEFAULT`
