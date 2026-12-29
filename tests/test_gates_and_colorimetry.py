"""Unit tests for all zero-execution deterministic gates & Machado 2009 CIEDE2000 colorimetry."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from figgate import audit_figure, compare_figures, load_journal
from figgate.core.ast_stat_lint import lint_python_script_ast
from figgate.core.cvd_color_gate import (
    audit_palette_colors,
    ciede2000,
    simulate_cvd_srgb,
    srgb_to_lab,
)


def test_ciede2000_identity_and_machado_red_green_vs_okabe_ito() -> None:
    # Exact identity: delta E between identical Lab colors must be 0.0
    blue_lab = srgb_to_lab(np.array([0, 114, 178], dtype=np.float64))
    assert ciede2000(blue_lab, blue_lab) == 0.0

    spec = load_journal("nature")

    # Classic Red/Green failure under Deuteranopia / Protanopia
    rg_palette = [
        np.array([214.0, 39.0, 40.0]),   # #d62728
        np.array([44.0, 160.0, 44.0]),   # #2ca02c
    ]
    rg_findings, rg_meta = audit_palette_colors(rg_palette, spec)
    assert any(f.code == "CVD-COLOR-COLLISION" for f in rg_findings)
    assert rg_meta["min_cvd_delta_e2000"] < spec.min_cvd_delta_e2000

    # Okabe-Ito Deep Blue vs Amber must pass with huge CVD margin
    oi_palette = [
        np.array([0.0, 114.0, 178.0]),   # #0072B2
        np.array([230.0, 159.0, 0.0]),   # #E69F00
    ]
    oi_findings, oi_meta = audit_palette_colors(oi_palette, spec)
    assert not any(f.code == "CVD-COLOR-COLLISION" for f in oi_findings)
    assert oi_meta["min_cvd_delta_e2000"] > 25.0

    # Check simulated CVD stays within valid [0, 255] sRGB bounds
    sim = simulate_cvd_srgb(np.array(oi_palette), "Tritanopia")
    assert sim.min() >= 0.0 and sim.max() <= 255.0


def test_pdf_slop_catches_type3_small_font_width_legend_and_cvd(tmp_path: Path) -> None:
    bad_pdf = tmp_path / "slop.pdf"
    x = np.linspace(0, 10, 40)
    with plt.rc_context({"pdf.fonttype": 3, "font.size": 8.0}):
        fig, ax = plt.subplots(figsize=(10.5, 6.0))
        ax.plot(x, np.sin(x) * 0.2 + 0.5, color="#d62728", lw=3.0, label="Model A")
        ax.plot(x, np.cos(x) * 0.2 + 0.5, color="#2ca02c", lw=3.0, label="Model B")
        ax.set_xlabel("Iteration")
        ax.set_ylabel("Metric")
        ax.legend(loc="center", frameon=True, facecolor="white")
        fig.savefig(bad_pdf)
        plt.close(fig)

    overlay_png = tmp_path / "slop_overlay.png"
    rep = audit_figure(bad_pdf, journal="nature", emit_overlay=True, overlay_path=overlay_png)
    codes = {f.code for f in rep.findings}

    assert rep.passed is False
    assert rep.score < 50
    assert "FONT-TYPE3" in codes
    assert "TYPO-SMALL-FONT" in codes
    assert "GEOM-WIDTH-MISMATCH" in codes
    assert "CVD-COLOR-COLLISION" in codes
    assert "LAYOUT-LEGEND-OVERLAP" in codes
    assert overlay_png.is_file()
    assert rep.overlay_path == str(overlay_png.resolve())


def test_pdf_clean_nature_figure_passes_strict_with_high_score(tmp_path: Path) -> None:
    good_pdf = tmp_path / "clean.pdf"
    x = np.linspace(0, 10, 30)
    with plt.rc_context(
        {
            "pdf.fonttype": 42,
            "font.family": "sans-serif",
            "font.size": 7.5,
            "axes.labelsize": 8.0,
            "xtick.labelsize": 7.0,
            "ytick.labelsize": 7.0,
            "legend.fontsize": 7.0,
        }
    ):
        fig, ax = plt.subplots(figsize=(89.0 / 25.4, 62.0 / 25.4), constrained_layout=True)
        ax.plot(x, 0.6 + 0.35 * (1 - np.exp(-x / 3)), color="#0072B2", lw=1.6, label="Ours")
        ax.plot(x, 0.55 + 0.25 * (1 - np.exp(-x / 4)), color="#E69F00", ls="--", lw=1.6, label="Base")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.set_xlabel("Epoch")
        ax.set_ylabel("F1 Score")
        ax.set_ylim(0.5, 1.0)
        ax.legend(loc="lower right", frameon=False)
        fig.savefig(good_pdf, bbox_inches="tight", pad_inches=0.06)
        plt.close(fig)

    rep = audit_figure(good_pdf, journal="nature")
    assert rep.passed is True
    assert rep.error_count == 0
    assert rep.score >= 95


def test_pdf_vector_pcolormesh_with_colorbar_does_not_false_trigger_low_dpi(tmp_path: Path) -> None:
    heat_pdf = tmp_path / "heatmap.pdf"
    mat = np.linspace(0.0, 1.0, 25).reshape(5, 5)
    with plt.rc_context({"pdf.fonttype": 42, "font.size": 8.0}):
        fig, ax = plt.subplots(figsize=(139.7 / 25.4, 75.0 / 25.4), constrained_layout=True)
        im = ax.pcolormesh(mat, cmap="viridis", vmin=0.0, vmax=1.0)
        fig.colorbar(im, ax=ax, label="Value")
        ax.set_xlabel("X")
        ax.set_ylabel("Y")
        fig.savefig(heat_pdf, bbox_inches="tight", pad_inches=0.06)
        plt.close(fig)

    rep = audit_figure(heat_pdf, journal="neurips")
    assert not any(f.code == "GEOM-LOW-DPI" for f in rep.findings)
    assert rep.passed is True


def test_pdf_text_overlap_detection(tmp_path: Path) -> None:
    overlap_pdf = tmp_path / "text_overlap.pdf"
    with plt.rc_context({"pdf.fonttype": 42, "font.size": 9.0}):
        fig, ax = plt.subplots(figsize=(89.0 / 25.4, 58.0 / 25.4))
        ax.text(0.50, 0.50, "Long Label Alpha", ha="center", va="center", fontsize=11)
        ax.text(0.52, 0.50, "Long Label Beta", ha="center", va="center", fontsize=11)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        fig.savefig(overlap_pdf, bbox_inches="tight", pad_inches=0.06)
        plt.close(fig)

    rep = audit_figure(overlap_pdf, journal="nature")
    assert any(f.code == "LAYOUT-TEXT-OVERLAP" for f in rep.findings)


def test_png_low_dpi_vs_high_dpi_and_compare_card(tmp_path: Path) -> None:
    low_png = tmp_path / "low.png"
    high_png = tmp_path / "high.png"

    # Low-DPI 400x300 PNG with red/green bands
    arr_low = np.full((300, 400, 3), 255, dtype=np.uint8)
    arr_low[60:110, 40:360] = [214, 39, 40]
    arr_low[160:210, 40:360] = [44, 160, 44]
    Image.fromarray(arr_low).save(low_png)

    # High-DPI 1200x800 PNG (342 DPI at Nature 89mm) with Okabe-Ito colors + DPI metadata
    arr_high = np.full((800, 1200, 3), 255, dtype=np.uint8)
    arr_high[120:260, 100:1100] = [0, 114, 178]
    arr_high[420:560, 100:1100] = [230, 159, 0]
    Image.fromarray(arr_high).save(high_png, dpi=(300, 300))

    rep_low = audit_figure(low_png, journal="nature")
    assert any(f.code == "GEOM-LOW-DPI" for f in rep_low.findings)
    assert any(f.code == "CVD-COLOR-COLLISION" for f in rep_low.findings)

    rep_high = audit_figure(high_png, journal="nature")
    assert rep_high.passed is True
    assert rep_high.score >= 95

    card = tmp_path / "compare_card.png"
    cmp = compare_figures(low_png, high_png, journal="nature", card_output_path=card)
    assert cmp["score_delta"] > 30
    assert cmp["passed_after"] is True
    assert card.is_file()


def test_svg_audit_catches_tiny_font_and_red_green_collision(tmp_path: Path) -> None:
    svg = tmp_path / "sample.svg"
    svg.write_text(
        """<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="60mm" viewBox="0 0 89 60">
  <rect width="89" height="60" fill="#ffffff"/>
  <line x1="10" y1="20" x2="80" y2="20" stroke="#d62728" stroke-width="2"/>
  <line x1="10" y1="40" x2="80" y2="40" stroke="#2ca02c" stroke-width="2"/>
  <text x="15" y="15" font-size="3pt">Tiny label</text>
</svg>""",
        encoding="utf-8",
    )
    rep = audit_figure(svg, journal="nature")
    codes = {f.code for f in rep.findings}
    assert "TYPO-SMALL-FONT" in codes
    assert "CVD-COLOR-COLLISION" in codes


def test_ast_stat_lint_is_zero_execution_and_catches_traps(tmp_path: Path) -> None:
    marker = tmp_path / "should_never_be_created.txt"
    script = tmp_path / "bad_plot.py"
    script.write_text(
        f"""from pathlib import Path
Path({str(marker)!r}).write_text("EXECUTED!")  # Must NEVER execute!
import matplotlib.pyplot as plt
fig, ax = plt.subplots()
ax.bar([1, 2], [95, 98])
ax.set_ylim(90, 100)
ax.imshow([[1, 2]], cmap="jet")
fig.savefig("out.pdf", dpi=100)
""",
        encoding="utf-8",
    )
    findings, meta = lint_python_script_ast(script, load_journal("ieee"))
    codes = {f.code for f in findings}
    assert not marker.exists(), "AST linter must NEVER execute user scripts!"
    assert meta["zero_execution_ast_only"] is True
    assert "STAT-TRUNCATED-BAR-YAXIS" in codes
    assert "STAT-RAINBOW-CMAP" in codes
    assert "STAT-LOW-DPI-SAVEFIG" in codes
    assert "STAT-PDF-FONTTYPE-DEFAULT" in codes
