"""Universal 6-agent installer (`figgate init`) for Coding Agents & MCP clients.

Supports Claude Code, Cursor, Antigravity, Codex, Gemini CLI, and GitHub Copilot CLI
with safe non-destructive `.mcp.json` merging and `--dry-run` preview.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from figgate.specs import render_journal_md

ALL_AGENT_TARGETS: tuple[str, ...] = (
    "claude",
    "cursor",
    "antigravity",
    "codex",
    "gemini",
    "copilot",
)

SKILL_MD_CONTENT = """---
name: figgate
description: Enforce publication-grade figure quality for Nature, Science, IEEE, NeurIPS, Cell & PNAS using zero-execution deterministic PDF/SVG/PNG auditing and visual red-box self-healing before delivering any scientific plot.
---

# figgate — Publication Figure Quality Gate Skill

Whenever you generate or modify a scientific figure (in Python/Matplotlib, R/ggplot2, MATLAB, Origin, or LaTeX/TikZ) for a paper, thesis, or presentation, follow this mandatory closed-loop workflow:

## Step 1: Read `JOURNAL.md` Before Writing Plot Code
- Call `figgate_get_journal_spec(journal)` (or read `JOURNAL.md` in the project root) to lock exact physical column width (`89 mm` Nature single, `88.9 mm` / `3.5 in` IEEE single, `139.7 mm` NeurIPS, etc.), minimum printed font size, and colorblind-safe palette.
- Always configure vector TrueType embedding (`plt.rcParams['pdf.fonttype'] = 42` in Python, `cairo_pdf` in R, `'ContentType','vector'` in MATLAB) so zero Type-3 bitmap fonts are emitted.

## Step 2: Run Zero-Execution Deterministic Audit
- After exporting the figure (`fig1.pdf`, `fig1.svg`, or `fig1.png`), run:
  ```bash
  uvx figgate check fig1.pdf --journal nature --overlay --strict
  ```
  or invoke the MCP tool `figgate_audit_artifact(file_path="fig1.pdf", journal="nature", emit_overlay=true)`.
- `figgate` NEVER executes your plotting script — it statically parses the exported PDF/SVG/PNG in `< 0.5s`.

## Step 3: Self-Heal Until Score >= 95 & 0 ERRORs
- If `passed` is `false`:
  1. Inspect the structured JSON diagnostics (`code`, `message`, `fix_hint`, `bbox`) AND view the generated `*.audit_overlay.png` red-box visual map.
  2. Fix every `ERROR` (Type-3 fonts, undersized printed font after column scaling, text/legend overlap, red/green Machado 2009 CVD collision, low DPI, edge clipping).
  3. Re-export and re-run `figgate` until `score >= 95` and `error_count == 0`.
- Never claim a figure is publication-ready until `figgate` confirms `PASS`.
"""

CURSOR_RULE_CONTENT = """---
description: Mandatory publication figure quality gate (figgate) for all scientific plots
globs: ["**/*.py", "**/*.R", "**/*.m", "**/*.tex", "**/figures/**"]
alwaysApply: false
---

""" + SKILL_MD_CONTENT.split("---\n\n", 1)[-1]


def _merge_mcp_json(path: Path, dry_run: bool) -> dict[str, Any]:
    existing: dict[str, Any] = {}
    if path.is_file():
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                existing = parsed
        except (OSError, json.JSONDecodeError):
            existing = {}

    servers = existing.get("mcpServers")
    if not isinstance(servers, dict):
        servers = {}
    servers["figgate"] = {
        "command": "uvx",
        "args": ["figgate", "mcp"],
    }
    existing["mcpServers"] = servers

    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8", newline="\n")
    return {"target": "mcp", "path": str(path), "action": "merged"}


def init_agent_integrations(
    target_dir: Path,
    *,
    scope: str = "project",
    agents: list[str] | None = None,
    journal: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Write JOURNAL.md, SKILL.md, and MCP config for selected coding agents."""
    selected = [a.lower() for a in (agents or list(ALL_AGENT_TARGETS))]
    unknown = [a for a in selected if a not in ALL_AGENT_TARGETS]
    if unknown:
        raise ValueError(
            f"Unknown agent target(s): {', '.join(unknown)}. Valid: {', '.join(ALL_AGENT_TARGETS)}"
        )

    base = Path.home() if scope == "global" else target_dir
    planned: list[tuple[str, Path, str]] = []
    written_records: list[dict[str, Any]] = []

    # Always write JOURNAL.md at project root (or ~/.figgate/JOURNAL.md in global scope)
    journal_path = (base / ".figgate" / "JOURNAL.md") if scope == "global" else (target_dir / "JOURNAL.md")
    planned.append(("spec", journal_path, render_journal_md(journal)))

    seen_paths: set[Path] = set()
    for agent_name in selected:
        if agent_name == "claude":
            planned.append(("claude", base / ".claude" / "skills" / "figgate" / "SKILL.md", SKILL_MD_CONTENT))
        elif agent_name == "cursor":
            planned.append(("cursor", base / ".cursor" / "rules" / "figgate.mdc", CURSOR_RULE_CONTENT))
        elif agent_name == "codex":
            planned.append(("codex", base / ".agents" / "skills" / "figgate" / "SKILL.md", SKILL_MD_CONTENT))
        elif agent_name in {"antigravity", "gemini"}:
            p = (
                base / ".gemini" / "config" / "skills" / "figgate" / "SKILL.md"
                if scope == "global"
                else base / ".gemini" / "skills" / "figgate" / "SKILL.md"
            )
            planned.append((agent_name, p, SKILL_MD_CONTENT))
        elif agent_name == "copilot":
            p = (
                base / ".copilot" / "instructions" / "figgate.instructions.md"
                if scope == "global"
                else base / ".github" / "instructions" / "figgate.instructions.md"
            )
            planned.append(("copilot", p, SKILL_MD_CONTENT))

    for target, path, content in planned:
        resolved = path.resolve()
        if resolved in seen_paths:
            continue
        seen_paths.add(resolved)
        if not dry_run:
            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_text(content, encoding="utf-8", newline="\n")
        written_records.append({"target": target, "path": str(resolved), "action": "written"})

    # Merge .mcp.json in project scope (for Claude Code / Cursor / generic MCP clients)
    if scope == "project" and any(a in selected for a in ("claude", "cursor")):
        written_records.append(_merge_mcp_json((target_dir / ".mcp.json").resolve(), dry_run=dry_run))

    return {
        "scope": scope,
        "dry_run": dry_run,
        "agents": selected,
        "files": written_records,
    }
