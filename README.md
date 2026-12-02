<div align="center">

# ogviz

**Publication-grade `matplotlib` figures, paired with a 27-check pixel and geometry gate that refuses to write a broken file.**

[![check](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml/badge.svg)](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml)
![Python ≥ 3.12](https://img.shields.io/badge/python-%E2%89%A5%203.12-blue)
![matplotlib ≥ 3.10](https://img.shields.io/badge/matplotlib-%E2%89%A5%203.10-blue)
[![MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[Showcase](#showcase) · [The Gate](#the-gate) · [Quickstart](#quickstart) · [Primitives](#primitives) · [Full Gallery (22 plates)](examples/README.md)

</div>

---

<a id="showcase"></a>

![](examples/out/19_bar_template.png)

![](examples/out/21_blocks_and_conditions.png)

<table>
<tr>
<td width="49%"><img src="examples/out/20_condition_bars.png" width="100%" alt="Condition bars with range-framed spines and contrast brackets"></td>
<td width="51%"><img src="examples/out/03_violin_grid.png" width="100%" alt="Multi-panel repeated-measures violin grid"></td>
</tr>
<tr>
<td width="57%"><img src="examples/out/12_coupling_panels.png" width="100%" alt="Pairwise scatters over a shared correlation forest strip"></td>
<td width="43%"><img src="examples/out/16_comparison_table.png" width="100%" alt="Model-card benchmark table rendered in house typography"></td>
</tr>
<tr>
<td width="50%"><img src="examples/out/09_metric_grid.png" width="100%" alt="Eight-panel direction-aware benchmark bar grid"></td>
<td width="50%"><img src="examples/out/05_split_violins.png" width="100%" alt="Paired split violins sharing a central spine"></td>
</tr>
</table>

<p align="right"><a href="examples/README.md"><b>Browse all 22 rendered plates in <code>examples/</code> →</b></a></p>

---

## The Gate

When a pipeline regenerates dozens of figures on every run, data drift eventually breaks one in silence: tick labels collide, a reference threshold disappears behind bars, stars drift off their brackets, a cropped bar axis distorts length ratios, or two series collapse into one colour under colour-vision deficiency. `ogviz` renders every figure in memory, checks rendered pixels and artist geometry against **27 rules**, and raises before a defective file reaches disk.

![](examples/out/13_the_gate.png)

Because the gate inspects rendered artists and pixel rasters, it works on **any** `matplotlib` figure, whether `ogviz` drew it or not:

```bash
OGVIZ_GUARD=1 python make_figures.py                         # gate every fig.savefig with zero code edits
uv run python -m ogviz.qc scripts/make_figures.py --fix out/ # audit or auto-repair an existing script
uv run python -m ogviz.qc --list-checks                      # print all 27 gate + 4 optional checks
```

```python
ogviz.guard(skip="ungrouped_thousands", extra_checks=[my_rule])  # process-wide waivers and custom rules
save(fig, out_dir, "panel", skip="text_overlaps")                # single-figure waiver
```

---

## Quickstart

```bash
uv add "ogviz @ git+https://github.com/OrenGurevitch/ogviz"
```

Requires Python ≥ 3.12 and matplotlib ≥ 3.10.

<table>
<tr>
<td width="56%" valign="top">

```python
import matplotlib.pyplot as plt

from ogviz import (
    Series,
    bar_panel,
    bracket_stack,
    finish,
    save,
    scale_ticks,
    style_axis_text,
    use_house_style,
)

use_house_style()
fig, ax = plt.subplots(figsize=(8.2, 5.6))
bar_panel(
    ax,
    [
        Series(
            "Accuracy",
            [64.2, 71.8, 76.5, 85.9],
            ["#C9C6BB", "#8FA9C9", "#5C82B5", "#2E7CE0"],
            errors=[3.8, 3.5, 3.1, 2.7],
        ),
    ],
    ["Baseline", "Variant A", "Variant B", "Combined"],
    rounded=True,
    emphasis=3,
    reference=(75.0, "target"),
    reference_side="right",
)
ax.set_yticks(scale_ticks(100))
ax.set_ylim(0.0, 114.0)
bracket_stack(
    ax,
    [(0, 3, 0.0004)],
    start=105.0,
    span=100.0,
)
ax.set_ylabel("Accuracy (%)")
style_axis_text(ax, "Method")
finish(
    fig,
    "Accuracy by method",
    subtitle="mean and 95% interval across 120 cases",
)
save(fig, "figures", "accuracy")
```

</td>
<td width="44%" valign="middle">
<img src="examples/out/00_quickstart.png" width="100%" alt="Accuracy by method bar plot">
</td>
</tr>
</table>

---

## Primitives

| Surface | Top-level imports |
|---|---|
| **Bars & benchmarks** | `featured_grid()`, `benchmark_panel()`, `bar_panel()`, `mark_leaders()`, `stripe_bars()`, `group_bands()` |
| **Violins & distributions** | `group_violins()`, `split_violins()`, `violin_cells()`, `share_value_limits()`, `identity_colors()` |
| **Relationships & change** | `coupling_panels()`, `scatter_panel()`, `estimate_strip()`, `line_panel()`, `label_line_ends()`, `slopegraph()` |
| **Tables, matrices & spectra** | `table_panel()`, `effect_heatmap()`, `spectrogram()`, `reference_line()`, `reference_band()` |
| **Layout, scales & type** | `finish()`, `settle()`, `titled()`, `fit_under_header()`, `fit_titles()`, `panel_letters()`, `scale_ticks()`, `ceiling_ticks()`, `bound_value_spines()`, `format_value()` |
| **Gate & verification** | `save()`, `guard()`, `audit()`, `assert_clean()`, `complaints_by_check()`, `assert_printed()` |

**Development:** `uv run just` runs lint, format, typecheck, tests, and regenerates all 22 plates in [`examples/`](examples/README.md) (`uv run just ci` for the read-only CI gate). MIT license.
