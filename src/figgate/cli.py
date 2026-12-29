"""Command-line interface for figgate (`uvx figgate ...`)."""

from __future__ import annotations

import argparse
import contextlib
import glob
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from figgate import __version__
from figgate.core.engine import audit_figure, compare_figures
from figgate.installer import ALL_AGENT_TARGETS, init_agent_integrations
from figgate.mcp_server import serve_stdio
from figgate.models import AuditReport, Severity
from figgate.specs import list_journals, render_journal_md


def _configure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        with contextlib.suppress(Exception):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _use_color() -> bool:
    return bool(getattr(sys.stdout, "isatty", lambda: False)())


def _c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _use_color() else text


def _print_report(report: AuditReport) -> None:
    badge = (
        _c(f"PASS {report.score}/100 ({report.verdict_label})", "1;32")
        if report.passed
        else _c(f"FAIL {report.score}/100 ({report.verdict_label})", "1;31")
    )
    print(
        f"\n{badge}  |  {Path(report.file_path).name}  "
        f"[{report.journal_name}, {report.layout} col {report.target_width_mm:.1f} mm, {report.elapsed_ms:.0f} ms]"
    )
    if not report.findings:
        print("  [OK] Zero violations across geometry, font-embedding, collision, and CVD colorimetry gates.")
    else:
        for idx, f in enumerate(report.findings, start=1):
            sev_tag = (
                _c("ERROR", "1;31")
                if f.severity == Severity.ERROR
                else _c("WARN ", "1;33")
            )
            print(f"  {idx}. [{sev_tag}] {f.code} (-{f.penalty} pts): {f.message}")
            print(f"     Fix: {f.fix_hint}")
    if report.overlay_path:
        print(f"  Overlay: {report.overlay_path}")


def _expand_paths(raw_paths: Sequence[str]) -> list[Path]:
    expanded: list[Path] = []
    for item in raw_paths:
        matches = glob.glob(item, recursive=True)
        if matches:
            expanded.extend(Path(m) for m in sorted(matches) if Path(m).is_file())
        else:
            expanded.append(Path(item))
    return expanded


def cmd_check(args: argparse.Namespace) -> int:
    paths = _expand_paths(args.files)
    if not paths:
        print("No figure files matched.", file=sys.stderr)
        return 2

    reports: list[AuditReport] = []
    any_failed = False
    for p in paths:
        explicit_overlay = args.overlay_out if (args.overlay_out and len(paths) == 1) else None
        rep = audit_figure(
            p,
            journal=args.journal,
            layout=args.layout,
            pass_threshold=args.threshold,
            script_path=args.script,
            emit_overlay=bool(args.overlay or args.overlay_out),
            overlay_path=explicit_overlay,
        )
        reports.append(rep)
        if not rep.passed:
            any_failed = True

    if args.json:
        out_obj = reports[0].to_dict() if len(reports) == 1 else [r.to_dict() for r in reports]
        print(json.dumps(out_obj, ensure_ascii=False, indent=2))
    else:
        for rep in reports:
            _print_report(rep)
        if len(reports) > 1:
            passed_cnt = sum(1 for r in reports if r.passed)
            print(f"\nSummary: {passed_cnt}/{len(reports)} figure(s) passed >= {args.threshold}/100.")

    return 1 if (args.strict and any_failed) else 0


def cmd_list_journals(args: argparse.Namespace) -> int:
    specs = list_journals()
    if args.json:
        print(json.dumps([s.to_dict() for s in specs], ensure_ascii=False, indent=2))
        return 0
    print(f"{'ID':<10} {'Journal':<32} {'Single/Double (mm)':<20} {'Min Font':<10} {'Min DPI':<10} {'Type-3 Ban'}")
    print("-" * 96)
    for s in specs:
        cols = f"{s.single_column_mm:.1f} / {s.double_column_mm:.1f}"
        print(
            f"{s.id:<10} {s.name:<32} {cols:<20} {s.min_font_pt:<10.1f} "
            f"{s.min_dpi_halftone:<10} {'YES' if s.ban_type3_fonts else 'NO'}"
        )
    return 0


def cmd_spec(args: argparse.Namespace) -> int:
    md = render_journal_md(args.journal)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8", newline="\n")
        print(f"Wrote {out.resolve()}")
    else:
        print(md)
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    res = compare_figures(
        args.before,
        args.after,
        journal=args.journal,
        layout=args.layout,
        pass_threshold=args.threshold,
        card_output_path=args.out,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"Before: {res['score_before']}/100  ->  After: {res['score_after']}/100  "
            f"(Delta: {res['score_delta']:+d} pts)"
        )
        print(f"Resolved : {', '.join(res['resolved_codes']) or 'None'}")
        print(f"Remaining: {', '.join(res['remaining_codes']) or 'None'}")
        if res.get("comparison_card_path"):
            print(f"Card PNG : {res['comparison_card_path']}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    agents = (
        list(ALL_AGENT_TARGETS)
        if args.agents.strip().lower() == "all"
        else [a.strip().lower() for a in args.agents.split(",") if a.strip()]
    )
    written = init_agent_integrations(
        target_dir=Path(args.dir).resolve(),
        scope=args.scope,
        agents=agents,
        journal=args.journal,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(written, ensure_ascii=False, indent=2))
    else:
        mode = "DRY-RUN (no files written)" if args.dry_run else "INITIALIZED"
        print(f"figgate init [{mode}] -> {len(written['files'])} file(s):")
        for item in written["files"]:
            print(f"  - [{item['target']}] {item['path']}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    import numpy
    import PIL
    import pymupdf
    import yaml

    specs = list_journals()
    info = {
        "figgate_version": __version__,
        "python": sys.version.split()[0],
        "pymupdf": getattr(pymupdf, "__version__", "installed"),
        "pillow": PIL.__version__,
        "numpy": numpy.__version__,
        "pyyaml": yaml.__version__,
        "journals_loaded": [s.id for s in specs],
        "mcp_stdio_ready": True,
        "zero_execution_mode": True,
    }
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print(f"figgate v{__version__} — Doctor Check OK")
        for k, v in info.items():
            print(f"  {k}: {v}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="figgate",
        description="Zero-execution PDF/SVG/PNG publication figure quality gate, JOURNAL.md spec engine & MCP server.",
    )
    parser.add_argument("--version", action="version", version=f"figgate {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Audit one or more PDF/SVG/PNG figure artifacts.")
    p_check.add_argument("files", nargs="+", help="Figure file path(s) or glob pattern(s).")
    p_check.add_argument("-j", "--journal", default="nature", help="Target journal spec (default: nature).")
    p_check.add_argument("-l", "--layout", choices=["single", "double"], default=None, help="Column layout.")
    p_check.add_argument("--threshold", type=int, default=95, help="Passing score threshold (default: 95).")
    p_check.add_argument("--strict", action="store_true", help="Exit with code 1 if any figure fails.")
    p_check.add_argument("--overlay", action="store_true", help="Emit numbered red-box .audit_overlay.png.")
    p_check.add_argument("--overlay-out", default=None, help="Explicit output path for red-box overlay PNG.")
    p_check.add_argument("--script", default=None, help="Optional plotting .py path for static-only AST lint.")
    p_check.add_argument("--json", action="store_true", help="Emit machine-readable JSON diagnostics.")
    p_check.set_defaults(func=cmd_check)

    p_list = sub.add_parser("list-journals", help="List built-in journal specifications.")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list_journals)

    p_spec = sub.add_parser("spec", help="Render machine-readable JOURNAL.md specification.")
    p_spec.add_argument("journal", nargs="?", default=None, help="Optional single journal id.")
    p_spec.add_argument("-o", "--output", default=None, help="Write JOURNAL.md to a file path.")
    p_spec.set_defaults(func=cmd_spec)

    p_cmp = sub.add_parser("compare", help="Compare before/after figures and emit showcase card.")
    p_cmp.add_argument("before", help="Path to original figure.")
    p_cmp.add_argument("after", help="Path to revised figure.")
    p_cmp.add_argument("-j", "--journal", default="nature")
    p_cmp.add_argument("-l", "--layout", choices=["single", "double"], default=None)
    p_cmp.add_argument("--threshold", type=int, default=95)
    p_cmp.add_argument("-o", "--out", default=None, help="Optional Before/After comparison card PNG path.")
    p_cmp.add_argument("--json", action="store_true")
    p_cmp.set_defaults(func=cmd_compare)

    p_init = sub.add_parser(
        "init",
        help="Inject JOURNAL.md, SKILL.md, and MCP config for Claude Code, Cursor, Antigravity, Codex, Gemini CLI & Copilot.",
    )
    p_init.add_argument("--dir", default=".", help="Project root directory (default: current directory).")
    p_init.add_argument("--scope", choices=["project", "global"], default="project")
    p_init.add_argument(
        "--agents",
        default="all",
        help="Comma-separated targets (claude,cursor,antigravity,codex,gemini,copilot) or 'all'.",
    )
    p_init.add_argument("-j", "--journal", default=None, help="Optional single journal for JOURNAL.md (default: all 6).")
    p_init.add_argument("--dry-run", action="store_true", help="Preview files without writing.")
    p_init.add_argument("--json", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_mcp = sub.add_parser("mcp", help="Run the figgate MCP server over stdio.")
    p_mcp.set_defaults(func=lambda _args: serve_stdio())

    p_doc = sub.add_parser("doctor", help="Verify figgate runtime environment and specs.")
    p_doc.add_argument("--json", action="store_true")
    p_doc.set_defaults(func=cmd_doctor)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _configure_utf8_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
