<!-- generated from README.md.in by generate_readme.py — do not edit -->
# ogviz

[![check](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml/badge.svg)](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml)
![Python ≥ 3.12](https://img.shields.io/badge/python-%E2%89%A5%203.12-blue)
![matplotlib ≥ 3.10](https://img.shields.io/badge/matplotlib-%E2%89%A5%203.10-blue)
[![MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Deterministic `matplotlib` figure primitives and an automated pixel-and-geometry build gate for
projects that generate scientific figures at scale.

When a script draws two figures, you inspect them by eye. When a codebase regenerates dozens on
every run, data drift breaks one silently: tick labels collide, a threshold disappears behind bars,
a significance star lands closer to a neighbour's bracket than its own, a cropped bar axis distorts
length ratios, or two series collapse into one colour under colour-vision deficiency. `ogviz`
renders every figure into memory, measures the actual pixels and artist geometry against
27 structural checks, and raises instead of writing a defective file. Statistics,
group colours, and units stay yours; typography, layout geometry, and quality enforcement belong to
the build.

![A bar chart the gate refused with each defect numbered, the same numbers drawn so they pass, and one card per check that complained](examples/out/13_the_gate.png)

<sub><b>0</b> Refused vs. accepted on the same five numbers, with every card below generated live from
<code>complaints_by_check</code>.</sub>

**Contents:** [Install](#install) · [Quickstart](#quickstart) ·
[Audit existing figures](#audit-existing-figures) ·
[Waiving and extending checks](#waiving-and-extending-checks) ·
[Find the helper](#find-the-helper) · [Gallery](#gallery) ·
[Every check](#every-check) · [Development](#development)

## Install

```bash
uv add "ogviz @ git+https://github.com/OrenGurevitch/ogviz"
```

```bash
pip install "ogviz @ git+https://github.com/OrenGurevitch/ogviz"
```

Requires Python ≥ 3.12 and matplotlib ≥ 3.10. Pin a commit (`...ogviz@<commit>`) when figure output
must stay byte-reproducible across builds.

## Quickstart

`examples/quickstart.py` is pasted here by `generate_readme.py` and executed on every build as
plate **0A**:

```python
import matplotlib.pyplot as plt
import numpy as np

from ogviz import (
    finish,
    group_violins,
    save,
    style_axis_text,
    use_house_style,
)

rng = np.random.default_rng(0)
control = rng.normal(10.0, 2.0, 40)  # your data: one array per group
treated = rng.normal(12.0, 1.8, 40)

use_house_style()
fig, ax = plt.subplots(figsize=(7, 8))
group_violins(
    ax,
    [  # where on the axis, the values, fill colour, edge colour
        (0.0, control, "#EFA607", "#AC7805"),
        (1.0, treated, "#14A97C", "#0E7A59"),
    ],
    comparisons=[(0.0, 1.0, 0.003)],  # the two positions, and YOUR p-value
)
ax.set_xticks([0, 1], ["Control", "Treated"])
style_axis_text(ax, "Group")  # the gate refuses group names with no axis title
ax.set_ylabel("Measurement (units)")
finish(fig, "Two groups", subtitle="invented sample, n = 40 per group")
save(fig, "figures", "two_groups")  # runs the gate, then writes figures/two_groups.png and .svg
```

<img src="examples/out/00_quickstart.png" width="420" alt="Two violins with a significance bracket, the output of the quickstart">

<sub><b>0A</b> Output of <code>examples/quickstart.py</code></sub>

Four rules that govern how the pieces fit together:

- **`save` settles layout, runs the gate, writes atomically, and closes the figure.** A name may
  include a subfolder (`"panels/a"`), `by_format=True` separates `png/` and `svg/`, `crop=False`
  preserves exact canvas dimensions, and `reproducible_metadata` strips timestamps so unchanged
  figures produce zero git diff.
- **`finish` runs the header, panel layout, and source note in the one order that works.** Under the
  hood, `titled` returns the bottom of the header in figure coordinates, `fit_under_header` fits the
  axes beneath it, and `caption` reserves a footer row below them.
- **`use_house_style()` runs once per process.** To keep your own font stack and adopt only the
  palette, line weights, and grid rules, call `use_house_ink()`. Pass `page=PAPER_WHITE` when
  compositing onto a pure-white manuscript page instead of the default warm off-white.
- **Category axes must state what their categories are.** `style_axis_text(ax, "Group")` sets the
  title; the gate refuses unlabelled category names.

## Audit existing figures

Because the gate inspects rendered artists and pixel rasters, it works on **any** `matplotlib`
figure — whether `ogviz` drew it or not:

| Workflow | Command or call | Effect |
|---|---|---|
| Standalone figure script | `python -m ogviz.qc scripts/make_figures.py` | Runs under Agg, audits every open figure, prints complaints, exits `1` on failure |
| Zero-edit CI / build | `OGVIZ_GUARD=1 python make_figures.py` | Intercepts every `fig.savefig`; refuses to write a failing figure |
| Python test or script | `import ogviz; ogviz.guard()` | Enables the same `savefig` gate from Python (`mode="warn"` logs without raising) |

```bash
uv run python -m ogviz.qc mypackage.figures:build_panel   # callable returning Figure(s)
uv run python -m ogviz.qc scripts/make_figures.py         # script leaving figures open
uv run python -m ogviz.qc scripts/make_figures.py --fix out/
uv run python -m ogviz.qc --list-checks
```

`--fix` (`ogviz.qc.repair`) applies deterministic, presentation-only repairs — sliding a label off a
line, adding a page-colour knockout over a gridline, raising a buried spine or threshold, grouping
thousands on default ticks — and exits non-zero if any structural defect remains. `save` and
`guard()` also reject missing glyphs (tofu boxes) in the resolved font.

Programmatic entry points: `audit(fig)` returns a list of complaint strings, `assert_clean(fig)`
raises on any, and `complaints_by_check(fig)` maps each check name to its findings.

## Waiving and extending checks

When a check fails, the exception states the exact defect, names the check that caught it, and shows
how to waive that single rule when an exception is deliberate:

```text
AssertionError: figure QC:
  - the x axis carries category names and no title; set one with `style_axis_text(ax, "Method")`
  raised by: category_axis_untitled
  fix the figure, or waive a check for it by name: skip='category_axis_untitled'
```

Waivers are scoped by check name, and unknown check names raise immediately so stale waivers never
hide behind a rename:

```python
save(fig, out_dir, "table", skip="text_overlaps")            # waive on one figure
audit(fig, skip=["text_overlaps", "unused_value_headroom"])  # waive several
save(fig, out_dir, "custom", extra_checks=[my_domain_rule])  # plug project checks into the gate
ogviz.guard(skip="ungrouped_thousands", extra_checks=[...])  # process-wide
```

## Find the helper

| Goal | Call |
|---|---|
| Title, lay out, and caption a figure in one step | `finish(fig, title, subtitle=..., note=...)` |
| Separate `png/` and `svg/` into sibling directories | `save(..., by_format=True)` |
| Lock exact canvas size across a figure set | `save(..., crop=False)` with `required_margins(fig)` |
| Run layout settle passes before a custom `savefig` | `settle(fig)`, then `assert_clean(fig)` |
| Inspect every layout adjustment `save` made | `save(..., settled=print)` |
| Format numbers with grouped thousands and true minus (`−`) | `format_value(x, signed=True)`, `typeset(text)` |
| Choose consistent decimal places across a row of means | `row_decimals(values)` |
| Group thousands on default ticks or pick round ticks | `grouped_ticks(ax, "y")`, `value_ticks(ax)` |
| Stop ticks cleanly at a bounded scale or data ceiling | `scale_ticks(100)`, `ceiling_ticks(high)` |
| Trim the value spine where the scale ends (range frame) | `bound_value_spines(fig)` (automatic in `save`) |
| Label lines directly at their right-hand ends | `label_line_ends(ax, lines)` |
| Letter multi-panel figures (`A, B, C` or `a, b, c`) | `panel_letters(axes, letters="abc...")` |
| Size panel titles together so the longest one fits | `fit_titles(fig, axes)` |
| Add a threshold line or shaded reference band | `reference_line(ax, value, "target")`, `reference_band(ax, low, high)` |
| Tag custom artists as reference lines or backdrops | `mark(artist, "reference")`, `mark(artist, "backdrop")` |
| Verify printed canvas numbers match a results table | `assert_printed(fig, expected_strings)` |
| Adopt house ink and rules while keeping custom fonts | `use_house_ink()` |
| Salt deterministic SVG element IDs per project | `use_house_style(svg_salt="my-project")` |
| Pick a next colour safe under colour-vision deficiency | `separated_from(taken_colours)` |
| Draw paired scatters over a shared forest-plot strip | `scatter_panel(ax, Leg(...))`, `estimate_strip(ax, [...], limits=...)` |

## Gallery

`uv run just figures` renders every plate below from synthetic, fixed-seed generators in
`examples/data.py`. Each function in `examples/__main__.py` is written as a minimal, copyable
specification, and every plate is indexed (`1A`–`6B`) for reference.

### 1 · Group comparisons

![](examples/out/03_violin_grid.png)

<sub><b>1A</b> <code>group_violins</code> in a 2×2 repeated-measures grid: kernel body, cohort-coloured
observations, interquartile bar, mean tick, median dot, printed means, and significance brackets
where <i>p</i> &lt; 0.05. Each value spine ends at the top of its scale so brackets sit in unscaled
headroom.</sub>

<table>
<tr>
<td width="43%"><img src="examples/out/01_two_group_violin.png" width="100%"><br><sub><b>1B</b> Two groups in a single call</sub></td>
<td width="57%"><img src="examples/out/05_split_violins.png" width="100%"><br><sub><b>1C</b> <code>split_violins</code>: paired measurements sharing a central spine</sub></td>
</tr>
<tr>
<td width="43%"><img src="examples/out/04_violin_grid_tall.png" width="100%"><br><sub><b>1D</b> Six heterogeneous metrics across three repeated stages</sub></td>
<td width="57%"><img src="examples/out/02_display_units.png" width="100%"><br><sub><b>1E</b> <code>display_scale</code>: stored in ppm, printed in ppb with matching means</sub></td>
</tr>
</table>

### 2 · Bar templates

![](examples/out/19_bar_template.png)

<sub><b>2A</b> <code>featured_grid</code> + <code>benchmark_panel</code>: two headline panels over six supporting
metrics. Each method keeps its hue; leaders (and statistical ties under your rule) render at full
saturation with a dark outline while non-leaders fade toward the page.</sub>

![](examples/out/20_condition_bars.png)

<sub><b>2B</b> Four measures across three conditions: synchronized panel titles via <code>fit_titles</code>,
data-bounded ticks (<code>ceiling_ticks</code>, <code>scale_ticks</code>), and contrast brackets above an unscaled
headroom gap.</sub>

![](examples/out/09_metric_grid.png)

<sub><b>2C</b> Eight-panel benchmark grid with direction-aware leader emphasis (higher-is-better scores
beside lower-is-better errors)</sub>

### 3 · Relationships and change

![](examples/out/12_coupling_panels.png)

<sub><b>3A</b> <code>coupling_panels</code>: pairwise scatters with within-group and pooled trends above a
shared-scale <code>estimate_strip</code> forest plot showing rank correlations and 95% intervals.</sub>

<table>
<tr>
<td width="54%"><img src="examples/out/11_effort_curves.png" width="100%"><br><sub><b>3B</b> <code>line_panel</code> + <code>broken_zero</code> + <code>label_line_ends</code>: direct end-labelling with no legend lookup</sub></td>
<td width="46%"><img src="examples/out/15_slopegraph.png" width="100%"><br><sub><b>3C</b> <code>slopegraph</code>: joint collision-free end labels across ordered stages</sub></td>
</tr>
</table>

### 4 · Matrices and tables

<table>
<tr>
<td width="46%"><img src="examples/out/14_effect_heatmap.png" width="100%"><br><sub><b>4A</b> <code>effect_heatmap</code>: zero-centred diverging scale, luminance-adaptive cell ink, and explicit missing cells</sub></td>
<td width="54%"><img src="examples/out/16_comparison_table.png" width="100%"><br><sub><b>4B</b> <code>table_panel</code>: publication table rendered in house typography with row highlights and caption</sub></td>
</tr>
</table>

### 5 · Specialized bars

<table>
<tr>
<td width="47%"><img src="examples/out/07_bars_with_reference.png" width="100%"><br><sub><b>5A</b> <code>bar_panel</code> with asymmetric intervals and a haloed reference threshold</sub></td>
<td width="53%"><img src="examples/out/17_controlled_comparison.png" width="100%"><br><sub><b>5B</b> Non-uniform category spacing, fair-comparison backdrop, and multi-row axis hierarchy</sub></td>
</tr>
<tr>
<td width="39%"><img src="examples/out/08_grouped_bars.png" width="100%"><br><sub><b>5C</b> Signed grouped bars with sign-aware label placement outside error caps</sub></td>
<td width="61%"><img src="examples/out/10_horizontal.png" width="100%"><br><sub><b>5D</b> <code>orientation="horizontal"</code> across violins and signed bars</sub></td>
</tr>
</table>

### 6 · Spectra

<table>
<tr>
<td width="46%"><img src="examples/out/06_power_spectrum.png" width="100%"><br><sub><b>6A</b> Log–log power spectral density with geometric-mean ribbons and shaded physiological bands</sub></td>
<td width="54%"><img src="examples/out/18_stft_spectrogram.png" width="100%"><br><sub><b>6B</b> <code>spectrogram</code>: Short-Time Fourier Transform with explicit decibel floor</sub></td>
</tr>
</table>

## Every check

**27** checks run in the default build gate, one deeper pixel check runs under
`--thorough`, and three advisory checks report layout pressure without failing builds. Pass any
check's name to `skip=` when a figure intentionally departs from that rule.

<details>
<summary><b>All checks</b> (generated from <code>ogviz.qc</code>)</summary>

| Check | Tier | What it reports |
|---|---|---|
| `text_overlaps` | gate | Text pairs sitting so close on one row that they read as a single word. |
| `panels_disagree_about_ticks` | gate | Panels on one value scale must carry the same value ticks. |
| `layout_not_applied` | gate | A figure whose layout engine declined, and which is therefore on default margins. |
| `value_label_off_its_marks` | gate | An axis label centred on the axes box rather than on the marks it names. |
| `unused_value_headroom` | gate | A value axis running well past everything on the panel, with nothing using the room. |
| `series_confusable_under_cvd` | gate | Legend entries that separate for normal vision and merge under colour-vision deficiency. |
| `ambiguous_legend` | gate | Legend entries a reader with normal vision cannot map uniquely back to the plot. |
| `rows_outside_their_panel` | gate | A printed mean must land between the frame and the marks it belongs to. |
| `mean_rows_unaligned` | gate | Panels sharing a value scale must print their means on one line, at one size. |
| `ticks_in_the_headroom` | gate | A value tick above every mark on the panel, in the space reserved for brackets. |
| `colliding_ink` | gate | Artists that genuinely share pixels, decided by the renderer rather than by their boxes. |
| `text_over_data` | gate | Labels sitting on the marks, and labels crossing a gridline with nothing behind them. |
| `overflowing_text` | gate | Any text wider than the canvas it sits on, wherever it lives. |
| `clipped_artists` | gate | Artists that fall outside their axes and will be silently cropped. |
| `text_off_canvas` | gate | Any label whose ink leaves the page. |
| `text_wider_than_its_panel` | gate | Any label an axes owns that is wider than the axes itself. |
| `text_hidden_behind_knockouts` | gate | Labels painted over by another label's opaque knockout box. |
| `significance_gaps` | gate | Every star must sit the same distance above its own bracket, and never on it. |
| `stack_spacing` | gate | Stacked brackets must be even, and further apart than a star is from its own line. |
| `dots_off_the_marks` | gate | No jittered point may sit on the central marks it is there to leave readable. |
| `buried_baselines` | gate | A spine or a threshold must not be covered by the marks it is there to be read against. |
| `truncated_bar_baseline` | gate | Bars grounded at zero whose value axis has cropped zero off the panel. |
| `one_minus_sign` | gate | Every negative number in a figure must use the same glyph for its sign. |
| `ungrouped_thousands` | gate | Numbers of a thousand and up printed without a separator. |
| `duplicate_tick_labels` | gate | Two adjacent in-view ticks on a numeric scale printing the exact same number. |
| `grid_warnings` | gate | What a grid's shape will cost, for a figure `panel_grid` built. |
| `category_axis_untitled` | gate | A bar or violin panel whose names sit on an axis that has no title. |
| `drawn_but_invisible` | `--thorough` | Marks that would draw something and are covered by something else. |
| `dead_space` | advisory | Advisory notes about space the figure is not using. Never fails a build. |
| `type_too_small` | advisory | Text too small to read once the figure is placed. Advisory. |
| `header_crowds_the_panels` | advisory | A figure header sitting closer to the panels' own text than reads as deliberate. |

</details>

## Development

`uv run just` runs the full local gate: lints, formats, type-checks, runs the test suite under
`DeprecationWarning` promotion, regenerates all 21 gallery figures, and rebuilds `README.md`.
`uv run just ci` runs the read-only verification suite exercised on Linux across `matplotlib` 3.10
and 3.11.

<details>
<summary><b>Module tree</b> — generated with <a href="https://github.com/yberreby/pypatree">pypatree</a></summary>

```text
ogviz
├── color
│   ├── indistinguishable_series(colors: dict[str, str], *, threshold: float) -> list[str]
│   ├── separated_from(taken: Iterable[str], *, threshold: float, near: str | None) -> str
│   ├── separation(first: str, second: str, deficiency: Deficiency | None) -> float
│   ├── simulate(...) -> ...
│   └── worst_separation(color: str, taken: Iterable[str]) -> float
├── guard
│   ├── FigureQuality(*args, **kwargs)
│   ├── FigureRejectedError(*args, **kwargs)
│   ├── gate_already_run() -> Iterator[None]
│   ├── guard(...) -> ...
│   ├── guard_from_environment() -> bool
│   ├── guarded(**settings: object) -> Iterator[None]
│   ├── is_guarded() -> bool
│   └── unguard() -> None
├── layout
│   ├── axis
│   │   ├── bound_value_spines(fig: Figure) -> list[str]
│   │   ├── drawn_value_extent(...) -> ...
│   │   ├── marks_span_px(ax: Axes, *, along: int) -> tuple[float, float] | None
│   │   ├── settle_axis_labels(fig: Figure, *, drift: float) -> list[str]
│   │   └── ticks_over_data(...) -> ...
│   ├── axis_text
│   │   ├── AxisText(category_tick: float, value_tick: float, category_title: float) -> None
│   │   └── style_axis_text(...) -> ...
│   ├── bounds
│   │   ├── figure_levels(fig: Figure | SubFigure) -> list[Figure | SubFigure]
│   │   ├── figure_text(...) -> ...
│   │   ├── panel_prefix(fig: Figure, ax: Axes) -> str
│   │   ├── panel_text(ax: Axes, *, ticks: bool, legend: bool) -> Iterator[Text]
│   │   ├── text_off_canvas(fig: Figure) -> list[str]
│   │   └── text_wider_than_its_panel(fig: Figure) -> list[str]
│   ├── caption
│   │   ├── caption(...) -> ...
│   │   ├── longest_unbreakable(text: str, size: float) -> float
│   │   └── overflowing_text(fig: Figure) -> list[str]
│   ├── ceilings
│   │   ├── ceiling_ticks(high: float, *, bins: int) -> list[float]
│   │   └── scale_ticks(ceiling: float, *, max_ticks: int) -> list[float]
│   ├── collision
│   │   ├── MarkCloud(*args, **kwargs)
│   │   ├── PanelMarks(*args, **kwargs)
│   │   ├── annotate_clear(...)
│   │   ├── artist_reaches_box(artist: Artist, box: Bbox, *, pad_px: float) -> bool
│   │   ├── clear_position(...) -> ...
│   │   ├── data_paths(ax: Axes) -> list[tuple[Path, bool]]
│   │   ├── data_points(ax: Axes) -> list[MarkCloud]
│   │   ├── decoration_ids(ax: Axes) -> set[int]
│   │   ├── hits_data(ax: Axes, box: Bbox, *, padding: float, marks: PanelMarks | None) -> int
│   │   ├── hits_decoration(ax: Axes, box: Bbox, *, padding: float) -> int
│   │   ├── labels_crossing_a_rule(...) -> ...
│   │   ├── labels_on_the_marks(fig: Figure) -> list[tuple[Axes, Text, int]]
│   │   ├── line_points(line: Line2D) -> NDArray[np.float64]
│   │   ├── point_offsets(collection: Collection) -> NDArray[np.float64] | None
│   │   ├── quoted(text: str) -> str
│   │   ├── text_box(text: Text) -> Bbox
│   │   └── text_over_data(fig: Figure) -> list[str]
│   ├── density
│   │   ├── Density(...) -> ...
│   │   ├── Margins(left: float, right: float, bottom: float, top: float) -> None
│   │   ├── data_ink_mask(fig: Figure, ax: Axes) -> NDArray[np.bool_]
│   │   ├── dead_space(fig: Figure) -> list[str]
│   │   ├── figure_margins(fig: Figure, *, tolerance: int) -> Margins | None
│   │   ├── ink_mask(fig: Figure, *, tolerance: int) -> NDArray[np.bool_]
│   │   ├── measure(fig: Figure) -> Density
│   │   ├── panel_emptiness(fig: Figure, ax: Axes) -> dict[str, float]
│   │   ├── required_margins(figures: Iterable[Figure], *, pad: float) -> Margins
│   │   └── trim_margins(fig: Figure, *, pad_px: float) -> bool
│   ├── finish
│   │   └── finish(...) -> ...
│   ├── frame
│   │   ├── baseline(ax: Axes, *, axis: "Literal[x, y]", linewidth: float, color: str) -> None
│   │   ├── color_scale(...) -> ...
│   │   ├── hairline_grid(ax: Axes, *, axis: "Literal[x, y]") -> None
│   │   ├── is_color_scale(ax: Axes) -> bool
│   │   ├── label_rows(...) -> ...
│   │   ├── legend_pill(target: Axes | Figure, **kwargs: object) -> Legend
│   │   ├── pill_frame(legend: Legend) -> Legend
│   │   └── zero_baseline(...) -> ...
│   ├── header
│   │   ├── fit_under_header(...) -> ...
│   │   ├── panel_left_edge(fig: Figure) -> float
│   │   ├── room_below(fig: Figure, bottom: float, *, keep_panels: bool) -> float
│   │   ├── settle_header(fig: Figure) -> list[str]
│   │   └── titled(...) -> ...
│   ├── ink
│   │   ├── artist_ink(fig: Figure, artist: Artist, *, others: list[Artist] | None)
│   │   ├── exact_overlaps(...) -> ...
│   │   ├── hidden_artists(fig: Figure, artists: list[Artist], *, showing: float) -> list[int]
│   │   └── visible_contribution(...) -> ...
│   ├── overlap
│   │   ├── assert_no_text_overlap(fig: Figure, *, min_gap: float) -> None
│   │   ├── assert_nothing_clipped(fig: Figure) -> None
│   │   ├── clipped_artists(fig: Figure) -> list[str]
│   │   ├── drawn_tick_labels(ax: Axes) -> list[Text]
│   │   ├── opaque_backing(text: Text) -> Bbox | None
│   │   ├── text_hidden_behind_knockouts(fig: Figure) -> list[str]
│   │   └── text_overlaps(fig: Figure, *, min_gap: float) -> list[str]
│   ├── panels
│   │   ├── grid_warnings(fig: Figure) -> list[str]
│   │   ├── panel_grid(...) -> ...
│   │   ├── panel_row(...) -> ...
│   │   ├── rows_that_fit(...) -> ...
│   │   ├── settle_caption(fig: Figure, *, gap_px: float) -> bool
│   │   ├── text_width_points(text: str, fontsize: float, *, family: str | None) -> float
│   │   ├── width_for_bars(count: int, *, minimum: float, per_bar: float) -> float
│   │   ├── wrap_to_panel(ax: Axes, text: str, fontsize: float, *, fraction: float) -> list[str]
│   │   └── wrap_to_width(text: str, width_points: float, fontsize: float) -> list[str]
│   ├── raster
│   │   ├── frame_rgb(fig: Figure) -> NDArray[np.int16]
│   │   └── ink_of(frame: NDArray[np.int16], *, tolerance: int) -> NDArray[np.bool_]
│   ├── render
│   │   ├── attach_canvas(fig: Figure) -> None
│   │   ├── ensure_rendered(fig: Figure) -> None
│   │   ├── one_render(fig: Figure) -> Iterator[None]
│   │   └── render_now(fig: Figure) -> None
│   ├── stacking
│   │   ├── place_end_labels(...) -> ...
│   │   └── stack_without_overlap(...) -> ...
│   ├── ticks
│   │   ├── auto_decimals(value: float) -> int
│   │   ├── format_value(...) -> ...
│   │   ├── group_thousands(text: str) -> str
│   │   ├── grouped_ticks(ax: Axes, axis: "Literal[x, y]") -> bool
│   │   ├── groups_its_ticks(panel: Callable[P, R]) -> Callable[P, R]
│   │   ├── round_ticks(low: float, high: float, count: int) -> list[float]
│   │   ├── row_decimals(values: Iterable[float], *, scale: float) -> int
│   │   ├── settle_corner_tick(ax: Axes) -> bool
│   │   ├── typeset(text: str) -> str
│   │   └── value_ticks(...) -> ...
│   ├── titles
│   │   ├── axes_titles(ax: Axes) -> list[Text]
│   │   ├── fit_titles(...) -> ...
│   │   └── title_text(ax: Axes) -> str
│   └── write
│       ├── plain_filename(name: str) -> str
│       ├── reproducible_metadata(path: Path) -> dict[str, None] | None
│       ├── save(...) -> ...
│       └── settle(fig: Figure) -> list[str]
├── marks
│   ├── central_clearance(...) -> ...
│   ├── density_half_width(...) -> ...
│   ├── error_bars(...) -> ...
│   ├── iqr_box(...) -> ...
│   ├── jitter_x(...) -> ...
│   ├── mean_line(...) -> ...
│   ├── points(...) -> ...
│   ├── violin(...) -> ...
│   └── widths_of(*mark_kwargs: Mapping[str, object] | None) -> dict[str, float]
├── orientation
│   ├── category_limits(ax: Axes, orientation: Orientation) -> Callable[..., object]
│   ├── category_tick_labels(ax: Axes, orientation: Orientation) -> Callable[..., object]
│   ├── category_ticks(ax: Axes, orientation: Orientation) -> Callable[..., object]
│   ├── constant_value_line(...) -> ...
│   ├── is_vertical(orientation: Orientation) -> bool
│   ├── place(orientation: Orientation, category: float, value: float) -> tuple[float, float]
│   ├── place_many(orientation: Orientation, category, value) -> tuple
│   ├── read_orientation(ax: Axes) -> Orientation | None
│   ├── require_linear_value_axis(ax: Axes, orientation: Orientation, what: str) -> None
│   ├── stamp_orientation(ax: Axes, orientation: Orientation) -> None
│   ├── value_limits(ax: Axes, orientation: Orientation) -> Callable[..., object]
│   ├── value_scale(ax: Axes, orientation: Orientation) -> str
│   ├── value_span(ax: Axes, orientation: Orientation) -> tuple[float, float]
│   ├── value_transform(ax: Axes, orientation: Orientation)
│   └── violin_orientation_kwarg(orientation: Orientation) -> dict[str, object]
├── panels
│   ├── bars
│   │   ├── Series(...) -> ...
│   │   ├── bar_panel(...) -> ...
│   │   ├── default_value_format(...) -> ...
│   │   ├── interval_decimals(errors: Sequence[ArrayLike | None]) -> int | None
│   │   ├── rounded_free_end(fraction: float, *, along: "Literal[x, y]")
│   │   └── value_labels(...) -> ...
│   ├── benchmark
│   │   ├── Arm(label: str, color: str, group: str | None, second_color: str | None) -> None
│   │   ├── Benchmark(...) -> ...
│   │   ├── benchmark_panel(...) -> ...
│   │   ├── featured_grid(...) -> ...
│   │   ├── group_bands(...) -> ...
│   │   ├── group_positions(groups: Sequence[str | None], *, gap: float) -> list[float]
│   │   ├── leaders(...) -> ...
│   │   ├── mark_leaders(...) -> ...
│   │   ├── panel_letters(axes: Sequence[Axes], *, size: float, letters: str) -> None
│   │   └── stripe_bars(ax: Axes, stripes: Mapping[int, str], *, bands: int) -> None
│   ├── coupling
│   │   ├── Cloud(...) -> ...
│   │   ├── Estimate(...) -> ...
│   │   ├── Leg(...) -> ...
│   │   ├── coupling_panels(...) -> ...
│   │   ├── estimate_strip(...) -> ...
│   │   ├── scatter_panel(...) -> ...
│   │   ├── shared_limits(...) -> ...
│   │   └── trend_line(...) -> ...
│   ├── grid
│   │   ├── align_brackets(axes: Iterable[Axes], *, orientation: Orientation) -> float | None
│   │   ├── align_mean_rows(...) -> ...
│   │   ├── align_ticks(axes: Iterable[Axes], *, orientation: Orientation) -> list[float]
│   │   ├── label_shared_scale_once(...) -> ...
│   │   └── share_value_limits(...) -> ...
│   ├── heatmap
│   │   ├── diverging_map(colors: Sequence[str | None]) -> LinearSegmentedColormap
│   │   └── effect_heatmap(...) -> ...
│   ├── lines
│   │   ├── Line(...) -> ...
│   │   ├── broken_zero(ax: Axes, *, floor: float, zero_gap: float | None) -> None
│   │   ├── label_line_ends(...) -> ...
│   │   ├── line_panel(...) -> ...
│   │   ├── money_ticks(ax: Axes, positions: Sequence[float], *, decimals: int) -> None
│   │   ├── series_colors(count: int) -> tuple[str, ...]
│   │   └── value_floor(lines: Sequence[Line], *, gap: float) -> float
│   ├── multiplicity
│   │   ├── benjamini_hochberg_rank(sorted_p: NDArray[np.float64], *, alpha: float) -> int
│   │   ├── bonferroni_threshold(count: int, *, alpha: float) -> float
│   │   └── multiplicity_ladder(...) -> ...
│   ├── reference
│   │   ├── reference_band(...)
│   │   ├── reference_line(...)
│   │   └── slide_label_clear(ax: Axes, label: Text) -> None
│   ├── slopegraph
│   │   ├── Strand(...) -> ...
│   │   ├── crowded_ends(strands: Sequence[Strand], ax: Axes, *, gap_px: float) -> list[str]
│   │   ├── null_distance(...) -> ...
│   │   └── slopegraph(...) -> ...
│   ├── spectrogram
│   │   ├── spectrogram(...) -> ...
│   │   └── to_decibels(...) -> ...
│   ├── split
│   │   ├── half_marks(...) -> ...
│   │   ├── half_violin(...) -> ...
│   │   └── split_violins(...) -> ...
│   ├── table
│   │   ├── Cell(value: str, sub: str | None, best: bool, tone: Tone | None) -> None
│   │   ├── Layout(*args, **kwargs)
│   │   ├── Row(label: str, cells: tuple[Cell, ...], sub: str | None, height: float) -> None
│   │   ├── table_panel(...) -> ...
│   │   └── tint(color: str, *, strength: float) -> tuple[float, float, float, float]
│   └── violins
│       ├── constant_span(value: float) -> float
│       ├── group_violins(...) -> ...
│       ├── printed_means(...) -> ...
│       ├── violin_cells(...) -> ...
│       └── violin_figsize(...) -> ...
├── qc
│   ├── assert_clean(...) -> ...
│   ├── audit(...) -> ...
│   ├── check_names() -> tuple[str, ...]
│   ├── complaints_by_check(...) -> ...
│   ├── refusal(found: dict[str, list[str]]) -> str
│   ├── skipped_names(skip: Skip | None, *, extra_names: Iterable[str]) -> frozenset[str]
│   ├── __main__
│   │   └── main(argv: Sequence[str] | None) -> int
│   ├── arrangement
│   │   ├── category_axis_untitled(fig: Figure) -> list[str]
│   │   ├── header_crowds_the_panels(fig: Figure, *, floor: float) -> list[str]
│   │   ├── layout_not_applied(fig: Figure) -> list[str]
│   │   ├── mean_rows_unaligned(fig: Figure) -> list[str]
│   │   ├── panels_disagree_about_ticks(fig: Figure) -> list[str]
│   │   ├── rows_outside_their_panel(fig: Figure) -> list[str]
│   │   ├── ticks_in_the_headroom(fig: Figure) -> list[str]
│   │   ├── unused_value_headroom(fig: Figure, *, floor: float) -> list[str]
│   │   └── value_label_off_its_marks(fig: Figure, *, floor: float) -> list[str]
│   ├── color
│   │   ├── ambiguous_legend(fig: Figure) -> list[str]
│   │   ├── legend_colors(fig: Figure) -> dict[str, str]
│   │   └── series_confusable_under_cvd(fig: Figure) -> list[str]
│   ├── ink
│   │   ├── colliding_ink(fig: Figure) -> list[str]
│   │   └── drawn_but_invisible(fig: Figure) -> list[str]
│   ├── marks
│   │   ├── buried_baselines(fig: Figure) -> list[str]
│   │   ├── dots_off_the_marks(fig: Figure) -> list[str]
│   │   └── truncated_bar_baseline(fig: Figure) -> list[str]
│   ├── printed
│   │   ├── assert_printed(fig: Figure, expected: Iterable[str]) -> None
│   │   └── unprinted(fig: Figure, expected: Iterable[str]) -> list[str]
│   ├── reading
│   │   ├── artist_name(artist) -> str
│   │   ├── bracket_spans_px(ax: Axes) -> list[tuple[float, float, float]]
│   │   ├── bracket_tops_px(ax: Axes) -> list[float]
│   │   ├── brackets_of(ax: Axes) -> list
│   │   ├── drawn_artists(ax) -> list
│   │   ├── filled_marks_over(ax: Axes, box, zorder: float) -> list
│   │   ├── is_backdrop(artist) -> bool
│   │   ├── is_excused(label, other) -> bool
│   │   ├── is_text(artist) -> bool
│   │   ├── knocked_out_over(label, other) -> bool
│   │   └── orientation_of(ax: Axes) -> Orientation
│   ├── repair
│   │   ├── group_default_ticks(fig: Figure) -> list[str]
│   │   ├── knock_out_labels_over_rules(...) -> ...
│   │   ├── move_labels_off_the_marks(...) -> ...
│   │   ├── raise_buried_lines(fig: Figure) -> list[str]
│   │   └── repair(fig: Figure) -> list[str]
│   ├── report
│   │   ├── group_by_subject(complaints: list[str]) -> list[str]
│   │   └── subject_of(complaint: str) -> str | None
│   ├── significance
│   │   ├── significance_gaps(fig: Figure) -> list[str]
│   │   └── stack_spacing(fig: Figure) -> list[str]
│   └── typography
│       ├── duplicate_tick_labels(fig: Figure) -> list[str]
│       ├── one_minus_sign(fig: Figure) -> list[str]
│       ├── type_too_small(fig: Figure, *, column_width: float | None) -> list[str]
│       └── ungrouped_thousands(fig: Figure) -> list[str]
├── require
│   └── require(condition: object, message: str) -> None
├── significance
│   ├── bracket_stack(...) -> ...
│   ├── ink_bounds_points(text: str, fontsize: float, *, weight: str) -> tuple[float, float]
│   ├── ink_extents_points(...) -> ...
│   ├── label_size(label: str, star_size: float) -> float
│   ├── settle_bracket_labels(fig: Figure) -> list[str]
│   ├── significance_row(...) -> ...
│   ├── spaced_stars(p: float) -> str
│   └── stars(p: float) -> str
├── tags
│   ├── mark(artist: Artist | Figure, tag: Tag, value: Any) -> None
│   ├── marked(artist: Artist | Figure, tag: Tag) -> bool
│   └── value_of(artist: Artist | Figure, tag: Tag, default: Any) -> Any
├── theme
│   ├── family_for(text: str) -> str | None
│   ├── glyphs_must_render() -> Iterator[None]
│   ├── house_style(canvas: str, *, svg_salt: str) -> Iterator[None]
│   ├── identity_colors(count: int, *, saturation: float, value: float) -> tuple[str, ...]
│   ├── page_color() -> str
│   ├── use_house_ink(canvas: str, *, svg_salt: str) -> None
│   ├── use_house_style(canvas: str, *, svg_salt: str) -> None
│   ├── use_house_type(*, svg_salt: str) -> None
│   └── use_reproducible_svg(salt: str) -> None
└── units
    ├── inches_to_points(inches: float) -> float
    ├── midpoint(ax: Axes, low: float, high: float, *, orientation: str) -> float
    ├── panel_px(ax: Axes, *, orientation: str) -> float
    ├── points_to_inches(points: float) -> float
    ├── px_per_point(fig: Figure | SubFigure) -> float
    ├── px_to_value(ax: Axes, pixels: float, *, orientation: str) -> float
    ├── to_points(pixels: float, *, fig: Figure | SubFigure) -> float
    ├── to_px(value: float, unit: Unit, *, fig: Figure | SubFigure, em: float | None) -> float
    └── value_to_px(ax: Axes, value: float, *, orientation: str) -> float
```

</details>

## Credit

Foundations this package builds on:

- **McNutt & Kindlmann**, **Hopkins et al.** (VisuaLint), and **Chen et al.** — visualization
  linting paired with automated repair (`audit` and `repair`).
- **Viénot, Brettel & Mollon** — dichromat colour-vision simulation (`ogviz/color.py`).
- **Crameri et al.** — perceptually uniform scientific colour maps.
- **Hintze & Nelson** — violin plots; **Tufte** & **Cleveland** — range frames, slopegraphs,
  graphical integrity, and direct labelling.
- **Christensen, Marks & Shieber** — complexity of general point-feature label placement, motivating
  exact 1-D stacking (`stack_without_overlap`).

Tools: [pypatree](https://github.com/yberreby/pypatree) generates the module tree; for full CAM02-UCS
or exact Brettel half-plane calculations, use `colorspacious`, `daltonlens`, and `cmcrameri`.

## License

MIT.
