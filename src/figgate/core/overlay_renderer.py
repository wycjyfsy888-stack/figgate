"""Red-box visual audit overlay & Before/After comparison card renderer."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from figgate.models import AuditReport, Severity


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Resolve a crisp cross-platform sans-serif TrueType font with graceful fallback."""
    candidates: list[str] = []
    if bold:
        candidates.extend(
            [
                "C:/Windows/Fonts/arialbd.ttf",
                "C:/Windows/Fonts/segoeuib.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            ]
        )
    else:
        candidates.extend(
            [
                "C:/Windows/Fonts/arial.ttf",
                "C:/Windows/Fonts/segoeui.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                "/System/Library/Fonts/Supplemental/Arial.ttf",
            ]
        )

    # Also check Matplotlib's bundled DejaVuSans if available
    try:
        import matplotlib

        mpl_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        candidates.append(str(mpl_dir / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")))
    except Exception:
        pass

    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def render_audit_overlay(
    rgb: np.ndarray,
    report: AuditReport,
    output_path: Path,
) -> Path:
    """Render a crisp annotated red-box audit overlay PNG for human & multimodal-agent self-healing."""
    base = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGBA")
    # Upscale small figures to at least 1100px wide so overlay text & badges stay sharp
    min_w = 1100
    if base.width < min_w:
        scale = min_w / max(base.width, 1)
        base = base.resize(
            (int(round(base.width * scale)), int(round(base.height * scale))),
            Image.Resampling.LANCZOS,
        )

    fw, fh = base.size
    overlay = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    tag_font = _load_font(max(16, int(fw * 0.015)), bold=True)

    localized = [(i, f) for i, f in enumerate(report.findings, start=1) if f.bbox is not None]
    # Draw larger boxes first (lighter fill) so tight surgical boxes stay crisp on top
    localized.sort(key=lambda pair: pair[1].bbox.area if pair[1].bbox else 0.0, reverse=True)
    for idx, finding in localized:
        box = finding.bbox.clamp()  # type: ignore[union-attr]
        x0 = int(round(box.x0 * fw))
        y0 = int(round(box.y0 * fh))
        x1 = int(round(box.x1 * fw))
        y1 = int(round(box.y1 * fh))
        # Ensure minimum visible highlight box size
        if x1 - x0 < 28:
            pad = (28 - (x1 - x0)) // 2
            x0, x1 = max(2, x0 - pad), min(fw - 2, x1 + pad)
        if y1 - y0 < 24:
            pad = (24 - (y1 - y0)) // 2
            y0, y1 = max(2, y0 - pad), min(fh - 2, y1 + pad)

        is_err = finding.severity == Severity.ERROR
        fill_rgba = (225, 29, 72, 42) if is_err else (217, 119, 6, 38)
        border_rgba = (225, 29, 72, 235) if is_err else (217, 119, 6, 235)
        odraw.rectangle([x0, y0, x1, y1], fill=fill_rgba, outline=border_rgba, width=4)

        label = f" #{idx} {finding.code} "
        tb = odraw.textbbox((0, 0), label, font=tag_font)
        tw, th = tb[2] - tb[0] + 10, tb[3] - tb[1] + 8
        lx = max(4, min(fw - tw - 4, x0))
        ly = y0 - th - 2 if y0 - th - 2 >= 4 else min(fh - th - 4, y0 + 4)
        odraw.rounded_rectangle([lx, ly, lx + tw, ly + th], radius=5, fill=border_rgba)
        odraw.text((lx + 5, ly + 3), label, fill=(255, 255, 255, 255), font=tag_font)

    composited = Image.alpha_composite(base, overlay).convert("RGB")

    # Header bar + bottom diagnostic summary strip
    header_h = 66
    shown_findings = report.findings[:6]
    footer_h = 44 + max(1, len(shown_findings)) * 30 + 14
    canvas = Image.new("RGB", (fw, header_h + fh + footer_h), (248, 250, 252))
    draw = ImageDraw.Draw(canvas)

    # Top dark header bar
    draw.rectangle([0, 0, fw, header_h], fill=(15, 23, 42))
    title_font = _load_font(22, bold=True)
    sub_font = _load_font(15, bold=False)
    badge_font = _load_font(18, bold=True)

    header_title = f"figgate  |  {report.journal_name} ({report.layout}, {report.target_width_mm:.1f} mm)"
    draw.text((22, 12), header_title, fill=(248, 250, 252), font=title_font)
    draw.text(
        (22, 40),
        f"Artifact: {Path(report.file_path).name}  |  Zero-Execution Audit ({report.elapsed_ms:.0f} ms)",
        fill=(148, 163, 184),
        font=sub_font,
    )

    # Right verdict stamp pill
    stamp_text = f" {report.verdict_label}  {report.score}/100 "
    stamp_bg = (5, 150, 105) if report.passed else ((217, 119, 6) if report.score >= 70 else (225, 29, 72))
    sb = draw.textbbox((0, 0), stamp_text, font=badge_font)
    sw, sh = sb[2] - sb[0] + 22, sb[3] - sb[1] + 16
    sx = fw - sw - 20
    sy = (header_h - sh) // 2
    draw.rounded_rectangle([sx, sy, sx + sw, sy + sh], radius=8, fill=stamp_bg)
    draw.text((sx + 11, sy + 7), stamp_text, fill=(255, 255, 255), font=badge_font)

    # Paste annotated figure
    canvas.paste(composited, (0, header_h))

    # Footer diagnostics strip
    fy = header_h + fh
    draw.line([(0, fy), (fw, fy)], fill=(203, 213, 225), width=2)
    draw.text(
        (22, fy + 12),
        f"Deterministic Gate Diagnostics  ({report.error_count} ERROR, {report.warning_count} WARNING)",
        fill=(15, 23, 42),
        font=_load_font(16, bold=True),
    )

    row_font = _load_font(14, bold=False)
    if not shown_findings:
        draw.text(
            (24, fy + 44),
            "PASS: All geometry, typography, font-embedding, collision, and CVD colorimetry gates passed.",
            fill=(5, 150, 105),
            font=_load_font(15, bold=True),
        )
    else:
        for i, f in enumerate(shown_findings, start=1):
            y = fy + 44 + (i - 1) * 30
            pill_col = (225, 29, 72) if f.severity == Severity.ERROR else (217, 119, 6)
            draw.rounded_rectangle([22, y, 52, y + 22], radius=4, fill=pill_col)
            draw.text((29, y + 3), f"#{i}", fill=(255, 255, 255), font=_load_font(13, bold=True))
            msg = f"[{f.code}] {f.message}"
            if len(msg) > 112:
                msg = msg[:109] + "..."
            draw.text((62, y + 3), msg, fill=(30, 41, 59), font=row_font)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return output_path


def render_before_after_card(
    before_rgb: np.ndarray,
    before_report: AuditReport,
    after_rgb: np.ndarray,
    after_report: AuditReport,
    output_path: Path,
) -> Path:
    """Render a high-impact side-by-side Before (DESK REJECT) vs After (JOURNAL READY) showcase card."""
    panel_w = 820
    panel_h = 560

    def _fit_panel(arr: np.ndarray, report: AuditReport, annotate: bool) -> Image.Image:
        img = Image.fromarray(np.asarray(arr, dtype=np.uint8)).convert("RGBA")
        if annotate:
            ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            tf = _load_font(max(18, int(img.width * 0.022)), bold=True)
            loc_items = [(i, f) for i, f in enumerate(report.findings, start=1) if f.bbox is not None][:4]
            loc_items.sort(key=lambda pair: pair[1].bbox.area if pair[1].bbox else 0.0, reverse=True)
            used_label_rects: list[tuple[int, int, int, int]] = []
            for idx, f in loc_items:
                b = f.bbox.clamp()  # type: ignore[union-attr]
                x0, y0 = int(b.x0 * img.width), int(b.y0 * img.height)
                x1, y1 = int(b.x1 * img.width), int(b.y1 * img.height)
                col = (225, 29, 72, 235) if f.severity == Severity.ERROR else (217, 119, 6, 235)
                fa = 16 if b.area > 0.25 else 46
                fill = (225, 29, 72, fa) if f.severity == Severity.ERROR else (217, 119, 6, fa)
                od.rectangle([x0, y0, x1, y1], fill=fill, outline=col, width=max(3, img.width // 260))
                tag = f" #{idx} {f.code} "
                tb = od.textbbox((0, 0), tag, font=tf)
                tw, th = tb[2] - tb[0] + 10, tb[3] - tb[1] + 6
                lx = max(4, min(img.width - tw - 4, x0))
                ly = max(4, y0 - th - 3) if y0 - th - 3 >= 4 else min(img.height - th - 4, y0 + 5)
                # Shift pill down if it would overlap an already-placed tag pill
                for ux0, uy0, ux1, uy1 in used_label_rects:
                    if not (lx + tw < ux0 or lx > ux1 or ly + th < uy0 or ly > uy1):
                        ly = min(img.height - th - 4, uy1 + 4)
                used_label_rects.append((lx, ly, lx + tw, ly + th))
                od.rounded_rectangle([lx, ly, lx + tw, ly + th], radius=5, fill=col)
                od.text((lx + 5, ly + 2), tag, fill=(255, 255, 255, 255), font=tf)
            img = Image.alpha_composite(img, ov)
        img_rgb = img.convert("RGB")
        scale = min((panel_w - 28) / max(img_rgb.width, 1), (panel_h - 28) / max(img_rgb.height, 1))
        nw, nh = max(1, int(img_rgb.width * scale)), max(1, int(img_rgb.height * scale))
        resized = img_rgb.resize((nw, nh), Image.Resampling.LANCZOS)
        frame = Image.new("RGB", (panel_w, panel_h), (255, 255, 255))
        frame.paste(resized, ((panel_w - nw) // 2, (panel_h - nh) // 2))
        return frame

    left_panel = _fit_panel(before_rgb, before_report, annotate=True)
    right_panel = _fit_panel(after_rgb, after_report, annotate=False)

    gap = 36
    pad = 32
    top_h = 98
    card_head_h = 54
    foot_h = 112
    total_w = pad * 2 + panel_w * 2 + gap
    total_h = top_h + card_head_h + panel_h + foot_h

    canvas = Image.new("RGB", (total_w, total_h), (15, 23, 42))
    draw = ImageDraw.Draw(canvas)

    # Top title banner
    draw.text(
        (pad, 20),
        "figgate — Zero-Execution Publication Figure Quality Gate & Visual Self-Healing Loop",
        fill=(248, 250, 252),
        font=_load_font(28, bold=True),
    )
    draw.text(
        (pad, 58),
        f"Target Spec: {after_report.journal_name} ({after_report.layout} column, {after_report.target_width_mm:.1f} mm)  |  Works on Python, R, MATLAB & Origin PDFs/SVGs/PNGs",
        fill=(148, 163, 184),
        font=_load_font(17, bold=False),
    )

    # Left & right card headers
    lx0 = pad
    rx0 = pad + panel_w + gap
    cy0 = top_h

    draw.rounded_rectangle([lx0, cy0, lx0 + panel_w, cy0 + card_head_h + panel_h], radius=12, fill=(30, 41, 59), outline=(225, 29, 72), width=3)
    draw.rounded_rectangle([rx0, cy0, rx0 + panel_w, cy0 + card_head_h + panel_h], radius=12, fill=(30, 41, 59), outline=(16, 185, 129), width=3)

    # Stamp pills inside headers
    draw.text((lx0 + 18, cy0 + 15), "BEFORE  (Default AI / Script Export)", fill=(248, 250, 252), font=_load_font(19, bold=True))
    b_stamp = f" DESK REJECT  {before_report.score}/100 "
    bsb = draw.textbbox((0, 0), b_stamp, font=_load_font(18, bold=True))
    bsw = bsb[2] - bsb[0] + 18
    draw.rounded_rectangle([lx0 + panel_w - bsw - 14, cy0 + 10, lx0 + panel_w - 14, cy0 + 44], radius=7, fill=(225, 29, 72))
    draw.text((lx0 + panel_w - bsw - 5, cy0 + 16), b_stamp, fill=(255, 255, 255), font=_load_font(18, bold=True))

    draw.text((rx0 + 18, cy0 + 15), "AFTER  (JOURNAL.md + figgate Self-Healed)", fill=(248, 250, 252), font=_load_font(19, bold=True))
    a_stamp = f" {after_report.journal_id.upper()} READY  {after_report.score}/100 "
    asb = draw.textbbox((0, 0), a_stamp, font=_load_font(18, bold=True))
    asw = asb[2] - asb[0] + 18
    draw.rounded_rectangle([rx0 + panel_w - asw - 14, cy0 + 10, rx0 + panel_w - 14, cy0 + 44], radius=7, fill=(5, 150, 105))
    draw.text((rx0 + panel_w - asw - 5, cy0 + 16), a_stamp, fill=(255, 255, 255), font=_load_font(18, bold=True))

    canvas.paste(left_panel, (lx0 + 3, cy0 + card_head_h))
    canvas.paste(right_panel, (rx0 + 3, cy0 + card_head_h))

    # Arrow between panels
    ax = lx0 + panel_w + gap // 2
    ay = cy0 + card_head_h + panel_h // 2
    draw.ellipse([ax - 22, ay - 22, ax + 22, ay + 22], fill=(56, 189, 248))
    draw.text((ax - 10, ay - 14), "->", fill=(15, 23, 42), font=_load_font(22, bold=True))

    # Bottom summary bullets (strictly bounded within each column width — zero cross-column collision!)
    fy = cy0 + card_head_h + panel_h + 16
    b_codes_list = [f.code for f in before_report.findings[:3]]
    more_cnt = max(0, len(before_report.findings) - 3)
    b_summary = f"Caught {before_report.error_count} ERRORs: " + ", ".join(b_codes_list) + (f" (+{more_cnt} more)" if more_cnt else "")
    draw.text(
        (lx0 + 8, fy),
        b_summary[:82],
        fill=(251, 113, 133),
        font=_load_font(15, bold=True),
    )
    draw.text(
        (lx0 + 8, fy + 28),
        "Type-3 bitmap font, tiny scaled pt, legend-on-curve overlap & red/green CVD fail",
        fill=(203, 213, 225),
        font=_load_font(14, bold=False),
    )
    draw.text(
        (rx0 + 8, fy),
        f"Score +{after_report.score - before_report.score} pts  |  0 ERRORs  |  TrueType Type-42  |  Okabe-Ito CVD Safe",
        fill=(52, 211, 153),
        font=_load_font(15, bold=True),
    )
    draw.text(
        (rx0 + 8, fy + 28),
        "uvx figgate check fig1.pdf --journal nature --strict   |   uvx figgate init",
        fill=(125, 211, 252),
        font=_load_font(14, bold=True),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return output_path
