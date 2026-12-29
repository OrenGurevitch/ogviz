<div align="center">

# ogviz

**Deterministic rendered-pixel, colour-math, and artist-geometry QC for Matplotlib, paired with statistical and imaging figure primitives.**

*No vision LLM. No screenshot prompts. Renders in memory and refuses to write a defective figure to disk.*

[![check](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml/badge.svg)](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml)
[![MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[Why ogviz](#why-ogviz) · [The Gate](#the-gate) · [Drop-in Usage](#drop-in-usage) · [Coding Agents](#coding-agents) · [Showcase](#showcase) · [Quickstart](#quickstart) · [Primitives](#primitives) · [Figure Language](docs/figure-language.md) · [Gallery](examples/README.md)

</div>

---

## Why ogviz

When an analysis pipeline or coding agent regenerates figures on every run, layout regressions pass without raising an error: tick labels collide, a reference threshold disappears behind bars, a cropped bar axis distorts length ratios, or two series merge under colour-vision deficiency.

Asking a vision LLM to inspect a saved JPEG is slow, stochastic, burns API tokens, and routinely misses subtle overlaps or colour-vision failures. Static source linters miss everything decided at render time (font metrics, wrapping, clipping, z-order, and alpha compositing).

`ogviz` takes the opposite approach: deterministic code, perceptual colour math, and rendered-pixel measurement before a file ever reaches disk. It executes with zero LLM calls, runs in milliseconds, and works on any Matplotlib script with a single environment variable (`OGVIZ_GUARD=1`) and zero code edits.

![Side-by-side comparison of a figure rejected by the gate and the repaired version](examples/out/13_the_gate.png)

---

<a id="the-gate"></a>

## What the Gate Catches Deterministically

`ogviz` renders the figure on an Agg canvas in memory, inspects the pixel buffer and live Matplotlib artists, and raises a structured refusal naming every failing check before writing a byte to disk.

| What breaks in real figures | How `ogviz` catches it in code and pixels |
|---|---|
| **Overlapping ink & hidden marks** | Bounding boxes filter candidate pairs; each candidate is rendered alone against the bare Agg frame (`buffer_rgba`) to count actual intersecting ink pixels (`colliding_ink`). Missing font glyphs ("tofu boxes") are caught on first render (`glyphs_must_render`), and `--thorough` checks per-artist RGB colour contribution to flag marks covered by other artists (`drawn_but_invisible`). |
| **Colour-vision, contrast & scale drift** | Linearises sRGB into LMS cone space (Viénot, Brettel & Mollon matrices) to flag legend pairs that separate for normal vision yet collapse under deuteranopia, protanopia, or tritanopia (`series_confusable_under_cvd`), alongside duplicate, indistinguishable, or too-similar legend colours (`< 0.18` perceptual separation with matching non-colour style, `ambiguous_legend`), rainbow colormaps (`non_perceptual_colormap`), and mismatched `vmin`/`vmax` across panels sharing a colourbar (`shared_colorbar_scale_mismatch`). Advisory checks add WCAG 3 APCA text contrast `Lc` (`low_text_contrast`) and Rec. 709 greyscale luminance (`series_confusable_in_greyscale`) via `--json` or `guard(advise=True)`. |
| **Distorted baselines & broken geometry** | Catches zero-grounded bars on a cropped baseline (`truncated_bar_baseline`), spines or reference thresholds hidden behind higher-z-order marks (`buried_baselines`), jittered dots inside central mean/IQR lanes (`dots_off_the_marks`), misaligned panel letters across grid rows or columns (`panel_letters_misaligned`), axis labels centred on padded headroom instead of marks (`value_label_off_its_marks`), and significance stars that touch brackets, sit closer to the upper bracket in a stack than to their own, lack spacing, shrink below panel type, or overhang bracket spans (`significance_gaps`, `unspaced_stars`, `undersized_stars`, `star_overhangs_bracket`). |
| **Typography, print scaling & stale numbers** | Flags mixed ASCII hyphens vs. Unicode minus `−` (`one_minus_sign`), ungrouped thousands while sparing years and hyphenated IDs like `sub-1007` (`ungrouped_thousands`), adjacent ticks rounding to identical strings (`duplicate_tick_labels`), panel or figure titles smaller than their axis titles or ticks (`undersized_title`), and untitled category axes (`category_axis_untitled`). Passing `venue=` with `venue_style()` enforces exact 1:1 journal column widths, printed font and stroke floors (`type_too_small`, `hairline_stroke`), and baked-in `"Figure N:"` title bans (`figure_number_in_title`). `assert_printed()` verifies that formatted numbers from a source table actually rendered on the canvas. |

Run `uv run ogviz-qc --list-checks` (or `uv run python -m ogviz.qc --list-checks`) to print every gate, `--thorough`, and advisory check along with its exact check ID.

---

<a id="drop-in-usage"></a>

## Drop-in Usage (Any Matplotlib Script)

Gate, audit, or repair any plain Matplotlib script with zero code edits and no `import ogviz`:

```bash
# Gate every fig.savefig call via a zero-overhead startup hook (zero edits, no import ogviz)
OGVIZ_GUARD=1 uv run python make_figures.py

# Audit an existing Matplotlib script via the CLI (or `python -m ogviz.qc`)
uv run ogviz-qc make_figures.py

# Add per-artist occlusion checks (renders once per candidate mark)
uv run ogviz-qc make_figures.py --thorough

# Auto-repair presentation defects into out/ and report what still needs a decision
uv run ogviz-qc make_figures.py --fix out/

# Emit structured JSON keyed by check name for CI pipelines and coding agents
uv run ogviz-qc make_figures.py --json
```

`--fix` (and `ogviz.qc.repair`) applies only presentation repairs with a single defensible answer (moving free labels off data marks, adding canvas-colour knockouts behind labels crossing gridlines, raising buried spines and thresholds, grouping default thousands ticks, and re-centring axis labels on their marks). It never moves data marks or alters axis limits, and leaves design choices to the author.

`--json` returns structured per-figure diagnostics keyed by check name, pixel overlap counts, and remaining complaints after `--fix`, so CI jobs and coding agents fix regressions from exact geometry errors rather than guessing from screenshots. Run `uv run ogviz-qc --help` for all CLI flags.

From Python, configure waivers, custom `(fig) -> list[str]` rules, venue print floors, and source-number verification directly:

```python
import ogviz as og

og.guard(skip="ungrouped_thousands", extra_checks=[my_rule])  # my_rule(fig) -> list[str]
og.save(fig, out_dir, "panel", venue="nature_double", skip="text_overlaps")
og.assert_printed(fig, ["64.2", "85.9"])  # confirm source-table values are drawn
```

<a id="coding-agents"></a>

### Use with Coding Agents

Works with **Claude Code**, **Antigravity**, **Codex**, **Cursor**, and **Gemini CLI**. Copy [skills/ogviz/SKILL.md](skills/ogviz/SKILL.md) into your agent's skills directory (for example `~/.claude/skills/ogviz/SKILL.md`, `~/.gemini/config/skills/ogviz/SKILL.md`, `~/.codex/skills/ogviz/SKILL.md`, or `~/.cursor/skills/ogviz/SKILL.md`):

```bash
mkdir -p ~/.claude/skills/ogviz
curl -fsSL https://raw.githubusercontent.com/OrenGurevitch/ogviz/main/skills/ogviz/SKILL.md \
  -o ~/.claude/skills/ogviz/SKILL.md
```

Then let the agent run your plotting script under `OGVIZ_GUARD=1` or `ogviz-qc make_figures.py --json`. Every failing check returns the exact check name, offending artist or pixel overlap count, and concrete fix so the agent repairs layout regressions directly in code instead of looping on screenshots.

---

<a id="showcase"></a>

## Showcase

Every plate below is generated by `examples/` and passes the full gate on CI.

![Asymmetric 2+3 Nature double-column plate built with FigureCanvas](examples/out/25_magazine_canvas.png)

![Four-method bar template with highlighted leaders and interval whiskers](examples/out/19_bar_template.png)

![Dark imaging plate showing grayscale underlay, diverging quantitative field maps, smooth region-of-interest contours, and horizontal colour scale](examples/out/22_quantitative_slices.png)

<p align="center">
  <img src="examples/out/23_segmentation_overlays.png" width="45.9%" alt="Qualitative segmentation true-positive, false-negative, and false-positive overlays on dark imaging plates">&nbsp;
  <img src="examples/out/21_blocks_and_conditions.png" width="52.1%" alt="Paired blocks and condition-average violins sharing a scale">
</p>
<p align="center">
  <img src="examples/out/20_condition_bars.png" width="47.5%" alt="Condition bars with range-framed spines and contrast brackets">&nbsp;
  <img src="examples/out/03_violin_grid.png" width="50.3%" alt="Multi-panel repeated-measures violin grid">
</p>
<p align="center">
  <img src="examples/out/12_coupling_panels.png" width="55.4%" alt="Pairwise scatters over a shared correlation forest strip">&nbsp;
  <img src="examples/out/16_comparison_table.png" width="42.4%" alt="Model-card benchmark table rendered in house typography">
</p>
<p align="center">
  <img src="examples/out/09_metric_grid.png" width="49.0%" alt="Eight-panel direction-aware benchmark bar grid">&nbsp;
  <img src="examples/out/05_split_violins.png" width="48.6%" alt="Paired split violins sharing a central spine">
</p>

<p align="right"><a href="examples/README.md"><b>Browse the full gallery in <code>examples/</code> →</b></a></p>

---

## Quickstart

```bash
uv add "ogviz @ git+https://github.com/OrenGurevitch/ogviz"
# or: pip install "git+https://github.com/OrenGurevitch/ogviz"
```

Requires Python ≥ 3.12 and matplotlib ≥ 3.10.

```python
import matplotlib.pyplot as plt

import ogviz as og

og.use_house_style()
fig, ax = plt.subplots(figsize=(8.2, 5.6))
og.bar_panel(
    ax,
    [
        og.Series(
            "Accuracy",
            [64.2, 71.8, 76.5, 85.9],
            ["#9BA3AE", "#7B9BC4", "#4E7EBC", "#2E7CE0"],
            errors=[3.8, 3.5, 3.1, 2.7],
        )
    ],
    ["Baseline", "Variant A", "Variant B", "Combined"],
    rounded=True,
    emphasis=3,
)
ax.set_yticks(og.scale_ticks(100))
ax.set_ylim(0.0, 114.0)
og.bracket_stack(ax, [(0, 3, 0.0004)], start=105.0, span=100.0)
ax.set_ylabel("Accuracy (%)")
og.style_axis_text(ax, "Method", text=og.LARGE_AXIS_TEXT)
og.finish(fig, "Accuracy by method", subtitle="mean and 95% interval across 120 cases")
og.save(fig, "figures", "accuracy")
```

<p align="center">
  <img src="examples/out/00_quickstart.png" width="660" alt="Accuracy by method bar plot">
</p>

---

## Primitives

| Surface | Top-level imports |
|---|---|
| **Bars & benchmarks** | `featured_grid()`, `benchmark_panel()`, `bar_panel()`, `Series()`, `mark_leaders()`, `stripe_bars()`, `group_bands()`, `group_brackets()`, `bracket_stack()`, `significance_row()`, `spaced_stars()`, `multiplicity_ladder()` |
| **Imaging & slices** | `slice_panel()`, `Contour()`, `draw_contour()`, `segmentation_overlay()`, `intensity_window()`, `crop_bounds()`, `color_scale()`, `dark_style()`, `use_dark_style()` |
| **Violins & distributions** | `group_violins()`, `split_violins()`, `raincloud_panel()`, `estimation_panel()`, `violin_cells()`, `share_value_limits()`, `identity_colors()` |
| **Relationships & change** | `coupling_panels()`, `scatter_panel()`, `estimate_strip()`, `line_panel()`, `band_panel()`, `label_line_ends()`, `label_band_ends()`, `slopegraph()` |
| **Tables, matrices & spectra** | `table_panel()`, `effect_heatmap()`, `spectrogram()`, `reference_line()`, `reference_band()` |
| **Layout, scales & type** | `FigureCanvas()`, `use_house_style()`, `use_venue_style()`, `venue_style()`, `use_reproducible_svg()`, `finish()`, `settle()`, `titled()`, `style_axis_text()`, `fit_under_header()`, `fit_titles()`, `grid_headers()`, `panel_letters()`, `inline_key()`, `grouped_legend()`, `callout_arrow()`, `value_ticks()`, `scale_ticks()`, `ceiling_ticks()`, `grouped_ticks()`, `settle_corner_tick()`, `si_ticks()`, `percent_ticks()`, `multiplier_ticks()`, `bound_value_spines()`, `format_value()`, `format_si()`, `knockout_bbox()` |
| **Gate, colour & verification** | `save()`, `render_svg()`, `render_bytes()`, `guard()`, `audit()`, `assert_clean()`, `complaints_by_check()`, `assert_printed()`, `glyphs_must_render()`, `indistinguishable_series()`, `separated_from()`, `worst_separation()`, `apca_contrast()`, `luminance()` |

For the editorial choices that sit beside the mechanical gate (title polarity, plain axis and tick language, orthogonal legends, and 1:1 print scaling), see [docs/figure-language.md](docs/figure-language.md). To give coding agents both the figure-language rules and the deterministic QC loop, install the skill at [skills/ogviz/SKILL.md](skills/ogviz/SKILL.md).

## Development

```bash
uv run just      # lint, format, typecheck, strict tests, and regenerate examples/
uv run just ci   # read-only CI check (lint-check, format-check, typecheck, strict tests)
```

## License

MIT. See [LICENSE](LICENSE).
