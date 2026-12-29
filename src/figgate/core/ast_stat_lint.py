"""Optional static-only Python AST linter for plotting scripts (ZERO code execution)."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from figgate.models import Finding, JournalSpec, Severity

_RAINBOW_CMAPS = {"jet", "jet_r", "rainbow", "rainbow_r", "hsv", "hsv_r", "gist_rainbow"}


def _const_str(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _const_num(node: ast.AST | None) -> float | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    return None


def lint_python_script_ast(
    script_path: Path,
    spec: JournalSpec,
) -> tuple[list[Finding], dict[str, Any]]:
    """Inspect a plotting script purely via `ast.parse` — NEVER executes or imports user code."""
    source = script_path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(source, filename=str(script_path))
    except SyntaxError as exc:
        return (
            [
                Finding(
                    code="AST-SYNTAX-ERROR",
                    gate="ast_stat",
                    severity=Severity.WARNING,
                    penalty=2,
                    message=f"Could not parse plotting script `{script_path.name}`: {exc.msg} (line {exc.lineno}).",
                    fix_hint="Fix Python syntax error in the plotting script.",
                )
            ],
            {"script": str(script_path), "parsed": False},
        )

    findings: list[Finding] = []
    has_bar_call = False
    truncated_ylim_line: int | None = None
    rainbow_line: tuple[int, str] | None = None
    low_dpi_line: tuple[int, float] | None = None
    saves_pdf = False
    sets_fonttype_42 = False

    for node in ast.walk(tree):
        # Detect pdf.fonttype = 42 in rcParams subscript assignment or rcParams.update
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Subscript):
                    key = _const_str(tgt.slice)
                    val = _const_num(node.value)
                    if key == "pdf.fonttype" and val == 42.0:
                        sets_fonttype_42 = True

        if not isinstance(node, ast.Call):
            continue

        func_name = ""
        if isinstance(node.func, ast.Attribute):
            func_name = node.func.attr
        elif isinstance(node.func, ast.Name):
            func_name = node.func.id

        # Check rcParams.update({"pdf.fonttype": 42})
        if func_name == "update" and node.args and isinstance(node.args[0], ast.Dict):
            for k_node, v_node in zip(node.args[0].keys, node.args[0].values, strict=False):
                if _const_str(k_node) == "pdf.fonttype" and _const_num(v_node) == 42.0:
                    sets_fonttype_42 = True

        if func_name in {"bar", "barh", "barplot"}:
            has_bar_call = True

        if func_name in {"set_ylim", "ylim"}:
            bottom_val: float | None = None
            if node.args:
                if isinstance(node.args[0], (ast.Tuple, ast.List)) and node.args[0].elts:
                    bottom_val = _const_num(node.args[0].elts[0])
                else:
                    bottom_val = _const_num(node.args[0])
            for kw in node.keywords:
                if kw.arg in {"bottom", "ymin"}:
                    bottom_val = _const_num(kw.value)
            if bottom_val is not None and bottom_val > 0.0:
                truncated_ylim_line = getattr(node, "lineno", None)

        # Check cmap="jet"/"rainbow"
        for kw in node.keywords:
            if kw.arg == "cmap":
                cname = _const_str(kw.value)
                if cname and cname.lower() in _RAINBOW_CMAPS:
                    rainbow_line = (getattr(node, "lineno", 0), cname)

        if func_name == "savefig":
            if node.args:
                out_arg = _const_str(node.args[0])
                if out_arg and out_arg.lower().endswith(".pdf"):
                    saves_pdf = True
            for kw in node.keywords:
                if kw.arg == "dpi":
                    dpi_val = _const_num(kw.value)
                    if dpi_val is not None and dpi_val < spec.min_dpi_halftone:
                        low_dpi_line = (getattr(node, "lineno", 0), dpi_val)

    if has_bar_call and truncated_ylim_line is not None:
        findings.append(
            Finding(
                code="STAT-TRUNCATED-BAR-YAXIS",
                gate="ast_stat",
                severity=Severity.ERROR,
                penalty=14,
                message=(
                    f"Bar chart in `{script_path.name}` (line {truncated_ylim_line}) truncates y-axis above 0, "
                    "which visually exaggerates bar height ratios."
                ),
                fix_hint="Start bar chart y-axis at 0 (`set_ylim(bottom=0)`) or switch to a dot/point-interval plot.",
                metrics={"line": truncated_ylim_line},
            )
        )

    if rainbow_line is not None:
        findings.append(
            Finding(
                code="STAT-RAINBOW-CMAP",
                gate="ast_stat",
                severity=Severity.WARNING,
                penalty=8,
                message=f"Plotting script uses non-perceptual colormap `{rainbow_line[1]}` at line {rainbow_line[0]}.",
                fix_hint="Replace with perceptually uniform `viridis`, `cividis`, or `crest`.",
                metrics={"line": rainbow_line[0], "cmap": rainbow_line[1]},
            )
        )

    if low_dpi_line is not None:
        findings.append(
            Finding(
                code="STAT-LOW-DPI-SAVEFIG",
                gate="ast_stat",
                severity=Severity.WARNING,
                penalty=6,
                message=(
                    f"`savefig(..., dpi={low_dpi_line[1]:.0f})` at line {low_dpi_line[0]} is below "
                    f"{spec.name} requirement ({spec.min_dpi_halftone} DPI)."
                ),
                fix_hint=f"Set `dpi={spec.min_dpi_halftone}` (or export vector PDF).",
                metrics={"line": low_dpi_line[0], "dpi": low_dpi_line[1]},
            )
        )

    if saves_pdf and spec.ban_type3_fonts and not sets_fonttype_42:
        findings.append(
            Finding(
                code="STAT-PDF-FONTTYPE-DEFAULT",
                gate="ast_stat",
                severity=Severity.WARNING,
                penalty=5,
                message=f"`{script_path.name}` saves a PDF without explicitly setting `pdf.fonttype = 42` (Matplotlib defaults to Type-3 bitmap fonts).",
                fix_hint="Add `plt.rcParams['pdf.fonttype'] = 42` at the top of the plotting script.",
            )
        )

    return findings, {
        "script": str(script_path),
        "parsed": True,
        "zero_execution_ast_only": True,
        "ast_findings": len(findings),
    }
