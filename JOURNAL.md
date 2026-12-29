# JOURNAL.md — Publication Figure Specification Contract

> Machine- and agent-readable typography, geometry, font-embedding, and accessibility standards enforced deterministically by **`figgate`**.
> Any figure generated for a manuscript MUST pass `figgate check <file> --journal <id> --strict` (score >= 95, 0 ERRORs) before delivery.

## Quick Reference Matrix

| Journal (`--journal`) | Single Col (mm) | Double Col (mm) | Min Printed Font | Min DPI (Halftone / Line) | Type-3 Ban | Recommended Fonts |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `nature` (Nature Portfolio) | 89.0 mm (3.50 in) | 183.0 mm (7.20 in) | >= 5.0 pt | 300 / 600 DPI | YES | Helvetica, Arial, DejaVu Sans |
| `science` (Science (AAAS)) | 55.0 mm (2.17 in) | 120.0 mm (4.72 in) | >= 6.0 pt | 300 / 600 DPI | YES | Helvetica, Arial, DejaVu Sans |
| `ieee` (IEEE Transactions & Conferences) | 88.9 mm (3.50 in) | 181.9 mm (7.16 in) | >= 6.0 pt | 300 / 600 DPI | YES | Times New Roman, Helvetica, Arial |
| `neurips` (NeurIPS / ICML / ICLR) | 139.7 mm (5.50 in) | 171.4 mm (6.75 in) | >= 6.0 pt | 300 / 300 DPI | YES | Times New Roman, Computer Modern, Helvetica |
| `cell` (Cell Press) | 85.0 mm (3.35 in) | 174.0 mm (6.85 in) | >= 6.0 pt | 300 / 500 DPI | YES | Arial, Helvetica, DejaVu Sans |
| `pnas` (PNAS) | 87.0 mm (3.43 in) | 178.0 mm (7.01 in) | >= 6.0 pt | 300 / 600 DPI | YES | Helvetica, Arial, DejaVu Sans |

## Universal Cross-Language Pre-Flight Rules (Python / R / MATLAB / Origin)

1. **Export at Exact Physical Column Width**: Never design a 16-inch plot and blindly shrink it in LaTeX (`\includegraphics[width=\linewidth]`); shrinking scales 10 pt text down to illegible 2.5 pt.
2. **Embed Vector Fonts (Zero Type-3 Bitmaps)**:
   - **Python / Matplotlib**: `plt.rcParams['pdf.fonttype'] = 42; plt.rcParams['ps.fonttype'] = 42`
   - **R / ggplot2**: `ggsave('fig1.pdf', device = cairo_pdf, width = 89, height = 65, units = 'mm')`
   - **MATLAB**: `exportgraphics(gcf, 'fig1.pdf', 'ContentType', 'vector')`
3. **Colorblind-Safe & Grayscale-Distinct Palettes**: Avoid raw Red/Green (`#ff0000`/`#00ff00`) and `jet`/`rainbow` colormaps; use Okabe-Ito, Nature NPG, or perceptually uniform `viridis`/`cividis` (minimum simulated CVD `ΔE2000 >= 12.0`).
4. **Zero Label Overlap & Zero Edge Clipping**: Ensure legends never cover data curves, tick labels never collide, and outer axis labels are not clipped at canvas borders.

## Per-Journal Contracts

### `nature` — Nature Portfolio (Springer Nature)
- **Column Widths**: Single `89.0 mm` (`3.50 in`) | Double `183.0 mm` (`7.20 in`) | Max Height `247.0 mm`
- **Typography**: `5.0–12.0 pt` at final printed size | Fonts: `Helvetica, Arial, DejaVu Sans` | Panel labels: lowercase bold sans-serif (a, b, c) at 8 pt
- **Resolution & Vectors**: Halftone `>= 300 DPI` | Line art `>= 600 DPI` | Type-3 bitmap fonts: `FORBIDDEN` | Font embedding: `REQUIRED`
- **Color Accessibility**: Machado (2009) CVD `min ΔE2000 >= 12.0` | Grayscale `min ΔL* >= 10.0`
- **Guideline Reference**: https://www.nature.com/nature/for-authors/final-submission
- Standard widths: 89 mm (single column) or 183 mm (double column); max depth 247 mm.
- Lettering at final printed size should be 5-7 pt sans-serif (Helvetica/Arial); never below 5 pt.
- Avoid red/green combinations; prefer colorblind-safe Okabe-Ito or viridis palettes.
- Embed TrueType (Type-42) fonts in PDF: matplotlib `pdf.fonttype = 42`.

### `science` — Science (AAAS) (AAAS)
- **Column Widths**: Single `55.0 mm` (`2.17 in`) | Double `120.0 mm` (`4.72 in`) | Max Height `230.0 mm`
- **Typography**: `6.0–12.0 pt` at final printed size | Fonts: `Helvetica, Arial, DejaVu Sans` | Panel labels: uppercase bold sans-serif (A, B, C)
- **Resolution & Vectors**: Halftone `>= 300 DPI` | Line art `>= 600 DPI` | Type-3 bitmap fonts: `FORBIDDEN` | Font embedding: `REQUIRED`
- **Color Accessibility**: Machado (2009) CVD `min ΔE2000 >= 12.0` | Grayscale `min ΔL* >= 10.0`
- **Guideline Reference**: https://www.science.org/content/page/instructions-preparing-initial-manuscript
- Column widths: 55 mm (1 column), 120 mm (2 columns), up to 183 mm (full 3-column).
- Minimum printed text size is 6 pt sans-serif (Helvetica/Arial).
- All vector text must remain editable (embedded TrueType/OpenType, no Type-3 bitmap fonts).

### `ieee` — IEEE Transactions & Conferences (IEEE)
- **Column Widths**: Single `88.9 mm` (`3.50 in`) | Double `181.9 mm` (`7.16 in`) | Max Height `235.0 mm`
- **Typography**: `6.0–14.0 pt` at final printed size | Fonts: `Times New Roman, Helvetica, Arial, DejaVu Sans` | Panel labels: parenthesized lowercase ((a), (b), (c))
- **Resolution & Vectors**: Halftone `>= 300 DPI` | Line art `>= 600 DPI` | Type-3 bitmap fonts: `FORBIDDEN` | Font embedding: `REQUIRED`
- **Color Accessibility**: Machado (2009) CVD `min ΔE2000 >= 12.0` | Grayscale `min ΔL* >= 12.0`
- **Guideline Reference**: https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/
- Column widths: 3.5 in (88.9 mm) single column, 7.16 in (181.9 mm) double column.
- IEEE PDF eXpress strictly rejects Type-3 bitmap fonts and unembedded fonts.
- Keep printed labels >= 8 pt (hard floor 6 pt) and ensure high grayscale print contrast.

### `neurips` — NeurIPS / ICML / ICLR (ML Conferences (NeurIPS / ICML / ICLR))
- **Column Widths**: Single `139.7 mm` (`5.50 in`) | Double `171.4 mm` (`6.75 in`) | Max Height `228.6 mm`
- **Typography**: `6.0–14.0 pt` at final printed size | Fonts: `Times New Roman, Computer Modern, Helvetica, DejaVu Sans` | Panel labels: parenthesized lowercase ((a), (b)) or subfigure captions
- **Resolution & Vectors**: Halftone `>= 300 DPI` | Line art `>= 300 DPI` | Type-3 bitmap fonts: `FORBIDDEN` | Font embedding: `REQUIRED`
- **Color Accessibility**: Machado (2009) CVD `min ΔE2000 >= 12.0` | Grayscale `min ΔL* >= 10.0`
- **Guideline Reference**: https://neurips.cc/Conferences/2025/PaperInformation/StyleFiles
- NeurIPS single-column textwidth is 5.5 in (139.7 mm); ICML/ICLR full width is 6.75 in (171.45 mm).
- Vector PDF figures with embedded Type-42 fonts prevent blurry zoomed curves in OpenReview.
- Axis labels and legends should match 8-10 pt body text when rendered at column width (>= 6 pt floor).

### `cell` — Cell Press (Elsevier / Cell Press)
- **Column Widths**: Single `85.0 mm` (`3.35 in`) | Double `174.0 mm` (`6.85 in`) | Max Height `230.0 mm`
- **Typography**: `6.0–12.0 pt` at final printed size | Fonts: `Arial, Helvetica, DejaVu Sans` | Panel labels: uppercase bold sans-serif (A, B, C) at 12 pt
- **Resolution & Vectors**: Halftone `>= 300 DPI` | Line art `>= 500 DPI` | Type-3 bitmap fonts: `FORBIDDEN` | Font embedding: `REQUIRED`
- **Color Accessibility**: Machado (2009) CVD `min ΔE2000 >= 12.0` | Grayscale `min ΔL* >= 10.0`
- **Guideline Reference**: https://www.cell.com/figureguidelines
- Standard widths: 85 mm (single column), 114 mm (1.5 column), 174 mm (full double column).
- Text should be 6-8 pt Arial/Helvetica at final size; never smaller than 6 pt.
- Colorblind-safe palettes are strongly enforced across all Cell Press titles.

### `pnas` — PNAS (National Academy of Sciences)
- **Column Widths**: Single `87.0 mm` (`3.43 in`) | Double `178.0 mm` (`7.01 in`) | Max Height `230.0 mm`
- **Typography**: `6.0–12.0 pt` at final printed size | Fonts: `Helvetica, Arial, DejaVu Sans` | Panel labels: uppercase bold sans-serif (A, B, C)
- **Resolution & Vectors**: Halftone `>= 300 DPI` | Line art `>= 600 DPI` | Type-3 bitmap fonts: `FORBIDDEN` | Font embedding: `REQUIRED`
- **Color Accessibility**: Machado (2009) CVD `min ΔE2000 >= 12.0` | Grayscale `min ΔL* >= 10.0`
- **Guideline Reference**: https://www.pnas.org/author-center/submitting-your-manuscript
- Column widths: 87 mm (single column), 114 mm (1.5 column), 178 mm (double column).
- All lettering must be >= 6 pt at final size in sans-serif (Helvetica/Arial).
- Embed all fonts and avoid overlapping labels or clipped axis ticks.
