"""Main zero-execution orchestration engine for figgate."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from PIL import Image

from figgate.core.ast_stat_lint import lint_python_script_ast
from figgate.core.bbox_collision import check_pdf_collisions, check_raster_whitespace
from figgate.core.cvd_color_gate import check_raster_cvd, check_svg_cvd
from figgate.core.font_vector_gate import check_pdf_fonts, check_svg_fonts
from figgate.core.geometry_gate import (
    check_pdf_geometry,
    check_png_geometry,
    check_svg_geometry,
)
from figgate.core.overlay_renderer import render_audit_overlay, render_before_after_card
from figgate.models import AuditReport, Finding, Severity
from figgate.specs import resolve_journal_and_layout

SUPPORTED_FORMATS = {".pdf", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}


def _render_pdf_to_rgb(doc: pymupdf.Document, dpi: int = 160) -> np.ndarray:
    page = doc[0]
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 3:
        return arr.copy()
    if pix.n == 1:
        return np.repeat(arr, 3, axis=2)
    return arr[:, :, :3].copy()


def _load_artifact_rgb(path: Path) -> np.ndarray | None:
    ext = path.suffix.lower()
    if ext == ".pdf":
        with pymupdf.open(path) as doc:
            return _render_pdf_to_rgb(doc, dpi=180)
    if ext in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}:
        with Image.open(path) as img:
            return np.asarray(img.convert("RGB"), dtype=np.uint8)
    return None


def audit_figure(
    file_path: str | Path,
    journal: str = "nature",
    *,
    layout: str | None = None,
    pass_threshold: int = 95,
    script_path: str | Path | None = None,
    emit_overlay: bool = False,
    overlay_path: str | Path | None = None,
) -> AuditReport:
    """Run all zero-execution deterministic quality gates against a PDF, SVG, or PNG figure."""
    t0 = time.perf_counter()
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Figure artifact not found: {path}")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported artifact format '{ext}'. Supported: {', '.join(sorted(SUPPORTED_FORMATS))}"
        )

    spec, resolved_layout = resolve_journal_and_layout(journal, layout)
    target_w_mm = spec.target_width_mm(resolved_layout)
    findings: list[Finding] = []
    metadata: dict[str, Any] = {"zero_execution": True}
    rgb_preview: np.ndarray | None = None

    if ext == ".pdf":
        with pymupdf.open(path) as doc:
            if len(doc) == 0:
                raise ValueError(f"PDF has 0 pages: {path}")
            rgb_preview = _render_pdf_to_rgb(doc, dpi=160)
            g_find, g_meta = check_pdf_geometry(doc, spec, resolved_layout, rgb_preview=rgb_preview)
            f_find, f_meta = check_pdf_fonts(doc, spec, resolved_layout)
            c_find, c_meta = check_pdf_collisions(doc)
            v_find, v_meta = check_raster_cvd(rgb_preview, spec)
            findings.extend(g_find + f_find + c_find + v_find)
            metadata.update(
                {"geometry": g_meta, "typography": f_meta, "layout": c_meta, "colorimetry": v_meta}
            )
    elif ext == ".svg":
        g_find, g_meta = check_svg_geometry(path, spec, resolved_layout)
        scale_factor = float(g_meta.get("scale_factor_to_column") or 1.0)
        f_find, f_meta = check_svg_fonts(path, spec, resolved_layout, scale_to_target=scale_factor)
        v_find, v_meta = check_svg_cvd(path, spec)
        findings.extend(g_find + f_find + v_find)
        metadata.update({"geometry": g_meta, "typography": f_meta, "colorimetry": v_meta})
    else:
        with Image.open(path) as img:
            rgb_preview = np.asarray(img.convert("RGB"), dtype=np.uint8)
            g_find, g_meta = check_png_geometry(img, rgb_preview, spec, resolved_layout)
        w_find, w_meta = check_raster_whitespace(rgb_preview)
        v_find, v_meta = check_raster_cvd(rgb_preview, spec)
        findings.extend(g_find + w_find + v_find)
        metadata.update(
            {
                "geometry": g_meta,
                "layout": w_meta,
                "colorimetry": v_meta,
                "typography": {"note": "Vector font inspection requires PDF or SVG export."},
            }
        )

    if script_path is not None:
        sp = Path(script_path).resolve()
        if not sp.is_file():
            raise FileNotFoundError(f"Plotting script not found: {sp}")
        a_find, a_meta = lint_python_script_ast(sp, spec)
        findings.extend(a_find)
        metadata["ast_lint"] = a_meta

    # Order findings deterministically: ERROR first, highest penalty first
    findings.sort(
        key=lambda f: (0 if f.severity == Severity.ERROR else (1 if f.severity == Severity.WARNING else 2), -f.penalty, f.code)
    )
    total_penalty = sum(f.penalty for f in findings)
    score = max(0, min(100, 100 - total_penalty))
    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    passed = score >= pass_threshold and err_count == 0
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    report = AuditReport(
        file_path=str(path),
        file_format=ext.lstrip("."),
        journal_id=spec.id,
        journal_name=spec.name,
        layout=resolved_layout,
        target_width_mm=target_w_mm,
        score=score,
        pass_threshold=pass_threshold,
        passed=passed,
        elapsed_ms=elapsed_ms,
        metadata=metadata,
        findings=findings,
    )

    if emit_overlay and rgb_preview is not None:
        out_p = Path(overlay_path) if overlay_path else path.with_suffix(".audit_overlay.png")
        saved = render_audit_overlay(rgb_preview, report, out_p)
        report.overlay_path = str(saved.resolve())

    return report


def compare_figures(
    before_path: str | Path,
    after_path: str | Path,
    journal: str = "nature",
    *,
    layout: str | None = None,
    pass_threshold: int = 95,
    card_output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Audit before/after figures and optionally emit a side-by-side comparison card PNG."""
    before_rep = audit_figure(before_path, journal=journal, layout=layout, pass_threshold=pass_threshold)
    after_rep = audit_figure(after_path, journal=journal, layout=layout, pass_threshold=pass_threshold)

    before_codes = {f.code for f in before_rep.findings}
    after_codes = {f.code for f in after_rep.findings}

    card_path_str: str | None = None
    if card_output_path is not None:
        b_rgb = _load_artifact_rgb(Path(before_path))
        a_rgb = _load_artifact_rgb(Path(after_path))
        if b_rgb is not None and a_rgb is not None:
            saved = render_before_after_card(b_rgb, before_rep, a_rgb, after_rep, Path(card_output_path))
            card_path_str = str(saved.resolve())

    return {
        "journal_id": after_rep.journal_id,
        "layout": after_rep.layout,
        "score_before": before_rep.score,
        "score_after": after_rep.score,
        "score_delta": after_rep.score - before_rep.score,
        "resolved_codes": sorted(before_codes - after_codes),
        "remaining_codes": sorted(after_codes),
        "passed_after": after_rep.passed,
        "comparison_card_path": card_path_str,
        "before": before_rep.to_dict(),
        "after": after_rep.to_dict(),
    }
