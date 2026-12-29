"""Deterministic colorblind (Machado 2009) & CIEDE2000 ΔE2000 accessibility gate.

Zero approximations: implements exact sRGB -> Linear RGB -> Machado (2009) severity=1.0
CVD matrices (Deuteranopia, Protanopia, Tritanopia) -> CIE XYZ (D65) -> CIE L*a*b* ->
Sharma, Wu & Dalal (2005) CIEDE2000 perceptual color difference in pure NumPy.
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np

from figgate.models import BBox, Finding, JournalSpec, Severity

# Machado, Oliveira & Fernandes (2009) CVD simulation matrices (severity = 1.0, linear RGB)
CVD_MATRICES: dict[str, np.ndarray] = {
    "Deuteranopia": np.array(
        [
            [0.367322, 0.860646, -0.227968],
            [0.280085, 0.672501, 0.047413],
            [-0.011820, 0.042940, 0.968881],
        ],
        dtype=np.float64,
    ),
    "Protanopia": np.array(
        [
            [0.152286, 1.052583, -0.204868],
            [0.114503, 0.786281, 0.099216],
            [-0.003882, -0.048116, 1.051998],
        ],
        dtype=np.float64,
    ),
    "Tritanopia": np.array(
        [
            [1.255528, -0.076749, -0.178779],
            [-0.078411, 0.930809, 0.147602],
            [0.004733, 0.691367, 0.303900],
        ],
        dtype=np.float64,
    ),
}

# sRGB (linear) -> CIE XYZ (D65)
_RGB_TO_XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ],
    dtype=np.float64,
)
_D65_WHITE = np.array([0.95047, 1.00000, 1.08883], dtype=np.float64)
_HEX_RE = re.compile(r"#([0-9a-fA-F]{6})\b")


def srgb_to_linear(rgb01: np.ndarray) -> np.ndarray:
    arr = np.clip(np.asarray(rgb01, dtype=np.float64), 0.0, 1.0)
    return np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(lin: np.ndarray) -> np.ndarray:
    arr = np.clip(np.asarray(lin, dtype=np.float64), 0.0, 1.0)
    return np.where(arr <= 0.0031308, arr * 12.92, 1.055 * (arr ** (1.0 / 2.4)) - 0.055)


def simulate_cvd_srgb(rgb_uint8: np.ndarray, condition: str) -> np.ndarray:
    """Simulate CVD perception on sRGB colors in [0, 255] using Machado (2009)."""
    mat = CVD_MATRICES[condition]
    lin = srgb_to_linear(np.asarray(rgb_uint8, dtype=np.float64) / 255.0)
    sim_lin = np.clip(lin @ mat.T, 0.0, 1.0)
    return np.clip(linear_to_srgb(sim_lin) * 255.0, 0.0, 255.0)


def srgb_to_lab(rgb_uint8: np.ndarray) -> np.ndarray:
    """Convert sRGB [0, 255] array (..., 3) to CIE L*a*b* (D65)."""
    lin = srgb_to_linear(np.asarray(rgb_uint8, dtype=np.float64) / 255.0)
    xyz = lin @ _RGB_TO_XYZ.T
    scaled = xyz / _D65_WHITE
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    f = np.where(scaled > eps, np.cbrt(np.maximum(scaled, 0.0)), (kappa * scaled + 16.0) / 116.0)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def ciede2000(lab1: np.ndarray, lab2: np.ndarray) -> float:
    """Compute exact CIEDE2000 ΔE2000 between two CIE L*a*b* colors."""
    L1, a1, b1 = float(lab1[0]), float(lab1[1]), float(lab1[2])
    L2, a2, b2 = float(lab2[0]), float(lab2[1]), float(lab2[2])

    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    C_bar = 0.5 * (C1 + C2)
    C_bar7 = C_bar**7
    G = 0.5 * (1.0 - math.sqrt(C_bar7 / (C_bar7 + 25.0**7)))

    a1_p = (1.0 + G) * a1
    a2_p = (1.0 + G) * a2
    C1_p = math.hypot(a1_p, b1)
    C2_p = math.hypot(a2_p, b2)

    h1_p = 0.0 if C1_p == 0.0 else (math.degrees(math.atan2(b1, a1_p)) % 360.0)
    h2_p = 0.0 if C2_p == 0.0 else (math.degrees(math.atan2(b2, a2_p)) % 360.0)

    dL_p = L2 - L1
    dC_p = C2_p - C1_p

    if C1_p * C2_p == 0.0:
        dh_p = 0.0
    else:
        diff_h = h2_p - h1_p
        if abs(diff_h) <= 180.0:
            dh_p = diff_h
        elif diff_h > 180.0:
            dh_p = diff_h - 360.0
        else:
            dh_p = diff_h + 360.0

    dH_p = 2.0 * math.sqrt(C1_p * C2_p) * math.sin(math.radians(dh_p / 2.0))

    L_bar_p = 0.5 * (L1 + L2)
    C_bar_p = 0.5 * (C1_p + C2_p)
    if C1_p * C2_p == 0.0:
        h_bar_p = h1_p + h2_p
    elif abs(h1_p - h2_p) <= 180.0:
        h_bar_p = 0.5 * (h1_p + h2_p)
    elif h1_p + h2_p < 360.0:
        h_bar_p = 0.5 * (h1_p + h2_p + 360.0)
    else:
        h_bar_p = 0.5 * (h1_p + h2_p - 360.0)

    T = (
        1.0
        - 0.17 * math.cos(math.radians(h_bar_p - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * h_bar_p))
        + 0.32 * math.cos(math.radians(3.0 * h_bar_p + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * h_bar_p - 63.0))
    )
    d_theta = 30.0 * math.exp(-(((h_bar_p - 275.0) / 25.0) ** 2))
    C_bar_p7 = C_bar_p**7
    R_C = 2.0 * math.sqrt(C_bar_p7 / (C_bar_p7 + 25.0**7))
    L_term = (L_bar_p - 50.0) ** 2
    S_L = 1.0 + (0.015 * L_term) / math.sqrt(20.0 + L_term)
    S_C = 1.0 + 0.045 * C_bar_p
    S_H = 1.0 + 0.015 * C_bar_p * T
    R_T = -math.sin(math.radians(2.0 * d_theta)) * R_C

    term_L = dL_p / S_L
    term_C = dC_p / S_C
    term_H = dH_p / S_H
    val = term_L**2 + term_C**2 + term_H**2 + R_T * term_C * term_H
    return math.sqrt(max(0.0, val))


def rgb_to_hex(rgb: np.ndarray) -> str:
    r, g, b = int(round(float(rgb[0]))), int(round(float(rgb[1]))), int(round(float(rgb[2])))
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"


def _extract_dominant_chromatic_palette(
    rgb: np.ndarray,
    max_colors: int = 8,
) -> tuple[list[np.ndarray], bool]:
    """Extract dominant chromatic foreground series colors & detect rainbow/jet colormaps."""
    # Downsample to <= 360px on long side for fast deterministic clustering (<20ms)
    h, w, _ = rgb.shape
    stride = max(1, max(h, w) // 360)
    sample = rgb[::stride, ::stride, :].reshape(-1, 3).astype(np.float64)

    # Filter chromatic pixels: exclude white/light tints, black/dark gray, and low-saturation grays
    c_max = sample.max(axis=1)
    c_min = sample.min(axis=1)
    delta = c_max - c_min
    sat = np.where(c_max > 1.0, delta / np.maximum(c_max, 1.0), 0.0)
    mask = (delta >= 28.0) & (sat >= 0.22) & (c_max >= 45.0) & (c_min <= 225.0)
    chroma_px = sample[mask]
    if len(chroma_px) < 12:
        return [], False

    # Quantize to 16-level bins per channel (4096 bins) to suppress anti-aliasing fringe noise
    q = (chroma_px // 16).astype(np.int32)
    keys = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    uniq_keys, counts = np.unique(keys, return_counts=True)
    order = np.argsort(counts)[::-1]

    min_count = max(6, int(len(chroma_px) * 0.015))
    palette: list[np.ndarray] = []
    palette_labs: list[np.ndarray] = []

    for idx in order:
        cnt = int(counts[idx])
        if cnt < min_count:
            break
        k = int(uniq_keys[idx])
        bin_mask = keys == k
        centroid = chroma_px[bin_mask].mean(axis=0)
        lab = srgb_to_lab(centroid)
        # Merge near-identical shades (anti-aliased variants of the same series)
        if any(ciede2000(lab, prev_lab) < 16.0 for prev_lab in palette_labs):
            continue
        palette.append(centroid)
        palette_labs.append(lab)
        if len(palette) >= max_colors:
            break

    # Rainbow / Jet colormap detector: check simultaneous high-saturation hues across 5 spectral bands
    # Hue in degrees [0, 360)
    r = chroma_px[:, 0] / 255.0
    g = chroma_px[:, 1] / 255.0
    b = chroma_px[:, 2] / 255.0
    mx = chroma_px.max(axis=1) / 255.0
    mn = chroma_px.min(axis=1) / 255.0
    df = np.maximum(mx - mn, 1e-6)
    hue = np.zeros(len(chroma_px), dtype=np.float64)
    is_r = mx == r
    is_g = (mx == g) & (~is_r)
    is_b = (~is_r) & (~is_g)
    hue[is_r] = (60.0 * ((g[is_r] - b[is_r]) / df[is_r])) % 360.0
    hue[is_g] = 60.0 * ((b[is_g] - r[is_g]) / df[is_g]) + 120.0
    hue[is_b] = 60.0 * ((r[is_b] - g[is_b]) / df[is_b]) + 240.0

    vivid = (sat[mask] >= 0.65) & (mx >= 0.45)
    vivid_hues = hue[vivid]
    rainbow_detected = False
    if len(vivid_hues) >= 60:
        bands = [
            ((vivid_hues <= 25.0) | (vivid_hues >= 340.0)),  # Red
            ((vivid_hues >= 42.0) & (vivid_hues <= 72.0)),   # Yellow
            ((vivid_hues >= 95.0) & (vivid_hues <= 145.0)),  # Green
            ((vivid_hues >= 165.0) & (vivid_hues <= 205.0)), # Cyan
            ((vivid_hues >= 220.0) & (vivid_hues <= 260.0)), # Blue
        ]
        hit_bands = sum(1 for bm in bands if float(np.mean(bm)) >= 0.04)
        rainbow_detected = hit_bands >= 4

    return palette, rainbow_detected


def _locate_color_pair_bbox(rgb: np.ndarray, c1: np.ndarray, c2: np.ndarray) -> BBox | None:
    """Locate normalized bounding box covering pixels belonging to a colliding color pair."""
    h, w, _ = rgb.shape
    stride = max(1, max(h, w) // 300)
    sub = rgb[::stride, ::stride, :].astype(np.float64)
    sh, sw, _ = sub.shape
    d1 = np.linalg.norm(sub - c1[None, None, :], axis=2) < 42.0
    d2 = np.linalg.norm(sub - c2[None, None, :], axis=2) < 42.0
    both = d1 | d2
    ys, xs = np.nonzero(both)
    if len(xs) < 4:
        return None
    return BBox(
        max(0.0, int(xs.min()) / max(sw, 1) - 0.02),
        max(0.0, int(ys.min()) / max(sh, 1) - 0.02),
        min(1.0, int(xs.max()) / max(sw, 1) + 0.02),
        min(1.0, int(ys.max()) / max(sh, 1) + 0.02),
    ).clamp()


def audit_palette_colors(
    palette: list[np.ndarray],
    spec: JournalSpec,
    *,
    rainbow_detected: bool = False,
    rgb_for_bbox: np.ndarray | None = None,
) -> tuple[list[Finding], dict[str, Any]]:
    """Evaluate a list of distinct RGB [0, 255] series colors against CVD & grayscale standards."""
    findings: list[Finding] = []
    meta: dict[str, Any] = {
        "dominant_series_colors": [rgb_to_hex(c) for c in palette],
        "rainbow_colormap_detected": rainbow_detected,
    }

    if rainbow_detected:
        findings.append(
            Finding(
                code="CVD-RAINBOW-CMAP",
                gate="cvd_color",
                severity=Severity.WARNING,
                penalty=10,
                message="Detected rainbow/jet-like multi-hue spectrum, which creates artificial perceptual boundaries and fails under CVD.",
                fix_hint="Replace `jet`/`rainbow` with perceptually uniform `viridis`, `cividis`, or `magma`.",
                bbox=BBox(0.08, 0.08, 0.92, 0.92),
            )
        )

    if len(palette) < 2:
        return findings, meta

    arr = np.array(palette, dtype=np.float64)
    orig_labs = srgb_to_lab(arr)
    sim_labs = {
        cond: srgb_to_lab(simulate_cvd_srgb(arr, cond))
        for cond in ("Deuteranopia", "Protanopia", "Tritanopia")
    }

    worst_rg: tuple[float, str, int, int, float] | None = None
    worst_gray: tuple[float, int, int] | None = None

    for i in range(len(palette)):
        for j in range(i + 1, len(palette)):
            orig_de = ciede2000(orig_labs[i], orig_labs[j])
            # Only audit pairs that are genuinely distinct categorical series in normal vision
            if orig_de < 22.0:
                continue
            for cond in ("Deuteranopia", "Protanopia"):
                sim_de = ciede2000(sim_labs[cond][i], sim_labs[cond][j])
                if worst_rg is None or sim_de < worst_rg[0]:
                    worst_rg = (sim_de, cond, i, j, orig_de)
            dl = abs(float(orig_labs[i][0]) - float(orig_labs[j][0]))
            if worst_gray is None or dl < worst_gray[0]:
                worst_gray = (dl, i, j)

    if worst_rg is not None:
        min_de, cond, i, j, orig_de = worst_rg
        hex_i, hex_j = rgb_to_hex(palette[i]), rgb_to_hex(palette[j])
        meta["min_cvd_delta_e2000"] = round(min_de, 2)
        meta["worst_cvd_condition"] = cond
        meta["worst_cvd_pair"] = [hex_i, hex_j]

        if min_de < spec.min_cvd_delta_e2000 and (min_de / max(orig_de, 1e-6)) < 0.42:
            box = _locate_color_pair_bbox(rgb_for_bbox, palette[i], palette[j]) if rgb_for_bbox is not None else None
            sev = Severity.ERROR if min_de < spec.min_cvd_delta_e2000 * 0.85 else Severity.WARNING
            pen = 18 if sev == Severity.ERROR else 10
            findings.append(
                Finding(
                    code="CVD-COLOR-COLLISION",
                    gate="cvd_color",
                    severity=sev,
                    penalty=pen,
                    message=(
                        f"Series colors {hex_i} and {hex_j} collapse to ΔE2000 = {min_de:.1f} under {cond} "
                        f"simulation (normal ΔE2000 = {orig_de:.1f}; required >= {spec.min_cvd_delta_e2000:.1f})."
                    ),
                    fix_hint=(
                        "Switch to Okabe-Ito colorblind-safe palette (`#0072B2`, `#E69F00`, `#009E73`, `#CC79A7`, `#D55E00`) "
                        "and pair distinct line styles/markers."
                    ),
                    bbox=box,
                    metrics={
                        "condition": cond,
                        "pair": [hex_i, hex_j],
                        "simulated_delta_e2000": round(min_de, 2),
                        "normal_delta_e2000": round(orig_de, 2),
                        "required_min_delta_e2000": spec.min_cvd_delta_e2000,
                    },
                )
            )

    if worst_gray is not None:
        min_dl, gi, gj = worst_gray
        meta["min_grayscale_delta_l"] = round(min_dl, 2)
        # Only warn on grayscale luminance collision if palette is small categorical (<= 5 colors)
        # and luminance difference is very tight (< 4.5 L* units)
        if len(palette) <= 5 and min_dl < min(4.5, spec.min_grayscale_delta_l):
            findings.append(
                Finding(
                    code="CVD-GRAYSCALE-LOW-CONTRAST",
                    gate="cvd_color",
                    severity=Severity.WARNING,
                    penalty=5,
                    message=(
                        f"Series colors {rgb_to_hex(palette[gi])} and {rgb_to_hex(palette[gj])} share nearly "
                        f"identical grayscale luminance (ΔL* = {min_dl:.1f}), risking confusion in B&W print."
                    ),
                    fix_hint="Vary lightness across series or add distinct dash patterns / marker shapes.",
                    metrics={"min_delta_l": round(min_dl, 2), "pair": [rgb_to_hex(palette[gi]), rgb_to_hex(palette[gj])]},
                )
            )

    return findings, meta


def check_raster_cvd(rgb: np.ndarray, spec: JournalSpec) -> tuple[list[Finding], dict[str, Any]]:
    """Run Machado (2009) CVD & CIEDE2000 audit on a rendered RGB figure array."""
    palette, rainbow = _extract_dominant_chromatic_palette(rgb)
    return audit_palette_colors(palette, spec, rainbow_detected=rainbow, rgb_for_bbox=rgb)


def check_svg_cvd(svg_path: Path, spec: JournalSpec) -> tuple[list[Finding], dict[str, Any]]:
    """Extract hex fill/stroke colors directly from SVG XML and run Machado (2009) CVD audit."""
    tree = ET.parse(svg_path)
    root = tree.getroot()
    raw_colors: list[np.ndarray] = []
    seen_hex: set[str] = set()

    for elem in root.iter():
        blob = " ".join(
            str(elem.attrib.get(k) or "")
            for k in ("stroke", "fill", "style")
        )
        for m in _HEX_RE.finditer(blob):
            hx = m.group(1).lower()
            if hx in seen_hex:
                continue
            r = int(hx[0:2], 16)
            g = int(hx[2:4], 16)
            b = int(hx[4:6], 16)
            c_max, c_min = max(r, g, b), min(r, g, b)
            if c_max - c_min < 28 or c_max < 45 or c_min > 225:
                continue
            seen_hex.add(hx)
            raw_colors.append(np.array([r, g, b], dtype=np.float64))

    # Deduplicate perceptually close shades
    palette: list[np.ndarray] = []
    labs: list[np.ndarray] = []
    for c in raw_colors:
        lab = srgb_to_lab(c)
        if any(ciede2000(lab, pl) < 16.0 for pl in labs):
            continue
        palette.append(c)
        labs.append(lab)
        if len(palette) >= 8:
            break
    return audit_palette_colors(palette, spec, rainbow_detected=False)
