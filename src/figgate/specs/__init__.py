"""Journal specification registry and JOURNAL.md generator."""

from __future__ import annotations

from importlib import resources
from typing import Any

import yaml

from figgate.models import JournalSpec

_ALIAS_MAP: dict[str, str] = {
    "nature_single": "nature",
    "nature_double": "nature",
    "science_single": "science",
    "science_double": "science",
    "ieee_single": "ieee",
    "ieee_double": "ieee",
    "icml": "neurips",
    "iclr": "neurips",
    "ml": "neurips",
    "cell_press": "cell",
}


def _parse_spec(raw: dict[str, Any]) -> JournalSpec:
    return JournalSpec(
        id=str(raw["id"]).strip().lower(),
        name=str(raw["name"]).strip(),
        publisher=str(raw["publisher"]).strip(),
        single_column_mm=float(raw["single_column_mm"]),
        double_column_mm=float(raw["double_column_mm"]),
        max_height_mm=float(raw["max_height_mm"]),
        min_font_pt=float(raw["min_font_pt"]),
        max_font_pt=float(raw["max_font_pt"]),
        recommended_fonts=tuple(str(x) for x in raw.get("recommended_fonts") or ()),
        panel_label_style=str(raw["panel_label_style"]),
        min_dpi_lineart=int(raw["min_dpi_lineart"]),
        min_dpi_halftone=int(raw["min_dpi_halftone"]),
        min_line_width_pt=float(raw["min_line_width_pt"]),
        ban_type3_fonts=bool(raw.get("ban_type3_fonts", True)),
        require_embedded_fonts=bool(raw.get("require_embedded_fonts", True)),
        min_cvd_delta_e2000=float(raw.get("min_cvd_delta_e2000", 12.0)),
        min_grayscale_delta_l=float(raw.get("min_grayscale_delta_l", 10.0)),
        width_tolerance_pct=float(raw.get("width_tolerance_pct", 15.0)),
        preferred_formats=tuple(str(x) for x in raw.get("preferred_formats") or ()),
        official_guideline_url=str(raw.get("official_guideline_url") or ""),
        notes=tuple(str(x) for x in raw.get("notes") or ()),
    )


def _load_all_specs() -> dict[str, JournalSpec]:
    specs: dict[str, JournalSpec] = {}
    pkg = resources.files("figgate.specs")
    for entry in sorted(pkg.iterdir(), key=lambda p: p.name):
        if entry.name.endswith(".yaml") or entry.name.endswith(".yml"):
            raw = yaml.safe_load(entry.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw.get("id"):
                spec = _parse_spec(raw)
                specs[spec.id] = spec
    return specs


_SPECS_CACHE: dict[str, JournalSpec] | None = None


def _registry() -> dict[str, JournalSpec]:
    global _SPECS_CACHE
    if _SPECS_CACHE is None:
        _SPECS_CACHE = _load_all_specs()
    return _SPECS_CACHE


def list_journals() -> list[JournalSpec]:
    """Return all built-in journal specifications sorted by id."""
    reg = _registry()
    order = ["nature", "science", "ieee", "neurips", "cell", "pnas"]
    ordered = [reg[k] for k in order if k in reg]
    extras = [v for k, v in sorted(reg.items()) if k not in order]
    return ordered + extras


def resolve_journal_and_layout(
    journal: str, layout: str | None = None
) -> tuple[JournalSpec, str]:
    """Resolve journal name/alias (e.g. `ieee_double`) into `(JournalSpec, layout)`."""
    raw = journal.strip().lower().replace("-", "_")
    inferred_layout = layout.strip().lower() if layout else ""
    if not inferred_layout:
        inferred_layout = "double" if raw.endswith("_double") else "single"
    canonical = _ALIAS_MAP.get(raw, raw)
    reg = _registry()
    if canonical not in reg:
        valid = ", ".join(s.id for s in list_journals())
        raise ValueError(f"Unknown journal '{journal}'. Supported journals: {valid}")
    if inferred_layout not in {"single", "double"}:
        inferred_layout = "double" if inferred_layout in {"two", "full", "wide"} else "single"
    return reg[canonical], inferred_layout


def load_journal(journal: str) -> JournalSpec:
    """Load a single built-in `JournalSpec` by id or alias."""
    spec, _ = resolve_journal_and_layout(journal)
    return spec


def render_journal_md(journal: str | None = None) -> str:
    """Render a clean machine- & human-readable `JOURNAL.md` specification document."""
    specs = [load_journal(journal)] if journal else list_journals()
    lines: list[str] = [
        "# JOURNAL.md — Publication Figure Specification Contract",
        "",
        "> Machine- and agent-readable typography, geometry, font-embedding, and accessibility "
        "standards enforced deterministically by **`figgate`**.",
        "> Any figure generated for a manuscript MUST pass `figgate check <file> --journal <id> --strict` "
        "(score >= 95, 0 ERRORs) before delivery.",
        "",
        "## Quick Reference Matrix",
        "",
        "| Journal (`--journal`) | Single Col (mm) | Double Col (mm) | Min Printed Font | Min DPI (Halftone / Line) | Type-3 Ban | Recommended Fonts |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    for s in specs:
        fonts = ", ".join(s.recommended_fonts[:3])
        lines.append(
            f"| `{s.id}` ({s.name}) | {s.single_column_mm:.1f} mm ({s.single_column_mm / 25.4:.2f} in) "
            f"| {s.double_column_mm:.1f} mm ({s.double_column_mm / 25.4:.2f} in) "
            f"| >= {s.min_font_pt:.1f} pt | {s.min_dpi_halftone} / {s.min_dpi_lineart} DPI "
            f"| {'YES' if s.ban_type3_fonts else 'NO'} | {fonts} |"
        )

    lines.extend(
        [
            "",
            "## Universal Cross-Language Pre-Flight Rules (Python / R / MATLAB / Origin)",
            "",
            "1. **Export at Exact Physical Column Width**: Never design a 16-inch plot and blindly shrink it "
            "in LaTeX (`\\includegraphics[width=\\linewidth]`); shrinking scales 10 pt text down to illegible 2.5 pt.",
            "2. **Embed Vector Fonts (Zero Type-3 Bitmaps)**:",
            "   - **Python / Matplotlib**: `plt.rcParams['pdf.fonttype'] = 42; plt.rcParams['ps.fonttype'] = 42`",
            "   - **R / ggplot2**: `ggsave('fig1.pdf', device = cairo_pdf, width = 89, height = 65, units = 'mm')`",
            "   - **MATLAB**: `exportgraphics(gcf, 'fig1.pdf', 'ContentType', 'vector')`",
            "3. **Colorblind-Safe & Grayscale-Distinct Palettes**: Avoid raw Red/Green (`#ff0000`/`#00ff00`) "
            "and `jet`/`rainbow` colormaps; use Okabe-Ito, Nature NPG, or perceptually uniform `viridis`/`cividis` "
            "(minimum simulated CVD `ΔE2000 >= 12.0`).",
            "4. **Zero Label Overlap & Zero Edge Clipping**: Ensure legends never cover data curves, tick labels "
            "never collide, and outer axis labels are not clipped at canvas borders.",
            "",
            "## Per-Journal Contracts",
            "",
        ]
    )

    for s in specs:
        lines.extend(
            [
                f"### `{s.id}` — {s.name} ({s.publisher})",
                f"- **Column Widths**: Single `{s.single_column_mm:.1f} mm` (`{s.single_column_mm / 25.4:.2f} in`) "
                f"| Double `{s.double_column_mm:.1f} mm` (`{s.double_column_mm / 25.4:.2f} in`) | Max Height `{s.max_height_mm:.1f} mm`",
                f"- **Typography**: `{s.min_font_pt:.1f}–{s.max_font_pt:.1f} pt` at final printed size | "
                f"Fonts: `{', '.join(s.recommended_fonts)}` | Panel labels: {s.panel_label_style}",
                f"- **Resolution & Vectors**: Halftone `>= {s.min_dpi_halftone} DPI` | Line art `>= {s.min_dpi_lineart} DPI` | "
                f"Type-3 bitmap fonts: `{'FORBIDDEN' if s.ban_type3_fonts else 'ALLOWED'}` | "
                f"Font embedding: `{'REQUIRED' if s.require_embedded_fonts else 'OPTIONAL'}`",
                f"- **Color Accessibility**: Machado (2009) CVD `min ΔE2000 >= {s.min_cvd_delta_e2000:.1f}` | "
                f"Grayscale `min ΔL* >= {s.min_grayscale_delta_l:.1f}`",
                f"- **Guideline Reference**: {s.official_guideline_url}",
            ]
        )
        for note in s.notes:
            lines.append(f"- {note}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
