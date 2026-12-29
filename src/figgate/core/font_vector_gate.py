"""Zero-execution typography, Type-3 font ban, and font-embedding gate for PDF and SVG."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pymupdf

from figgate.models import BBox, Finding, JournalSpec, Severity

PT_TO_MM = 25.4 / 72.0
_FONT_SIZE_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*(pt|px|mm|in|)?", re.IGNORECASE)
_STYLE_FONT_SIZE_RE = re.compile(r"font-size\s*:\s*([^;]+)", re.IGNORECASE)


def _svg_font_pt(raw: str | None) -> float | None:
    if not raw:
        return None
    m = _FONT_SIZE_RE.search(raw)
    if not m:
        return None
    val = float(m.group(1))
    unit = (m.group(2) or "px").lower()
    if unit == "pt":
        return val
    if unit == "mm":
        return val / PT_TO_MM
    if unit == "in":
        return val * 72.0
    # CSS px = 0.75 pt at 96 dpi
    return val * 0.75


def check_pdf_fonts(
    doc: pymupdf.Document,
    spec: JournalSpec,
    layout: str,
) -> tuple[list[Finding], dict[str, Any]]:
    """Audit PDF fonts for Type-3 bitmap fonts, unembedded fonts, and effective printed pt size."""
    findings: list[Finding] = []
    page = doc[0]
    rect = page.rect
    width_mm = float(rect.width) * PT_TO_MM
    target_w = spec.target_width_mm(layout)
    scale_to_target = min(1.0, target_w / width_mm) if width_mm > 0 else 1.0

    fonts = page.get_fonts(full=True)
    type3_fonts: list[str] = []
    unembedded_fonts: list[str] = []
    font_families: list[str] = []

    for f in fonts:
        xref = int(f[0])
        ext = str(f[1] or "").strip().lower()
        ftype = str(f[2] or "").strip()
        basefont = str(f[3] or f[4] or "").strip()
        if basefont:
            font_families.append(basefont)
        if ftype.lower() == "type3":
            type3_fonts.append(basefont or f"xref:{xref}")
            continue
        if spec.require_embedded_fonts:
            # PyMuPDF marks unembedded fonts with ext == "n/a" or empty font stream
            is_embedded = ext not in {"", "n/a"}
            if not is_embedded:
                try:
                    _, _, _, content = doc.extract_font(xref)
                    is_embedded = bool(content)
                except Exception:
                    is_embedded = False
            if not is_embedded:
                unembedded_fonts.append(basefont or f"xref:{xref}")

    if spec.ban_type3_fonts and type3_fonts:
        findings.append(
            Finding(
                code="FONT-TYPE3",
                gate="font_vector",
                severity=Severity.ERROR,
                penalty=25,
                message=(
                    f"Detected {len(type3_fonts)} Type-3 bitmap font(s) ({', '.join(type3_fonts[:3])}), "
                    f"which are strictly rejected by {spec.name} / IEEE PDF eXpress / arXiv."
                ),
                fix_hint=(
                    "Set TrueType (Type-42) embedding before exporting: "
                    "Matplotlib `plt.rcParams['pdf.fonttype'] = 42; plt.rcParams['ps.fonttype'] = 42` | "
                    "R `ggsave(..., device=cairo_pdf)`."
                ),
                metrics={"type3_fonts": type3_fonts[:10]},
            )
        )

    if spec.require_embedded_fonts and unembedded_fonts:
        findings.append(
            Finding(
                code="FONT-UNEMBEDDED",
                gate="font_vector",
                severity=Severity.ERROR,
                penalty=16,
                message=(
                    f"Detected {len(unembedded_fonts)} unembedded font(s) ({', '.join(unembedded_fonts[:3])}); "
                    "glyphs may substitute or shift on publisher print servers."
                ),
                fix_hint="Embed all fonts as TrueType/OpenType subsets (`pdf.fonttype = 42` or `cairo_pdf`).",
                metrics={"unembedded_fonts": unembedded_fonts[:10]},
            )
        )

    # Extract text spans and calculate true effective printed pt after scaling to target column width
    text_dict = page.get_text("dict")
    spans_info: list[tuple[float, float, str, BBox]] = []
    for block in text_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                txt = str(span.get("text") or "").strip()
                if not txt:
                    continue
                raw_pt = float(span.get("size") or 0.0)
                if raw_pt <= 0.1:
                    continue
                eff_pt = raw_pt * scale_to_target
                x0, y0, x1, y1 = span.get("bbox", (0, 0, 0, 0))
                box = BBox(
                    x0 / max(rect.width, 1e-6),
                    y0 / max(rect.height, 1e-6),
                    x1 / max(rect.width, 1e-6),
                    y1 / max(rect.height, 1e-6),
                ).clamp()
                spans_info.append((eff_pt, raw_pt, txt, box))

    meta: dict[str, Any] = {
        "font_count": len(fonts),
        "type3_font_count": len(type3_fonts),
        "unembedded_font_count": len(unembedded_fonts),
        "fonts": sorted(set(font_families))[:12],
        "text_span_count": len(spans_info),
    }

    if spans_info:
        spans_sorted = sorted(spans_info, key=lambda item: item[0])
        min_eff, min_raw, min_txt, min_box = spans_sorted[0]
        max_eff, max_raw, max_txt, max_box = spans_sorted[-1]
        meta["min_effective_font_pt"] = round(min_eff, 2)
        meta["min_raw_font_pt"] = round(min_raw, 2)
        meta["max_effective_font_pt"] = round(max_eff, 2)

        undersized = [s for s in spans_sorted if s[0] < spec.min_font_pt - 0.05]
        if undersized:
            gap = spec.min_font_pt - min_eff
            sev = Severity.ERROR if gap >= 0.8 or len(undersized) >= 3 else Severity.WARNING
            pen = 22 if gap >= 1.5 else (16 if sev == Severity.ERROR else 8)
            findings.append(
                Finding(
                    code="TYPO-SMALL-FONT",
                    gate="font_vector",
                    severity=sev,
                    penalty=pen,
                    message=(
                        f"Effective printed font size drops to {min_eff:.1f} pt "
                        f"(raw {min_raw:.1f} pt x {scale_to_target:.2f} column scale) on {len(undersized)} "
                        f"text span(s) such as '{min_txt[:24]}', below {spec.name} floor ({spec.min_font_pt:.1f} pt)."
                    ),
                    fix_hint=(
                        f"Increase font size so printed text stays >= {spec.min_font_pt:.1f} pt at "
                        f"{target_w:.1f} mm width (design directly at {target_w / 25.4:.2f} in wide with 7-9 pt fonts)."
                    ),
                    bbox=min_box,
                    metrics={
                        "min_effective_pt": round(min_eff, 2),
                        "min_raw_pt": round(min_raw, 2),
                        "required_min_pt": spec.min_font_pt,
                        "undersized_span_count": len(undersized),
                        "sample_text": min_txt[:32],
                    },
                )
            )

        if max_eff > spec.max_font_pt * 1.45:
            findings.append(
                Finding(
                    code="TYPO-OVERSIZED-FONT",
                    gate="font_vector",
                    severity=Severity.WARNING,
                    penalty=4,
                    message=(
                        f"Largest printed text ('{max_txt[:24]}') reaches {max_eff:.1f} pt "
                        f"(recommended upper range <= {spec.max_font_pt:.1f} pt for {spec.name})."
                    ),
                    fix_hint=f"Keep titles/labels harmonious within {spec.min_font_pt:.0f}-{spec.max_font_pt:.0f} pt.",
                    bbox=max_box,
                    metrics={"max_effective_pt": round(max_eff, 2), "recommended_max_pt": spec.max_font_pt},
                )
            )

    return findings, meta


def check_svg_fonts(
    svg_path: Path,
    spec: JournalSpec,
    layout: str,
    scale_to_target: float = 1.0,
) -> tuple[list[Finding], dict[str, Any]]:
    """Audit SVG `<text>` and `<tspan>` font sizes after column scaling."""
    findings: list[Finding] = []
    tree = ET.parse(svg_path)
    root = tree.getroot()

    sizes: list[tuple[float, str]] = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1].lower()
        if tag not in {"text", "tspan"}:
            continue
        txt = "".join(elem.itertext()).strip()
        if not txt:
            continue
        raw_size = elem.attrib.get("font-size")
        if not raw_size:
            style = elem.attrib.get("style") or ""
            m = _STYLE_FONT_SIZE_RE.search(style)
            if m:
                raw_size = m.group(1)
        pt = _svg_font_pt(raw_size)
        if pt is not None and pt > 0.1:
            sizes.append((pt * min(1.0, scale_to_target), txt))

    meta: dict[str, Any] = {"svg_text_count": len(sizes)}
    if sizes:
        sizes.sort(key=lambda item: item[0])
        min_eff, sample_txt = sizes[0]
        meta["min_effective_font_pt"] = round(min_eff, 2)
        undersized = [s for s in sizes if s[0] < spec.min_font_pt - 0.05]
        if undersized:
            gap = spec.min_font_pt - min_eff
            sev = Severity.ERROR if gap >= 0.8 or len(undersized) >= 3 else Severity.WARNING
            pen = 20 if gap >= 1.5 else (14 if sev == Severity.ERROR else 7)
            findings.append(
                Finding(
                    code="TYPO-SMALL-FONT",
                    gate="font_vector",
                    severity=sev,
                    penalty=pen,
                    message=(
                        f"SVG effective font size drops to {min_eff:.1f} pt on {len(undersized)} element(s) "
                        f"(e.g. '{sample_txt[:24]}'), below {spec.name} floor ({spec.min_font_pt:.1f} pt)."
                    ),
                    fix_hint=f"Increase SVG `font-size` so final printed size is >= {spec.min_font_pt:.1f} pt.",
                    metrics={
                        "min_effective_pt": round(min_eff, 2),
                        "required_min_pt": spec.min_font_pt,
                        "undersized_count": len(undersized),
                    },
                )
            )
    return findings, meta
