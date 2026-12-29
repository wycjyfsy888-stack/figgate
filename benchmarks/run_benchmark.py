"""Reproducible 14-case ground-truth accuracy & latency benchmark for figgate.

Generates 7 known-flawed artifacts (PDF/SVG/PNG) and 7 clean publication-ready
artifacts across all 6 built-in journals (Nature, Science, IEEE, NeurIPS, Cell, PNAS),
runs `figgate.audit_figure` live on every case, and writes `docs/BENCHMARKS.md`.
"""

from __future__ import annotations

import datetime as dt
import platform
import statistics
import tempfile
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from figgate import __version__, audit_figure

ROOT = Path(__file__).resolve().parent.parent
DOCS_BENCHMARK_MD = ROOT / "docs" / "BENCHMARKS.md"


def _save_clean_line_pdf(path: Path, width_mm: float, height_mm: float = 60.0) -> None:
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
        fig, ax = plt.subplots(figsize=(width_mm / 25.4, height_mm / 25.4), constrained_layout=True)
        ax.plot(x, 0.55 + 0.35 * (1 - np.exp(-x / 3.0)), color="#0072B2", lw=1.6, label="Proposed")
        ax.plot(x, 0.52 + 0.24 * (1 - np.exp(-x / 4.0)), color="#E69F00", ls="--", lw=1.6, label="Baseline")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.set_xlabel("Iteration")
        ax.set_ylabel("Score")
        ax.set_ylim(0.5, 1.0)
        ax.legend(loc="lower right", frameon=False)
        fig.savefig(path, bbox_inches="tight", pad_inches=0.06)
        plt.close(fig)


def run_benchmark() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="figgate_bench_") as tmp:
        d = Path(tmp)
        x = np.linspace(0, 10, 40)

        # --- 7 Failing Ground-Truth Cases ---
        p1 = ROOT / "examples" / "sample_figures" / "fig1_slop.pdf"
        cases.append(
            {
                "id": "F1_nature_multi_slop",
                "path": p1,
                "journal": "nature",
                "layout": "single",
                "expected_pass": False,
                "expected_codes": ["FONT-TYPE3", "TYPO-SMALL-FONT", "CVD-COLOR-COLLISION", "LAYOUT-LEGEND-OVERLAP"],
                "desc": "Default AI PDF (Type-3, 2.8pt scaled, R/G CVD, legend overlap)",
            }
        )

        p2 = d / "ieee_type3.pdf"
        with plt.rc_context({"pdf.fonttype": 3, "font.size": 8.0}):
            fig, ax = plt.subplots(figsize=(88.9 / 25.4, 60.0 / 25.4), constrained_layout=True)
            ax.plot(x, np.sin(x), color="#0072B2")
            ax.set_xlabel("Time (s)")
            ax.set_ylabel("Signal")
            fig.savefig(p2, bbox_inches="tight", pad_inches=0.06)
            plt.close(fig)
        cases.append(
            {
                "id": "F2_ieee_type3_font",
                "path": p2,
                "journal": "ieee",
                "layout": "single",
                "expected_pass": False,
                "expected_codes": ["FONT-TYPE3"],
                "desc": "IEEE PDF with Matplotlib default Type-3 bitmap font",
            }
        )

        p3 = d / "science_tiny_font.pdf"
        with plt.rc_context({"pdf.fonttype": 42, "font.size": 7.0}):
            fig, ax = plt.subplots(figsize=(180.0 / 25.4, 90.0 / 25.4), constrained_layout=True)
            ax.plot(x, x * 0.1, color="#0072B2")
            ax.set_xlabel("Frequency (Hz)")
            ax.set_ylabel("Power")
            fig.savefig(p3, bbox_inches="tight", pad_inches=0.06)
            plt.close(fig)
        cases.append(
            {
                "id": "F3_science_scaled_tiny_pt",
                "path": p3,
                "journal": "science",
                "layout": "single",
                "expected_pass": False,
                "expected_codes": ["TYPO-SMALL-FONT"],
                "desc": "180mm PDF downscaled to Science 55mm -> 2.1pt effective text",
            }
        )

        p4 = d / "nature_text_overlap.pdf"
        with plt.rc_context({"pdf.fonttype": 42, "font.size": 8.0}):
            fig, ax = plt.subplots(figsize=(89.0 / 25.4, 58.0 / 25.4))
            ax.text(0.50, 0.50, "Condition Alpha", ha="center", va="center", fontsize=10)
            ax.text(0.52, 0.50, "Condition Beta", ha="center", va="center", fontsize=10)
            fig.savefig(p4, bbox_inches="tight", pad_inches=0.06)
            plt.close(fig)
        cases.append(
            {
                "id": "F4_nature_text_overlap",
                "path": p4,
                "journal": "nature",
                "layout": "single",
                "expected_pass": False,
                "expected_codes": ["LAYOUT-TEXT-OVERLAP"],
                "desc": "Colliding vector text spans inside plot",
            }
        )

        p5 = d / "cell_rg_cvd.pdf"
        with plt.rc_context({"pdf.fonttype": 42, "font.size": 8.0}):
            fig, ax = plt.subplots(figsize=(85.0 / 25.4, 58.0 / 25.4), constrained_layout=True)
            ax.plot(x, np.sin(x) * 0.2 + 0.7, color="#d62728", lw=2.5, label="Treated")
            ax.plot(x, np.cos(x) * 0.2 + 0.3, color="#2ca02c", lw=2.5, label="Control")
            ax.set_xlabel("Dose")
            ax.set_ylabel("Response")
            fig.savefig(p5, bbox_inches="tight", pad_inches=0.06)
            plt.close(fig)
        cases.append(
            {
                "id": "F5_cell_cvd_collision",
                "path": p5,
                "journal": "cell",
                "layout": "single",
                "expected_pass": False,
                "expected_codes": ["CVD-COLOR-COLLISION"],
                "desc": "Red/Green (#d62728 vs #2ca02c) Deuteranopia collapse",
            }
        )

        p6 = d / "pnas_low_dpi.png"
        arr_low = np.full((260, 380, 3), 255, dtype=np.uint8)
        arr_low[60:110, 40:340] = [0, 114, 178]
        arr_low[150:200, 40:340] = [230, 159, 0]
        Image.fromarray(arr_low).save(p6)
        cases.append(
            {
                "id": "F6_pnas_low_dpi_png",
                "path": p6,
                "journal": "pnas",
                "layout": "single",
                "expected_pass": False,
                "expected_codes": ["GEOM-LOW-DPI"],
                "desc": "Low-resolution 380px PNG (~111 DPI at PNAS 87mm)",
            }
        )

        p7 = d / "nature_bad.svg"
        p7.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="60mm" viewBox="0 0 89 60">'
            '<rect width="89" height="60" fill="#ffffff"/>'
            '<line x1="10" y1="20" x2="80" y2="20" stroke="#d62728" stroke-width="2"/>'
            '<line x1="10" y1="40" x2="80" y2="40" stroke="#2ca02c" stroke-width="2"/>'
            '<text x="15" y="15" font-size="3pt">Tiny SVG label</text></svg>',
            encoding="utf-8",
        )
        cases.append(
            {
                "id": "F7_nature_svg_flaws",
                "path": p7,
                "journal": "nature",
                "layout": "single",
                "expected_pass": False,
                "expected_codes": ["TYPO-SMALL-FONT", "CVD-COLOR-COLLISION"],
                "desc": "Cross-language SVG with 3pt text & Red/Green CVD fail",
            }
        )

        # --- 7 Clean Passing Ground-Truth Cases (False-Positive Stress Test) ---
        cases.append(
            {
                "id": "P1_nature_clean_pdf",
                "path": ROOT / "examples" / "sample_figures" / "fig1_nature_ready.pdf",
                "journal": "nature",
                "layout": "single",
                "expected_pass": True,
                "expected_codes": [],
                "desc": "Nature 89mm PDF (Type-42, Okabe-Ito, 95% CI, panel a)",
            }
        )
        cases.append(
            {
                "id": "P2_ieee_pareto_pdf",
                "path": ROOT / "examples" / "sample_figures" / "fig2_ieee_pareto_ready.pdf",
                "journal": "ieee",
                "layout": "single",
                "expected_pass": True,
                "expected_codes": [],
                "desc": "IEEE 88.9mm Pareto front PDF (Type-42, crisp legend)",
            }
        )
        cases.append(
            {
                "id": "P3_neurips_viridis_cbar",
                "path": ROOT / "examples" / "sample_figures" / "fig3_neurips_heatmap_ready.pdf",
                "journal": "neurips",
                "layout": "single",
                "expected_pass": True,
                "expected_codes": [],
                "desc": "NeurIPS 139.7mm viridis pcolormesh + 1D colorbar (FP test)",
            }
        )

        p_sci = d / "science_double.pdf"
        _save_clean_line_pdf(p_sci, 120.0, 68.0)
        cases.append(
            {
                "id": "P4_science_double_pdf",
                "path": p_sci,
                "journal": "science",
                "layout": "double",
                "expected_pass": True,
                "expected_codes": [],
                "desc": "Science 120mm double-column vector PDF",
            }
        )

        p_cell = d / "cell_single.pdf"
        _save_clean_line_pdf(p_cell, 85.0, 58.0)
        cases.append(
            {
                "id": "P5_cell_single_pdf",
                "path": p_cell,
                "journal": "cell",
                "layout": "single",
                "expected_pass": True,
                "expected_codes": [],
                "desc": "Cell Press 85mm single-column vector PDF",
            }
        )

        p_png = d / "pnas_600dpi.png"
        arr_hi = np.full((1200, 2100, 3), 255, dtype=np.uint8)
        arr_hi[180:400, 180:1920] = [0, 114, 178]
        arr_hi[620:840, 180:1920] = [230, 159, 0]
        Image.fromarray(arr_hi).save(p_png, dpi=(600, 600))
        cases.append(
            {
                "id": "P6_pnas_600dpi_png",
                "path": p_png,
                "journal": "pnas",
                "layout": "single",
                "expected_pass": True,
                "expected_codes": [],
                "desc": "PNAS 600 DPI PNG with DPI header & Okabe-Ito palette",
            }
        )

        p_svg_ok = d / "nature_clean.svg"
        p_svg_ok.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="60mm" viewBox="0 0 89 60">'
            '<rect width="89" height="60" fill="#ffffff"/>'
            '<line x1="10" y1="20" x2="80" y2="20" stroke="#0072B2" stroke-width="2"/>'
            '<line x1="10" y1="40" x2="80" y2="40" stroke="#E69F00" stroke-width="2"/>'
            '<text x="15" y="15" font-size="7.5pt">Clean SVG label</text></svg>',
            encoding="utf-8",
        )
        cases.append(
            {
                "id": "P7_nature_clean_svg",
                "path": p_svg_ok,
                "journal": "nature",
                "layout": "single",
                "expected_pass": True,
                "expected_codes": [],
                "desc": "Nature 89mm SVG with 7.5pt typography & Okabe-Ito",
            }
        )

        # Warm up PyMuPDF/NumPy JIT caches once before timing
        _ = audit_figure(p1, journal="nature")

        results: list[dict[str, Any]] = []
        tp = fp = tn = fn = 0
        latencies: list[float] = []

        for c in cases:
            rep = audit_figure(c["path"], journal=c["journal"], layout=c["layout"])
            found_codes = [f.code for f in rep.findings]
            expected_codes_hit = all(ec in found_codes for ec in c["expected_codes"])
            pass_match = rep.passed == c["expected_pass"]
            exact_ok = pass_match and expected_codes_hit

            if not c["expected_pass"]:
                if not rep.passed and expected_codes_hit:
                    tp += 1
                else:
                    fn += 1
            else:
                if rep.passed:
                    tn += 1
                else:
                    fp += 1

            latencies.append(rep.elapsed_ms)
            results.append(
                {
                    "id": c["id"],
                    "journal": f"{c['journal']} ({c['layout']})",
                    "format": rep.file_format.upper(),
                    "desc": c["desc"],
                    "expected": "PASS" if c["expected_pass"] else "FAIL",
                    "actual": f"{'PASS' if rep.passed else 'FAIL'} ({rep.score}/100)",
                    "codes": ", ".join(found_codes) if found_codes else "—",
                    "elapsed_ms": round(rep.elapsed_ms, 1),
                    "exact_ok": exact_ok,
                }
            )

    precision = tp / max(tp + fp, 1) * 100.0
    recall = tp / max(tp + fn, 1) * 100.0
    fpr = fp / max(fp + tn, 1) * 100.0
    summary = {
        "total_cases": len(results),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision_pct": round(precision, 1),
        "recall_pct": round(recall, 1),
        "fpr_pct": round(fpr, 1),
        "median_ms": round(statistics.median(latencies), 1),
        "p95_ms": round(sorted(latencies)[int(0.95 * (len(latencies) - 1))], 1),
        "max_ms": round(max(latencies), 1),
        "python": platform.python_version(),
        "os": f"{platform.system()} {platform.release()}",
        "run_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    return results, summary


def write_benchmarks_md(results: list[dict[str, Any]], summary: dict[str, Any]) -> Path:
    lines = [
        "# `figgate` Reproducible Accuracy & Latency Benchmarks",
        "",
        f"> Generated live by [`benchmarks/run_benchmark.py`](../benchmarks/run_benchmark.py) on `{summary['run_at']}` "
        f"(`figgate v{__version__}`, Python `{summary['python']}`, `{summary['os']}`). "
        "Zero LLM calls, zero user-code execution — 100% deterministic local measurement.",
        "",
        "## Headline Metrics (14-Case Multi-Journal Corpus: PDF / SVG / PNG)",
        "",
        "| Metric | Measured Result |",
        "| :--- | :---: |",
        f"| **Defect Detection Recall (TP / (TP + FN))** | **{summary['recall_pct']:.1f}%** ({summary['tp']}/{summary['tp'] + summary['fn']}) |",
        f"| **Precision (TP / (TP + FP))** | **{summary['precision_pct']:.1f}%** |",
        f"| **False-Positive Rate on Clean Figures (incl. `viridis` + 1D Colorbar)** | **{summary['fpr_pct']:.1f}%** ({summary['fp']}/{summary['fp'] + summary['tn']}) |",
        f"| **Median Audit Latency** | **{summary['median_ms']:.1f} ms** |",
        f"| **P95 Audit Latency** | **{summary['p95_ms']:.1f} ms** |",
        "| **User Plotting Script Execution** | **0 lines executed (100% static artifact parsing)** |",
        "",
        "## Per-Case Ground-Truth Breakdown",
        "",
        "| Case ID | Format | Journal Spec | Scenario | Expected | Measured | Findings | Latency | Match |",
        "| :--- | :---: | :--- | :--- | :---: | :---: | :--- | :---: | :---: |",
    ]
    for r in results:
        lines.append(
            f"| `{r['id']}` | {r['format']} | `{r['journal']}` | {r['desc']} | "
            f"{r['expected']} | **{r['actual']}** | `{r['codes']}` | {r['elapsed_ms']:.1f} ms | "
            f"{'PASS' if r['exact_ok'] else 'MISS'} |"
        )

    lines.extend(
        [
            "",
            "## Reproduce Locally",
            "",
            "```bash",
            "python benchmarks/run_benchmark.py",
            "```",
            "",
        ]
    )
    DOCS_BENCHMARK_MD.parent.mkdir(parents=True, exist_ok=True)
    DOCS_BENCHMARK_MD.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return DOCS_BENCHMARK_MD


def main() -> int:
    results, summary = run_benchmark()
    out = write_benchmarks_md(results, summary)
    print(f"Wrote {out} | recall={summary['recall_pct']}% | fpr={summary['fpr_pct']}% | median={summary['median_ms']}ms")
    return 0 if (summary["fn"] == 0 and summary["fp"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
