"""Zero-execution physical geometry, DPI, and edge-clipping gate for PDF, SVG, and PNG."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from PIL import Image

from figgate.models import BBox, Finding, JournalSpec, Severity

PT_TO_MM = 25.4 / 72.0
MM_TO_IN = 1.0 / 25.4
_UNIT_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|in|pt|pc|px|)?\s*$", re.IGNORECASE)


def _parse_svg_length_mm(raw: str | None) -> float | None:
    if not raw:
        return None
    m = _UNIT_RE.match(raw)
    if not m:
        return None
    val = float(m.group(1))
    unit = (m.group(2) or "px").lower()
    factors = {
        "mm": 1.0,
        "cm": 10.0,
        "in": 25.4,
        "pt": 25.4 / 72.0,
        "pc": 25.4 / 6.0,
        "px": 25.4 / 96.0,
    }
    return val * factors.get(unit, 25.4 / 96.0)


def _detect_raster_edge_clipping(rgb: np.ndarray) -> list[tuple[str, BBox, float]]:
    """Detect non-background content touching canvas borders (potential clipped labels/curves)."""
    h, w, _ = rgb.shape
    if h < 40 or w < 40:
        return []

    # Estimate background color from the 4 corner pixels (median)
    corners = np.array(
        [rgb[0, 0], rgb[0, w - 1], rgb[h - 1, 0], rgb[h - 1, w - 1]],
        dtype=np.float32,
    )
    bg = np.median(corners, axis=0)
    dist = np.linalg.norm(rgb.astype(np.float32) - bg[None, None, :], axis=2)
    fg = dist > 28.0

    # If > 85% of border pixels are foreground, it is an intentional full-bleed background/border
    border_all = np.concatenate([fg[0, :], fg[-1, :], fg[:, 0], fg[:, -1]])
    if float(np.mean(border_all)) > 0.70:
        return []

    clipped: list[tuple[str, BBox, float]] = []
    edges: list[tuple[str, np.ndarray, BBox]] = [
        ("top", fg[0:2, :].any(axis=0), BBox(0.05, 0.0, 0.95, 0.05)),
        ("bottom", fg[-2:, :].any(axis=0), BBox(0.05, 0.95, 0.95, 1.0)),
        ("left", fg[:, 0:2].any(axis=1), BBox(0.0, 0.05, 0.05, 0.95)),
        ("right", fg[:, -2:].any(axis=1), BBox(0.95, 0.05, 1.0, 0.95)),
    ]
    for side, line_mask, default_box in edges:
        ratio = float(np.mean(line_mask))
        # Clipped text/curves usually occupy 1.2%..55% of an edge; ignore 1-2px noise and full borders
        if 0.012 <= ratio <= 0.55:
            idx = np.flatnonzero(line_mask)
            lo = float(idx[0]) / max(1, len(line_mask) - 1)
            hi = float(idx[-1]) / max(1, len(line_mask) - 1)
            if side in {"top", "bottom"}:
                y0, y1 = (0.0, 0.06) if side == "top" else (0.94, 1.0)
                box = BBox(max(0.0, lo - 0.02), y0, min(1.0, hi + 0.02), y1).clamp()
            else:
                x0, x1 = (0.0, 0.06) if side == "left" else (0.94, 1.0)
                box = BBox(x0, max(0.0, lo - 0.02), x1, min(1.0, hi + 0.02)).clamp()
            clipped.append((side, box if box.area > 0 else default_box, round(ratio * 100.0, 1)))
    return clipped


def check_pdf_geometry(
    doc: pymupdf.Document,
    spec: JournalSpec,
    layout: str,
    rgb_preview: np.ndarray | None = None,
) -> tuple[list[Finding], dict[str, Any]]:
    """Audit PDF physical MediaBox dimensions, embedded image DPI, and edge clipping."""
    findings: list[Finding] = []
    page = doc[0]
    rect = page.rect
    width_mm = float(rect.width) * PT_TO_MM
    height_mm = float(rect.height) * PT_TO_MM
    target_w = spec.target_width_mm(layout)
    scale_to_target = target_w / width_mm if width_mm > 0 else 1.0
    scaled_height_mm = height_mm * min(1.0, scale_to_target)

    meta: dict[str, Any] = {
        "width_mm": round(width_mm, 2),
        "height_mm": round(height_mm, 2),
        "width_in": round(width_mm * MM_TO_IN, 2),
        "height_in": round(height_mm * MM_TO_IN, 2),
        "target_width_mm": round(target_w, 2),
        "scale_factor_to_column": round(min(1.0, scale_to_target), 3),
        "page_count": len(doc),
    }

    if len(doc) > 1:
        findings.append(
            Finding(
                code="GEOM-MULTIPAGE",
                gate="geometry",
                severity=Severity.WARNING,
                penalty=4,
                message=f"PDF contains {len(doc)} pages; only page 1 is audited. Export single-page standalone figures.",
                fix_hint="Export each figure as its own single-page PDF (`plt.savefig('fig1.pdf')`).",
                metrics={"page_count": len(doc)},
            )
        )

    rel_diff_pct = abs(width_mm - target_w) / target_w * 100.0 if target_w > 0 else 0.0
    if rel_diff_pct > spec.width_tolerance_pct:
        over = width_mm > target_w
        sev = Severity.ERROR if rel_diff_pct > 45.0 else Severity.WARNING
        pen = 12 if sev == Severity.ERROR else 6
        direction = "wider" if over else "narrower"
        findings.append(
            Finding(
                code="GEOM-WIDTH-MISMATCH",
                gate="geometry",
                severity=sev,
                penalty=pen,
                message=(
                    f"Figure width {width_mm:.1f} mm ({width_mm * MM_TO_IN:.2f} in) is {rel_diff_pct:.0f}% "
                    f"{direction} than {spec.name} {layout}-column target ({target_w:.1f} mm / {target_w * MM_TO_IN:.2f} in)."
                ),
                fix_hint=(
                    f"Design figure at exact {target_w:.1f} mm ({target_w * MM_TO_IN:.2f} in) width "
                    f"(Matplotlib: `figsize=({target_w * MM_TO_IN:.2f}, ...)` | R: `width={target_w:.1f}, units='mm'`)."
                ),
                metrics={
                    "width_mm": round(width_mm, 2),
                    "target_width_mm": round(target_w, 2),
                    "diff_pct": round(rel_diff_pct, 1),
                },
            )
        )

    if scaled_height_mm > spec.max_height_mm:
        findings.append(
            Finding(
                code="GEOM-HEIGHT-EXCEEDED",
                gate="geometry",
                severity=Severity.ERROR,
                penalty=10,
                message=(
                    f"Printed height {scaled_height_mm:.1f} mm exceeds {spec.name} maximum depth "
                    f"({spec.max_height_mm:.1f} mm)."
                ),
                fix_hint=f"Reduce figure height below {spec.max_height_mm:.0f} mm so caption fits on the page.",
                bbox=BBox(0.02, 0.02, 0.98, 0.98),
                metrics={"height_mm": round(scaled_height_mm, 2), "max_height_mm": spec.max_height_mm},
            )
        )

    # Audit embedded 2D raster images inside the PDF for effective DPI
    # (Skip 1D colorbar gradient strips where width<=2 or height<=2 px by design.)
    min_embedded_dpi: float | None = None
    worst_img_bbox: BBox | None = None
    for img_info in page.get_images(full=True):
        xref = int(img_info[0])
        px_w = int(img_info[2])
        px_h = int(img_info[3])
        if px_w <= 4 or px_h <= 4:
            continue
        rects = page.get_image_rects(xref)
        for r in rects:
            if r.width <= 1 or r.height <= 1:
                continue
            # Skip thin 1D colorbar gradient strips (e.g. Matplotlib colorbar 9pt x 190pt)
            short_pt = min(float(r.width), float(r.height))
            long_pt = max(float(r.width), float(r.height))
            if short_pt <= 22.0 and (long_pt / max(short_pt, 1e-6)) >= 8.0:
                continue
            disp_w_in = (float(r.width) / 72.0) * min(1.0, scale_to_target)
            disp_h_in = (float(r.height) / 72.0) * min(1.0, scale_to_target)
            eff_dpi = min(px_w / max(disp_w_in, 1e-6), px_h / max(disp_h_in, 1e-6))
            if min_embedded_dpi is None or eff_dpi < min_embedded_dpi:
                min_embedded_dpi = eff_dpi
                worst_img_bbox = BBox(
                    r.x0 / max(rect.width, 1e-6),
                    r.y0 / max(rect.height, 1e-6),
                    r.x1 / max(rect.width, 1e-6),
                    r.y1 / max(rect.height, 1e-6),
                ).clamp()

    if min_embedded_dpi is not None:
        meta["min_embedded_raster_dpi"] = round(min_embedded_dpi, 1)
        if min_embedded_dpi < spec.min_dpi_halftone:
            findings.append(
                Finding(
                    code="GEOM-LOW-DPI",
                    gate="geometry",
                    severity=Severity.ERROR,
                    penalty=18,
                    message=(
                        f"Embedded raster inside PDF has effective resolution {min_embedded_dpi:.0f} DPI "
                        f"(< {spec.min_dpi_halftone} DPI required by {spec.name})."
                    ),
                    fix_hint=f"Re-export embedded raster layers at >= {spec.min_dpi_halftone} DPI (or keep curves vectorized).",
                    bbox=worst_img_bbox,
                    metrics={"effective_dpi": round(min_embedded_dpi, 1), "min_dpi": spec.min_dpi_halftone},
                )
            )

    # Check text spans clipped outside the PDF MediaBox
    text_dict = page.get_text("dict")
    clipped_spans: list[tuple[str, BBox]] = []
    eps = 1.5
    for block in text_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                txt = str(span.get("text") or "").strip()
                if not txt:
                    continue
                x0, y0, x1, y1 = span.get("bbox", (0, 0, 0, 0))
                if x0 < -eps or y0 < -eps or x1 > rect.width + eps or y1 > rect.height + eps:
                    clipped_spans.append(
                        (
                            txt,
                            BBox(
                                x0 / max(rect.width, 1e-6),
                                y0 / max(rect.height, 1e-6),
                                x1 / max(rect.width, 1e-6),
                                y1 / max(rect.height, 1e-6),
                            ).clamp(),
                        )
                    )

    if clipped_spans:
        sample_txt, sample_box = clipped_spans[0]
        findings.append(
            Finding(
                code="GEOM-EDGE-CLIPPING",
                gate="geometry",
                severity=Severity.ERROR,
                penalty=14,
                message=(
                    f"{len(clipped_spans)} text element(s) clipped outside PDF canvas boundary "
                    f"(e.g. '{sample_txt[:30]}')."
                ),
                fix_hint="Export with tight bounding box and padding (`bbox_inches='tight', pad_inches=0.05` or `constrained_layout=True`).",
                bbox=sample_box,
                metrics={"clipped_text_count": len(clipped_spans), "sample": sample_txt[:40]},
            )
        )
    elif rgb_preview is not None:
        clipped_edges = _detect_raster_edge_clipping(rgb_preview)
        if clipped_edges:
            side, box, pct = clipped_edges[0]
            findings.append(
                Finding(
                    code="GEOM-EDGE-CLIPPING",
                    gate="geometry",
                    severity=Severity.WARNING,
                    penalty=8,
                    message=f"Content touches {side} edge of canvas ({pct}% of border), risking clipped labels/curves.",
                    fix_hint="Add margin padding (`pad_inches=0.05` or `layout='constrained'`) before saving.",
                    bbox=box,
                    metrics={"edge": side, "border_contact_pct": pct},
                )
            )

    return findings, meta


def check_svg_geometry(
    svg_path: Path,
    spec: JournalSpec,
    layout: str,
) -> tuple[list[Finding], dict[str, Any]]:
    """Audit SVG physical dimensions and viewBox aspect."""
    findings: list[Finding] = []
    tree = ET.parse(svg_path)
    root = tree.getroot()
    width_mm = _parse_svg_length_mm(root.attrib.get("width"))
    height_mm = _parse_svg_length_mm(root.attrib.get("height"))
    viewbox_raw = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    if (width_mm is None or height_mm is None) and viewbox_raw:
        parts = [float(p) for p in re.split(r"[\s,]+", viewbox_raw.strip()) if p]
        if len(parts) == 4:
            width_mm = parts[2] * (25.4 / 96.0)
            height_mm = parts[3] * (25.4 / 96.0)

    target_w = spec.target_width_mm(layout)
    meta: dict[str, Any] = {
        "width_mm": round(width_mm, 2) if width_mm else None,
        "height_mm": round(height_mm, 2) if height_mm else None,
        "target_width_mm": round(target_w, 2),
        "viewBox": viewbox_raw or "",
    }
    if width_mm and target_w > 0:
        rel_diff_pct = abs(width_mm - target_w) / target_w * 100.0
        meta["scale_factor_to_column"] = round(min(1.0, target_w / width_mm), 3)
        if rel_diff_pct > spec.width_tolerance_pct:
            sev = Severity.ERROR if rel_diff_pct > 45.0 else Severity.WARNING
            pen = 12 if sev == Severity.ERROR else 6
            findings.append(
                Finding(
                    code="GEOM-WIDTH-MISMATCH",
                    gate="geometry",
                    severity=sev,
                    penalty=pen,
                    message=(
                        f"SVG physical width {width_mm:.1f} mm differs by {rel_diff_pct:.0f}% "
                        f"from {spec.name} {layout}-column target ({target_w:.1f} mm)."
                    ),
                    fix_hint=f"Set SVG width to {target_w:.1f} mm ({target_w * MM_TO_IN:.2f} in) before exporting.",
                    bbox=BBox(0.01, 0.01, 0.99, 0.99),
                    metrics={"width_mm": round(width_mm, 2), "target_width_mm": round(target_w, 2)},
                )
            )
    if height_mm and width_mm and target_w > 0:
        scaled_h = height_mm * min(1.0, target_w / width_mm)
        if scaled_h > spec.max_height_mm:
            findings.append(
                Finding(
                    code="GEOM-HEIGHT-EXCEEDED",
                    gate="geometry",
                    severity=Severity.ERROR,
                    penalty=10,
                    message=f"SVG scaled height {scaled_h:.1f} mm exceeds {spec.name} max height ({spec.max_height_mm:.1f} mm).",
                    fix_hint=f"Reduce figure height below {spec.max_height_mm:.0f} mm.",
                    metrics={"height_mm": round(scaled_h, 2), "max_height_mm": spec.max_height_mm},
                )
            )
    return findings, meta


def check_png_geometry(
    img: Image.Image,
    rgb: np.ndarray,
    spec: JournalSpec,
    layout: str,
) -> tuple[list[Finding], dict[str, Any]]:
    """Audit PNG resolution, effective DPI at journal column width, and edge clipping."""
    findings: list[Finding] = []
    px_w, px_h = img.size
    target_w_mm = spec.target_width_mm(layout)
    target_w_in = target_w_mm * MM_TO_IN
    effective_dpi = px_w / max(target_w_in, 1e-6)

    dpi_meta = img.info.get("dpi")
    declared_dpi: float | None = None
    if isinstance(dpi_meta, tuple) and len(dpi_meta) >= 1 and float(dpi_meta[0]) > 0:
        declared_dpi = float(dpi_meta[0])

    printed_w_mm = (px_w / declared_dpi) * 25.4 if declared_dpi else target_w_mm
    printed_h_mm = (px_h / declared_dpi) * 25.4 if declared_dpi else (px_h / max(effective_dpi, 1.0)) * 25.4

    meta: dict[str, Any] = {
        "pixel_width": px_w,
        "pixel_height": px_h,
        "declared_dpi": round(declared_dpi, 1) if declared_dpi else None,
        "effective_dpi_at_column": round(effective_dpi, 1),
        "width_mm": round(printed_w_mm, 2),
        "height_mm": round(printed_h_mm, 2),
        "target_width_mm": round(target_w_mm, 2),
    }

    if effective_dpi < spec.min_dpi_halftone:
        findings.append(
            Finding(
                code="GEOM-LOW-DPI",
                gate="geometry",
                severity=Severity.ERROR,
                penalty=24,
                message=(
                    f"Effective resolution at {spec.name} {layout}-column width ({target_w_mm:.1f} mm) is "
                    f"{effective_dpi:.0f} DPI ({px_w}x{px_h} px), below required {spec.min_dpi_halftone} DPI."
                ),
                fix_hint=(
                    f"Re-export at >= {spec.min_dpi_halftone} DPI (minimum width >= "
                    f"{int(round(target_w_in * spec.min_dpi_halftone))} px) or export vector PDF/SVG."
                ),
                bbox=BBox(0.02, 0.02, 0.98, 0.98),
                metrics={
                    "effective_dpi": round(effective_dpi, 1),
                    "required_dpi": spec.min_dpi_halftone,
                    "pixel_width": px_w,
                },
            )
        )
    elif declared_dpi is None:
        findings.append(
            Finding(
                code="GEOM-MISSING-DPI-META",
                gate="geometry",
                severity=Severity.WARNING,
                penalty=3,
                message="PNG file lacks embedded physical DPI header metadata (some journal portals reject headerless PNGs).",
                fix_hint=f"Save with explicit DPI metadata (`plt.savefig(..., dpi={spec.min_dpi_halftone})` or Pillow `dpi=({spec.min_dpi_halftone}, {spec.min_dpi_halftone})`).",
            )
        )

    scaled_h_mm = (px_h / max(px_w, 1)) * target_w_mm
    if scaled_h_mm > spec.max_height_mm:
        findings.append(
            Finding(
                code="GEOM-HEIGHT-EXCEEDED",
                gate="geometry",
                severity=Severity.ERROR,
                penalty=10,
                message=(
                    f"Aspect height at {target_w_mm:.1f} mm column width is {scaled_h_mm:.1f} mm "
                    f"(exceeds {spec.name} max depth {spec.max_height_mm:.1f} mm)."
                ),
                fix_hint=f"Reduce aspect height so printed depth stays below {spec.max_height_mm:.0f} mm.",
                metrics={"scaled_height_mm": round(scaled_h_mm, 1), "max_height_mm": spec.max_height_mm},
            )
        )

    clipped = _detect_raster_edge_clipping(rgb)
    if clipped:
        side, box, pct = clipped[0]
        findings.append(
            Finding(
                code="GEOM-EDGE-CLIPPING",
                gate="geometry",
                severity=Severity.ERROR if pct >= 5.0 else Severity.WARNING,
                penalty=12 if pct >= 5.0 else 7,
                message=f"Foreground pixels touch {side} border ({pct}% of edge), indicating clipped axis labels or curves.",
                fix_hint="Export with `bbox_inches='tight', pad_inches=0.05` (or increase outer margins in R/MATLAB).",
                bbox=box,
                metrics={"edge": side, "border_contact_pct": pct},
            )
        )

    return findings, meta
