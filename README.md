<div align="center">

<h1>figgate</h1>

<p><strong>Stop shipping AI Matplotlib slop to journal reviewers.</strong><br/>
Zero-execution PDF / SVG / PNG publication figure linter, <code>JOURNAL.md</code> spec library &amp; red-box visual self-healing MCP/Skill for <strong>Nature, Science, IEEE, NeurIPS, Cell &amp; PNAS</strong> — across <strong>Python, R (ggplot2), MATLAB &amp; Origin</strong>.</p>

<p>
  <sub><strong>English</strong> · <a href="./README_zh.md">简体中文</a></sub>
</p>

<p>
  <a href="https://github.com/wycjyfsy888-stack/figgate/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/wycjyfsy888-stack/figgate/ci.yml?branch=main&style=flat-square&label=CI" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/MCP-stdio%20ready-059669?style=flat-square" alt="MCP Ready">
  <img src="https://img.shields.io/badge/execution-zero--code%20static-0284C7?style=flat-square" alt="Zero Execution">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-475569?style=flat-square" alt="MIT License"></a>
</p>

<img src="./assets/hero_before_after.png" alt="figgate Before (DESK REJECT 7/100) vs After (NATURE READY 100/100)" width="100%" />

</div>

---

## 10-Second Quickstart

No cloning, no virtualenvs, **zero execution of your plotting scripts**. Point `figgate` at any exported `.pdf`, `.svg`, or `.png` from Python, R, MATLAB, Origin, or Illustrator:

```bash
# Audit any figure artifact in ~120 ms (and emit a numbered red-box overlay PNG)
uvx --from git+https://github.com/wycjyfsy888-stack/figgate.git figgate check fig1.pdf --journal nature --overlay --strict

# Inject JOURNAL.md + SKILL.md + .mcp.json for Claude Code, Cursor, Antigravity, Codex, Gemini & Copilot
uvx --from git+https://github.com/wycjyfsy888-stack/figgate.git figgate init
```

> Or install locally: `pip install git+https://github.com/wycjyfsy888-stack/figgate.git` and run `figgate check fig1.pdf --journal ieee --overlay`.

---

## Visual Self-Healing Loop in Action

<div align="center">
  <img src="./assets/hero_demo.gif" alt="figgate 4-step visual self-healing loop GIF" width="92%" />
</div>

1. **Read `JOURNAL.md` first**: Coding agents lock exact column widths (`89 mm` Nature single, `88.9 mm` / `3.5 in` IEEE single, `139.7 mm` NeurIPS) and embedded TrueType fonts (`pdf.fonttype = 42` / `cairo_pdf`) *before* plotting.
2. **Audit exported artifacts in ~120 ms**: `figgate` statically inspects the exported PDF/SVG/PNG without running untrusted code — catching Type-3 bitmap fonts, undersized printed text after column scaling, legend-on-curve overlap, edge clipping, low DPI, and Machado (2009) CVD color collisions (`ΔE2000`).
3. **Self-heal via Red-Box Overlay + JSON**: Multimodal coding agents read the exact bounding boxes in `audit_overlay.png` + structured JSON fix hints and iterate until `score >= 95` with `0 ERRORs`.

---

## What `figgate` Catches Deterministically (Zero LLM Guessing)

| Gate | Rule Code | What It Checks (Deterministic Math / Parsing) | Works On |
| :--- | :--- | :--- | :---: |
| **Font & Vector** | `FONT-TYPE3` | Bans **Type-3 bitmap fonts** (Matplotlib default `pdf.fonttype=3` — #1 cause of IEEE PDF eXpress & arXiv rejections) | PDF |
| **Font & Vector** | `FONT-UNEMBEDDED` | Detects unembedded fonts that silently substitute on publisher print servers | PDF |
| **Typography** | `TYPO-SMALL-FONT` | Computes **true effective printed font size** after column downscaling (`pt_eff = raw_pt * min(1, target_w / fig_w)`) and pins the exact tiny span bbox | PDF, SVG |
| **Layout** | `LAYOUT-LEGEND-OVERLAP` | Extracts PDF vector legend frames & chromatic data curves; detects curves obscured behind legends with exact bbox | PDF |
| **Layout** | `LAYOUT-TEXT-OVERLAP` | Exact span-vs-span bounding box intersection check (skips intentional math superscripts/subscripts) | PDF |
| **Colorimetry** | `CVD-COLOR-COLLISION` | Full **Machado (2009)** Deuteranopia / Protanopia / Tritanopia simulation + **Sharma (2005) CIEDE2000 (`ΔE2000`)** in pure NumPy | PDF, SVG, PNG |
| **Colorimetry** | `CVD-RAINBOW-CMAP` | Detects non-perceptual `jet`/`rainbow` multi-hue spectra & low-contrast grayscale print pairs | PDF, PNG |
| **Geometry** | `GEOM-WIDTH-MISMATCH` / `GEOM-LOW-DPI` / `GEOM-EDGE-CLIPPING` | Physical column width (mm/in), max depth, true effective DPI of PNG & embedded 2D PDF rasters (ignoring 1D colorbar strips), and border clipping | PDF, SVG, PNG |
| **Static AST** *(opt-in)* | `STAT-TRUNCATED-BAR-YAXIS` | Optional `--script plot.py` parsed strictly via `ast.parse` (never executed) to flag truncated bar y-axes & `cmap="jet"` | Python `.py` |

<details>
<summary><strong>See a real red-box audit overlay generated in 122 ms on <code>fig1_slop.pdf</code></strong></summary>

<br/>
<img src="./assets/audit_overlay_example.png" alt="Real figgate audit_overlay.png output" width="100%" />

</details>

---

## Built-In Journal Specifications (`JOURNAL.md`)

| `--journal` | Publisher | Single / Double Column | Min Printed Font | Min DPI (Halftone / Line) | Type-3 Ban |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `nature` | Springer Nature | 89.0 mm / 183.0 mm | >= 5.0 pt | 300 / 600 DPI | YES |
| `science` | AAAS | 55.0 mm / 120.0 mm | >= 6.0 pt | 300 / 600 DPI | YES |
| `ieee` | IEEE | 88.9 mm (3.50 in) / 181.9 mm (7.16 in) | >= 6.0 pt | 300 / 600 DPI | YES |
| `neurips` | NeurIPS / ICML / ICLR | 139.7 mm (5.50 in) / 171.45 mm (6.75 in) | >= 6.0 pt | 300 / 300 DPI | YES |
| `cell` | Cell Press | 85.0 mm / 174.0 mm | >= 6.0 pt | 300 / 500 DPI | YES |
| `pnas` | National Academy of Sciences | 87.0 mm / 178.0 mm | >= 6.0 pt | 300 / 600 DPI | YES |

Aliases such as `--journal ieee_double`, `--journal icml`, and `--journal iclr` work out of the box. Run `figgate spec -o JOURNAL.md` to generate a self-contained spec sheet for your repository, or inspect the auditable ledger in [`docs/journal-coverage.md`](./docs/journal-coverage.md) ([`CSV`](./docs/journal-coverage.csv)).

---

## Coding Agent & MCP Integration (6 Hosts Out of the Box)

`figgate` ships a **zero-extra-dependency MCP stdio server** (`figgate mcp`) exposing 4 atomic tools:
- `figgate_list_journals`
- `figgate_get_journal_spec`
- `figgate_audit_artifact`
- `figgate_compare_before_after`

Run `figgate init` inside any paper or research repo to inject `JOURNAL.md`, `SKILL.md`, and `.mcp.json` automatically:

<details>
<summary><strong>Claude Code</strong> (<code>.claude/skills/figgate/SKILL.md</code> + <code>.mcp.json</code>)</summary>

```bash
figgate init --agents claude
```

Or add manually to `.mcp.json`:
```json
{
  "mcpServers": {
    "figgate": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/wycjyfsy888-stack/figgate.git", "figgate", "mcp"]
    }
  }
}
```
</details>

<details>
<summary><strong>Cursor</strong> (<code>.cursor/rules/figgate.mdc</code> + <code>.mcp.json</code>)</summary>

```bash
figgate init --agents cursor
```
</details>

<details>
<summary><strong>Antigravity &amp; Gemini CLI</strong> (<code>.gemini/skills/figgate/SKILL.md</code>)</summary>

```bash
figgate init --agents antigravity,gemini
```
</details>

<details>
<summary><strong>OpenAI Codex CLI &amp; GitHub Copilot</strong> (<code>.agents/skills/</code> + <code>.github/instructions/</code>)</summary>

```bash
figgate init --agents codex,copilot
```
</details>

---

## Honest Comparison vs Existing Tools

| Capability | `figgate` | `Tavotto` *(Desktop GUI)* | Pure Prompt Skill Packs | `SciencePlots` | VLM Diagram Generators |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **License** | **MIT** | AGPL-3.0 | Mixed | MIT | Mixed |
| **Runtime Footprint** | **Pure CLI/MCP (~120 ms, zero GUI)** | Heavy desktop GUI app | Markdown prompts | Python rcParams | VLM API calls |
| **Deterministic PDF Type-3 & Font-Embedding Check** | **Yes** | Partial | No | No | No |
| **Exact Scaled Printed Font Size & BBox Collision** | **Yes** | Partial | No | No | No |
| **Exact Machado (2009) CVD + CIEDE2000 `ΔE2000`** | **Yes** | No | No | No | No |
| **Zero-Execution Cross-Language (Python / R / MATLAB / Origin)** | **Yes** | Yes | Prompt only | Python only | Concept diagrams only |
| **Red-Box Visual Overlay + MCP Self-Healing Loop** | **Yes** | GUI-centric | No | No | No |
| **CI `--strict` Exit Code Gate for Paper Repos** | **Yes** | No | No | No | No |

> **Reproducible Accuracy & Latency Benchmarks**: See [`docs/BENCHMARKS.md`](./docs/BENCHMARKS.md) — **100.0% defect recall, 0.0% false-positive rate** (including `viridis` continuous heatmaps & 1D colorbars) across a 14-case Nature/Science/IEEE/NeurIPS/Cell/PNAS PDF/SVG/PNG benchmark suite.
>
> **Pairs cleanly with deterministic plotting engines**: Use [`OptiVis-Toolkit`](https://github.com/wycjyfsy888-stack/OptiVis-Toolkit) (or `matplotlib` / `ggplot2` / MATLAB) to *generate* figures, and use **`figgate`** as the language-agnostic *quality gate* before submission.

---

## CI Integration (Paper & Research Repositories)

Gate every PR in your manuscript repo so broken figures never slip into camera-ready builds:

```yaml
- name: Audit Manuscript Figures
  run: |
    pip install git+https://github.com/wycjyfsy888-stack/figgate.git
    figgate check paper/figures/*.pdf --journal ieee --layout double --strict
```

---

## CLI Reference

```bash
figgate check fig1.pdf --journal nature --overlay --strict   # Audit + red-box PNG + CI exit code
figgate check fig1.pdf --journal ieee --script plot.py       # Add static-only Python AST checks (0 execution)
figgate compare slop.pdf fixed.pdf --journal nature -o cmp.png  # Generate Before/After showcase card
figgate list-journals                                        # Print all 6 official journal specs
figgate spec -o JOURNAL.md                                   # Emit machine-readable JOURNAL.md
figgate init --agents all                                    # Configure 6 coding agents + .mcp.json
figgate mcp                                                  # Start stdio MCP JSON-RPC 2.0 server
figgate doctor                                               # Verify runtime environment
```

---

## Citation & License

If `figgate` catches a desk-reject flaw in your manuscript, click **"Cite this repository"** in the GitHub sidebar (backed by [`CITATION.cff`](./CITATION.cff)) or star the repo to support ongoing journal templates!

Released under the [MIT License](./LICENSE).
