---
name: figgate
description: Enforce publication-grade figure quality for Nature, Science, IEEE, NeurIPS, Cell & PNAS using zero-execution deterministic PDF/SVG/PNG auditing and visual red-box self-healing before delivering any scientific plot.
---

# figgate — Publication Figure Quality Gate Skill

Whenever you generate or revise a scientific figure (Python/Matplotlib, R/ggplot2, MATLAB, Origin, or LaTeX/TikZ) for a paper, thesis, or presentation, execute this deterministic closed loop:

## 1. Lock Official Specs Before Plotting
- Call `figgate_get_journal_spec(journal)` or read `JOURNAL.md` to lock exact physical column width (`89 mm` Nature single, `88.9 mm` / `3.5 in` IEEE single, `139.7 mm` NeurIPS, `85 mm` Cell, `87 mm` PNAS), minimum printed font floor (`5–6 pt`), and colorblind-safe palette.
- Always embed vector TrueType fonts:
  - Python / Matplotlib: `plt.rcParams['pdf.fonttype'] = 42; plt.rcParams['ps.fonttype'] = 42`
  - R / ggplot2: `ggsave("fig1.pdf", device = cairo_pdf, width = 89, height = 65, units = "mm")`
  - MATLAB: `exportgraphics(gcf, 'fig1.pdf', 'ContentType', 'vector')`

## 2. Run Zero-Execution Deterministic Audit
- Audit the exported artifact directly (never executes untrusted plotting scripts):
  ```bash
  uvx figgate check fig1.pdf --journal nature --overlay --strict
  ```
  or invoke MCP tool `figgate_audit_artifact(file_path="fig1.pdf", journal="nature", emit_overlay=true)`.

## 3. Visually Self-Heal Until Score >= 95 & 0 ERRORs
- If `passed` is `false`:
  1. Read the structured diagnostics (`code`, `message`, `fix_hint`, `bbox`) and inspect the numbered red-box `*.audit_overlay.png`.
  2. Resolve every `ERROR` (`FONT-TYPE3`, `TYPO-SMALL-FONT`, `LAYOUT-TEXT-OVERLAP`, `LAYOUT-LEGEND-OVERLAP`, `CVD-COLOR-COLLISION`, `GEOM-LOW-DPI`, `GEOM-EDGE-CLIPPING`).
  3. Re-export and re-audit until `score >= 95` and `error_count == 0`.
