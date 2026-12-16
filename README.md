<div align="center">

# ogviz

**Matplotlib figure primitives paired with a rendered-pixel and geometry gate that refuses to write a defective file.**

[![check](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml/badge.svg)](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml)
[![MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[Showcase](#showcase) · [The Gate](#the-gate) · [Quickstart](#quickstart) · [Primitives](#primitives) · [Figure Language](docs/figure-language.md) · [Gallery](examples/README.md)

</div>

---

<a id="showcase"></a>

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

## The Gate

When a pipeline regenerates figures on every run, data drift can break layout without raising an error: tick labels collide, a reference threshold disappears behind bars, stars drift off their brackets, a cropped bar axis distorts length ratios, or two series merge under colour-vision deficiency. `ogviz` renders each figure in memory, checks its rendered pixels and artist geometry against its gate rules, and raises before a defective file reaches disk.

![Side-by-side comparison of a figure rejected by the gate and the repaired version](examples/out/13_the_gate.png)

Because the gate inspects rendered artists and pixel rasters, it runs on any `matplotlib` figure, whether `ogviz` drew it or not:

```bash
OGVIZ_GUARD=1 uv run python make_figures.py            # gate every fig.savefig with no code edits
uv run python -m ogviz.qc make_figures.py --fix out/   # audit or auto-repair an existing script
uv run python -m ogviz.qc --list-checks                # list every gate, thorough, and advisory check
```

Run `uv run python -m ogviz.qc --help` for the full CLI options. From Python:

```python
import ogviz as og

og.guard(
    skip="ungrouped_thousands", extra_checks=[my_rule]
)  # process-wide waivers and custom rules
og.save(fig, out_dir, "panel", skip="text_overlaps")  # single-figure waiver
```

---

## Quickstart

```bash
uv add "ogviz @ git+https://github.com/OrenGurevitch/ogviz"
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
            ["#C9C6BB", "#8FA9C9", "#5C82B5", "#2E7CE0"],
            errors=[3.8, 3.5, 3.1, 2.7],
        )
    ],
    ["Baseline", "Variant A", "Variant B", "Combined"],
    rounded=True,
    emphasis=3,
    reference=(75.0, "target"),
    reference_side="right",
)
ax.set_yticks(og.scale_ticks(100))
ax.set_ylim(0.0, 114.0)
og.bracket_stack(ax, [(0, 3, 0.0004)], start=105.0, span=100.0)
ax.set_ylabel("Accuracy (%)")
og.style_axis_text(ax, "Method")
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
| **Bars & benchmarks** | `featured_grid()`, `benchmark_panel()`, `bar_panel()`, `mark_leaders()`, `stripe_bars()`, `group_bands()`, `group_brackets()` |
| **Imaging & slices** | `slice_panel()`, `Contour()`, `draw_contour()`, `segmentation_overlay()`, `intensity_window()`, `crop_bounds()`, `color_scale()`, `dark_style()` |
| **Violins & distributions** | `group_violins()`, `split_violins()`, `raincloud_panel()`, `estimation_panel()`, `violin_cells()`, `share_value_limits()`, `identity_colors()` |
| **Relationships & change** | `coupling_panels()`, `scatter_panel()`, `estimate_strip()`, `line_panel()`, `band_panel()`, `label_line_ends()`, `label_band_ends()`, `slopegraph()` |
| **Tables, matrices & spectra** | `table_panel()`, `effect_heatmap()`, `spectrogram()`, `reference_line()`, `reference_band()` |
| **Layout, scales & type** | `finish()`, `settle()`, `titled()`, `venue_style()`, `fit_under_header()`, `fit_titles()`, `grid_headers()`, `panel_letters()`, `inline_key()`, `grouped_legend()`, `callout_arrow()`, `scale_ticks()`, `ceiling_ticks()`, `si_ticks()`, `percent_ticks()`, `multiplier_ticks()`, `bound_value_spines()`, `format_value()`, `format_si()`, `knockout_bbox()` |
| **Gate & verification** | `save()`, `render_svg()`, `render_bytes()`, `guard()`, `audit()`, `assert_clean()`, `complaints_by_check()`, `assert_printed()`, `apca_contrast()` |

For wording, title polarity, axis/tick language, orthogonal legends, and print-size discipline beside the mechanical gate, see [docs/figure-language.md](docs/figure-language.md) (or install the agent skill at [skills/ogviz/SKILL.md](skills/ogviz/SKILL.md)).

## Development

```bash
uv run just      # lint, format, typecheck, strict tests, and regenerate examples/
uv run just ci   # read-only CI check (lint-check, format-check, typecheck, strict tests)
```

## License

MIT. See [LICENSE](LICENSE).
