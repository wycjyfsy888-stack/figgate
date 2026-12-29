# `figgate` Reproducible Accuracy & Latency Benchmarks

> Generated live by [`benchmarks/run_benchmark.py`](../benchmarks/run_benchmark.py) on `2026-12-29 20:35` (`figgate v1.0.0`, Python `3.12.10`, `Windows 11`). Zero LLM calls, zero user-code execution — 100% deterministic local measurement.

## Headline Metrics (14-Case Multi-Journal Corpus: PDF / SVG / PNG)

| Metric | Measured Result |
| :--- | :---: |
| **Defect Detection Recall (TP / (TP + FN))** | **100.0%** (7/7) |
| **Precision (TP / (TP + FP))** | **100.0%** |
| **False-Positive Rate on Clean Figures (incl. `viridis` + 1D Colorbar)** | **0.0%** (0/7) |
| **Median Audit Latency** | **30.7 ms** |
| **P95 Audit Latency** | **91.5 ms** |
| **User Plotting Script Execution** | **0 lines executed (100% static artifact parsing)** |

## Per-Case Ground-Truth Breakdown

| Case ID | Format | Journal Spec | Scenario | Expected | Measured | Findings | Latency | Match |
| :--- | :---: | :--- | :--- | :---: | :---: | :--- | :---: | :---: |
| `F1_nature_multi_slop` | PDF | `nature (single)` | Default AI PDF (Type-3, 2.8pt scaled, R/G CVD, legend overlap) | FAIL | **FAIL (7/100)** | `FONT-TYPE3, TYPO-SMALL-FONT, CVD-COLOR-COLLISION, LAYOUT-LEGEND-OVERLAP, GEOM-WIDTH-MISMATCH` | 91.5 ms | PASS |
| `F2_ieee_type3_font` | PDF | `ieee (single)` | IEEE PDF with Matplotlib default Type-3 bitmap font | FAIL | **FAIL (75/100)** | `FONT-TYPE3` | 31.7 ms | PASS |
| `F3_science_scaled_tiny_pt` | PDF | `science (single)` | 180mm PDF downscaled to Science 55mm -> 2.1pt effective text | FAIL | **FAIL (66/100)** | `TYPO-SMALL-FONT, GEOM-WIDTH-MISMATCH` | 32.0 ms | PASS |
| `F4_nature_text_overlap` | PDF | `nature (single)` | Colliding vector text spans inside plot | FAIL | **FAIL (82/100)** | `LAYOUT-TEXT-OVERLAP` | 21.4 ms | PASS |
| `F5_cell_cvd_collision` | PDF | `cell (single)` | Red/Green (#d62728 vs #2ca02c) Deuteranopia collapse | FAIL | **FAIL (82/100)** | `CVD-COLOR-COLLISION` | 47.8 ms | PASS |
| `F6_pnas_low_dpi_png` | PNG | `pnas (single)` | Low-resolution 380px PNG (~111 DPI at PNAS 87mm) | FAIL | **FAIL (71/100)** | `GEOM-LOW-DPI, LAYOUT-WHITESPACE-WASTE` | 17.9 ms | PASS |
| `F7_nature_svg_flaws` | SVG | `nature (single)` | Cross-language SVG with 3pt text & Red/Green CVD fail | FAIL | **FAIL (62/100)** | `TYPO-SMALL-FONT, CVD-COLOR-COLLISION` | 8.7 ms | PASS |
| `P1_nature_clean_pdf` | PDF | `nature (single)` | Nature 89mm PDF (Type-42, Okabe-Ito, 95% CI, panel a) | PASS | **PASS (100/100)** | `—` | 29.7 ms | PASS |
| `P2_ieee_pareto_pdf` | PDF | `ieee (single)` | IEEE 88.9mm Pareto front PDF (Type-42, crisp legend) | PASS | **PASS (100/100)** | `—` | 32.9 ms | PASS |
| `P3_neurips_viridis_cbar` | PDF | `neurips (single)` | NeurIPS 139.7mm viridis pcolormesh + 1D colorbar (FP test) | PASS | **PASS (100/100)** | `—` | 41.9 ms | PASS |
| `P4_science_double_pdf` | PDF | `science (double)` | Science 120mm double-column vector PDF | PASS | **PASS (95/100)** | `CVD-GRAYSCALE-LOW-CONTRAST` | 20.9 ms | PASS |
| `P5_cell_single_pdf` | PDF | `cell (single)` | Cell Press 85mm single-column vector PDF | PASS | **PASS (95/100)** | `CVD-GRAYSCALE-LOW-CONTRAST` | 28.3 ms | PASS |
| `P6_pnas_600dpi_png` | PNG | `pnas (single)` | PNAS 600 DPI PNG with DPI header & Okabe-Ito palette | PASS | **PASS (95/100)** | `LAYOUT-WHITESPACE-WASTE` | 141.3 ms | PASS |
| `P7_nature_clean_svg` | SVG | `nature (single)` | Nature 89mm SVG with 7.5pt typography & Okabe-Ito | PASS | **PASS (100/100)** | `—` | 6.3 ms | PASS |

## Reproduce Locally

```bash
python benchmarks/run_benchmark.py
```
