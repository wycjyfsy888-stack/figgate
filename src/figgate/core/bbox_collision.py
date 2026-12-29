"""Zero-execution bounding-box collision gate (text overlap, legend-over-curve, whitespace)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pymupdf

from figgate.models import BBox, Finding, Severity


def _is_chromatic_color(color: tuple[float, ...] | list[float] | None) -> bool:
    """Return True if an RGB stroke/fill tuple in [0, 1] is a plotted data color (not white/gray/black)."""
    if not color or len(color) < 3:
        return False
    r, g, b = float(color[0]), float(color[1]), float(color[2])
    c_max = max(r, g, b)
    c_min = min(r, g, b)
    return (c_max - c_min) >= 0.14


def _segment_intersects_bbox(
    p1: tuple[float, float], p2: tuple[float, float], box: BBox
) -> bool:
    """Fast axis-aligned hit test whether a curve segment passes through normalized BBox."""
    x0, y0 = p1
    x1, y1 = p2
    if max(x0, x1) < box.x0 or min(x0, x1) > box.x1:
        return False
    if max(y0, y1) < box.y0 or min(y0, y1) > box.y1:
        return False
    for k in range(17):
        t = k / 16.0
        px = x0 + t * (x1 - x0)
        py = y0 + t * (y1 - y0)
        if box.x0 <= px <= box.x1 and box.y0 <= py <= box.y1:
            return True
    return False


def check_pdf_collisions(doc: pymupdf.Document) -> tuple[list[Finding], dict[str, Any]]:
    """Detect text-on-text collisions and legend-box-over-data-curve overlaps in PDF vector figures."""
    findings: list[Finding] = []
    page = doc[0]
    rect = page.rect
    w = max(float(rect.width), 1e-6)
    h = max(float(rect.height), 1e-6)

    # 1. Collect normalized text spans with line/block provenance
    spans: list[dict[str, Any]] = []
    text_dict = page.get_text("dict")
    for b_idx, block in enumerate(text_dict.get("blocks", [])):
        if block.get("type") != 0:
            continue
        for l_idx, line in enumerate(block.get("lines", [])):
            for span in line.get("spans", []):
                txt = str(span.get("text") or "").strip()
                if not txt:
                    continue
                x0, y0, x1, y1 = span.get("bbox", (0, 0, 0, 0))
                box = BBox(x0 / w, y0 / h, x1 / w, y1 / h).clamp()
                if box.area < 1e-6:
                    continue
                spans.append(
                    {
                        "block": b_idx,
                        "line": l_idx,
                        "text": txt,
                        "size": float(span.get("size") or 0.0),
                        "bbox": box,
                    }
                )

    # Detect genuine text-on-text overlaps (skip same-line math superscripts/subscripts)
    text_collisions: list[tuple[float, str, str, BBox]] = []
    n = len(spans)
    for i in range(n):
        a = spans[i]
        ba: BBox = a["bbox"]
        for j in range(i + 1, n):
            b = spans[j]
            bb: BBox = b["bbox"]
            inter = ba.intersection_area(bb)
            if inter <= 0.0:
                continue
            min_area = min(ba.area, bb.area)
            overlap_ratio = inter / max(min_area, 1e-9)
            if overlap_ratio < 0.24:
                continue
            # Skip intentional math superscripts/subscripts or adjacent glyphs on the exact same line
            same_line = a["block"] == b["block"] and a["line"] == b["line"]
            if same_line:
                size_ratio = min(a["size"], b["size"]) / max(a["size"], b["size"], 1e-6)
                if size_ratio < 0.82 or overlap_ratio < 0.45:
                    continue
            union_box = BBox(
                min(ba.x0, bb.x0),
                min(ba.y0, bb.y0),
                max(ba.x1, bb.x1),
                max(ba.y1, bb.y1),
            ).clamp()
            text_collisions.append((overlap_ratio, a["text"], b["text"], union_box))

    if text_collisions:
        text_collisions.sort(key=lambda item: item[0], reverse=True)
        worst_ratio, t1, t2, worst_box = text_collisions[0]
        findings.append(
            Finding(
                code="LAYOUT-TEXT-OVERLAP",
                gate="bbox_collision",
                severity=Severity.ERROR,
                penalty=18,
                message=(
                    f"Detected {len(text_collisions)} overlapping text pair(s); worst overlap "
                    f"{worst_ratio * 100:.0f}% between '{t1[:20]}' and '{t2[:20]}'."
                ),
                fix_hint="Rotate or thin x-axis ticks, expand axis limits, or enable `constrained_layout=True`.",
                bbox=worst_box,
                metrics={
                    "collision_count": len(text_collisions),
                    "max_overlap_pct": round(worst_ratio * 100.0, 1),
                    "pair": [t1[:24], t2[:24]],
                },
            )
        )

    # 2. Detect legend box overlapping chromatic plotted curves
    drawings = page.get_drawings()
    candidate_legends: list[BBox] = []
    legend_drawing_indices: set[int] = set()
    data_segments: list[tuple[tuple[float, float], tuple[float, float]]] = []

    for d_idx, d in enumerate(drawings):
        d_rect = d.get("rect")
        if d_rect is None:
            continue
        d_box = BBox(d_rect.x0 / w, d_rect.y0 / h, d_rect.x1 / w, d_rect.y1 / h).clamp()
        fill = d.get("fill")

        # Identify candidate legend frame: white/light-filled box covering 0.4%..35% of figure
        if (
            fill is not None
            and len(fill) >= 3
            and min(fill[:3]) >= 0.85
            and 0.004 <= d_box.area <= 0.35
            and d_box.width <= 0.65
            and d_box.height <= 0.55
        ):
            # Must contain at least 2 distinct text spans inside the box
            inside_spans = [
                s
                for s in spans
                if d_box.intersection_area(s["bbox"]) / max(s["bbox"].area, 1e-9) >= 0.65
            ]
            if len(inside_spans) >= 2:
                candidate_legends.append(d_box)
                legend_drawing_indices.add(d_idx)

    for d_idx, d in enumerate(drawings):
        if d_idx in legend_drawing_indices:
            continue
        d_rect = d.get("rect")
        if d_rect is None:
            continue
        d_box = BBox(d_rect.x0 / w, d_rect.y0 / h, d_rect.x1 / w, d_rect.y1 / h).clamp()
        stroke = d.get("color")

        # Collect chromatic plotted data line segments (excluding tiny legend key swatches!)
        if _is_chromatic_color(stroke):
            if d_box.width < 0.085 and d_box.height < 0.025:
                continue
            for item in d.get("items") or []:
                op = item[0]
                if op == "l" and len(item) >= 3:
                    p1 = (float(item[1].x) / w, float(item[1].y) / h)
                    p2 = (float(item[2].x) / w, float(item[2].y) / h)
                    data_segments.append((p1, p2))
                elif op == "c" and len(item) >= 5:
                    p1 = (float(item[1].x) / w, float(item[1].y) / h)
                    p2 = (float(item[4].x) / w, float(item[4].y) / h)
                    data_segments.append((p1, p2))

    # Deduplicate overlapping legend frame detections
    legend_hits: list[tuple[int, float, BBox]] = []
    for lbox in candidate_legends:
        # Shrink slightly inward by 0.5% so merely touching axes border doesn't false-trigger
        inner = BBox(
            lbox.x0 + 0.005,
            lbox.y0 + 0.005,
            max(lbox.x0 + 0.006, lbox.x1 - 0.005),
            max(lbox.y0 + 0.006, lbox.y1 - 0.005),
        ).clamp()
        hit_count = sum(1 for p1, p2 in data_segments if _segment_intersects_bbox(p1, p2, inner))
        if hit_count >= 1:
            pct = min(100.0, (hit_count / max(len(data_segments), 1)) * 100.0)
            legend_hits.append((hit_count, pct, lbox))

    if legend_hits:
        legend_hits.sort(key=lambda item: item[0], reverse=True)
        hits, pct, best_lbox = legend_hits[0]
        findings.append(
            Finding(
                code="LAYOUT-LEGEND-OVERLAP",
                gate="bbox_collision",
                severity=Severity.ERROR,
                penalty=16,
                message=(
                    f"Legend box overlaps {hits} plotted data curve segment(s) "
                    f"(~{pct:.1f}% of series geometry obscured)."
                ),
                fix_hint="Move legend to empty region, place above axes (`bbox_to_anchor=(0.5, 1.02)`), or use direct curve labels.",
                bbox=best_lbox,
                metrics={"obscured_segments": hits, "estimated_curve_overlap_pct": round(pct, 1)},
            )
        )

    meta = {
        "text_collision_count": len(text_collisions),
        "legend_boxes_checked": len(candidate_legends),
        "data_segments_checked": len(data_segments),
        "legend_overlap_detected": bool(legend_hits),
    }
    return findings, meta


def check_raster_whitespace(rgb: np.ndarray) -> tuple[list[Finding], dict[str, Any]]:
    """Check excessive empty outer margin waste (> 40% unused canvas area)."""
    findings: list[Finding] = []
    h, w, _ = rgb.shape
    if h < 40 or w < 40:
        return findings, {}
    corners = np.array(
        [rgb[0, 0], rgb[0, w - 1], rgb[h - 1, 0], rgb[h - 1, w - 1]],
        dtype=np.float32,
    )
    bg = np.median(corners, axis=0)
    fg = np.linalg.norm(rgb.astype(np.float32) - bg[None, None, :], axis=2) > 22.0
    ys, xs = np.nonzero(fg)
    if len(xs) == 0:
        return findings, {"content_fill_ratio": 0.0}
    content_w = (int(xs.max()) - int(xs.min()) + 1) / w
    content_h = (int(ys.max()) - int(ys.min()) + 1) / h
    fill_ratio = content_w * content_h
    meta = {"content_fill_ratio": round(fill_ratio, 3)}
    if fill_ratio < 0.50:
        findings.append(
            Finding(
                code="LAYOUT-WHITESPACE-WASTE",
                gate="bbox_collision",
                severity=Severity.WARNING,
                penalty=5,
                message=(
                    f"Content occupies only {fill_ratio * 100:.0f}% of figure canvas "
                    "(excessive empty outer margins shrink readable plot area in print)."
                ),
                fix_hint="Trim excess whitespace with `bbox_inches='tight', pad_inches=0.04`.",
                bbox=BBox(
                    int(xs.min()) / w,
                    int(ys.min()) / h,
                    int(xs.max()) / w,
                    int(ys.max()) / h,
                ).clamp(),
                metrics={"content_fill_pct": round(fill_ratio * 100.0, 1)},
            )
        )
    return findings, meta
