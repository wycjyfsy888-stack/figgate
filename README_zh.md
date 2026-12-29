<div align="center">

<h1>figgate</h1>

<p><strong>终结 AI 科研塑料图与期刊退稿雷区。</strong><br/>
面向 <strong>Nature、Science、IEEE、NeurIPS、Cell 与 PNAS</strong> 的零代码执行 PDF / SVG / PNG 确定性视觉质检门禁、<code>JOURNAL.md</code> 规范库与红框自愈 MCP/Skill 引擎 —— 通吃 <strong>Python、R (ggplot2)、MATLAB 与 Origin</strong>。</p>

<p>
  <sub><a href="./README.md">English</a> · <strong>简体中文</strong></sub>
</p>

<img src="./assets/hero_before_after.png" alt="figgate 修复前后实测对比（DESK REJECT 7/100 vs NATURE READY 100/100）" width="100%" />

</div>

---

## 为什么做 `figgate`？

当你让 Claude Code、Cursor、Antigravity 或脚本画一张科研论文图时，图在电脑屏幕上“看起来能看”，但一放进顶刊投稿系统往往直接踩雷：
- **IEEE PDF eXpress / arXiv 机器拒稿**：Matplotlib 默认使用 `pdf.fonttype = 3` 输出 **Type-3 位图字体**；
- **缩印后字号崩塌**：按 `figsize=(10, 6)` 画出来的 8 pt 字，缩进 Nature 89 mm 单栏后真实印刷字号只剩 **`2.8 pt`**；
- **图例压住实验曲线 / 刻度重叠**：视觉遮挡在审稿意见里必被批；
- **红绿配色色盲灾难**：`#d62728` 与 `#2ca02c` 在红绿色盲（Deuteranopia）仿真下 `ΔE2000` 骤降至 `4.6` 直接糊成一团。

`figgate` 就像科研图表领域的 **`ruff` / `eslint`**：**完全不运行你的画图代码（零 RCE 风险、~120 ms 出报告）**，直接静态解析导出的 `.pdf` / `.svg` / `.png`，吐出带坐标的 JSON 诊断 + **编号红框审计图 `audit_overlay.png`**，驱动 Coding Agent 自动迭代修图，直到分数 `>= 95` 且 `0 ERROR`！

---

## 10 秒零摩擦上手

```bash
# 0.12 秒审计任意语言导出的 PDF / SVG / PNG，并输出红框定位图
uvx --from git+https://github.com/wycjyfsy888-stack/figgate.git figgate check fig1.pdf --journal nature --overlay --strict

# 一键为 Claude Code / Cursor / Antigravity / Codex / Gemini CLI / Copilot 注入 JOURNAL.md + SKILL.md + .mcp.json
uvx --from git+https://github.com/wycjyfsy888-stack/figgate.git figgate init
```

---

## 闭环自愈实测演示

<div align="center">
  <img src="./assets/hero_demo.gif" alt="figgate 4步视觉自愈闭环动图" width="92%" />
</div>

---

## 内置 6 大顶刊官方物理规范（`JOURNAL.md`）

| `--journal` | 出版商 / 顶会 | 单栏 / 双栏宽度 | 最低印刷字号 | 最低分辨率（位图 / 线图） | 禁 Type-3 字体 |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `nature` | Springer Nature | 89.0 mm / 183.0 mm | >= 5.0 pt | 300 / 600 DPI | 是 |
| `science` | AAAS | 55.0 mm / 120.0 mm | >= 6.0 pt | 300 / 600 DPI | 是 |
| `ieee` | IEEE | 88.9 mm / 181.9 mm | >= 6.0 pt | 300 / 600 DPI | 是 |
| `neurips` | NeurIPS / ICML / ICLR | 139.7 mm / 171.45 mm | >= 6.0 pt | 300 / 300 DPI | 是 |
| `cell` | Cell Press | 85.0 mm / 174.0 mm | >= 6.0 pt | 300 / 500 DPI | 是 |
| `pnas` | PNAS | 87.0 mm / 178.0 mm | >= 6.0 pt | 300 / 600 DPI | 是 |

> **可复现准确率与耗时基准评测**：见 [`docs/BENCHMARKS.md`](./docs/BENCHMARKS.md) —— 覆盖 6 大顶刊 PDF/SVG/PNG 的 14 组实测集达到 **100.0% 缺陷检出率、0.0% 误报率**（含连续 `viridis` 热力图与 1D Colorbar 压测），对比重型 AGPL-3.0 桌面工具（如 `Tavotto`），`figgate` 以 **MIT 开源 + 零 GUI + ~120 ms CI `--strict` 门禁** 彻底降维打击。
>
> 搭配使用更佳：用 [`OptiVis-Toolkit`](https://github.com/wycjyfsy888-stack/OptiVis-Toolkit)（或 Matplotlib / R ggplot2 / MATLAB）**画图**，用 **`figgate`** 做投稿前零幻觉**质检门禁**。

---

## 开源协议与引用

本项目基于 [MIT License](./LICENSE) 开源，根目录附标准 [`CITATION.cff`](./CITATION.cff) 学术引用元数据。欢迎点亮 Star 或提 PR 贡献更多期刊规范（ACS / Elsevier / Lancet / CVPR 等）！
