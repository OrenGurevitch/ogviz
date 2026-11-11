<!-- generated from README.md.in by generate_readme.py — do not edit -->
# ogviz

[![check](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml/badge.svg)](https://github.com/OrenGurevitch/ogviz/actions/workflows/check.yml)
![Python ≥ 3.12](https://img.shields.io/badge/python-%E2%89%A5%203.12-blue)
![matplotlib ≥ 3.10](https://img.shields.io/badge/matplotlib-%E2%89%A5%203.10-blue)
[![MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

My favourite way to draw a figure, packaged so I stop rebuilding it: one house style, violins,
significance brackets, bar panels, spectrograms, and the small tricks that keep them working when
the data changes shape.

The part I rely on most is that it refuses to save a bad figure. Labels sitting on each other, an
axis buried behind the bars, a star closer to one bracket than the next, two series that are the
same colour to a reader with colour-vision deficiency: it checks the rendered pixels and raises
instead of writing. Colours, p-values and units stay yours.

![A bar chart the gate refused with each defect numbered, the same numbers drawn so they pass, and one card per check that complained](examples/out/13_the_gate.png)

<sub><b>0</b> a figure it refused, the same numbers drawn so that it passes, and what each check said.
The cards are generated: every name and sentence comes from <code>complaints_by_check</code>.</sub>

**On this page:** [Install](#install) · [Quickstart](#quickstart) ·
[Check figures you already have](#check-figures-you-already-have) ·
[When the gate refuses](#when-the-gate-refuses) · [Find the helper](#find-the-helper) ·
[Figures](#figures) · [Every check](#every-check) · [Testing](#testing)

## Install

```bash
uv add "ogviz @ git+https://github.com/OrenGurevitch/ogviz"
```

```bash
pip install "ogviz @ git+https://github.com/OrenGurevitch/ogviz"
```

Requires Python ≥ 3.12 and matplotlib ≥ 3.10. The package is installed from git and has no tagged
releases yet, so pin a commit (`...ogviz@<commit>`) in a project whose figures must not move.

## Quickstart

This is `examples/quickstart.py`, pasted here by the README generator and run on every build as
gallery plate 00. Copy it into a file and run it.

```python
import matplotlib.pyplot as plt
import numpy as np

from ogviz import (
    fit_under_header,
    group_violins,
    save,
    style_axis_text,
    titled,
    use_house_style,
    value_ticks,
)

rng = np.random.default_rng(0)
control = rng.normal(10.0, 2.0, 40)  # your data: one array per group
treated = rng.normal(12.0, 2.0, 40)

use_house_style()
fig, ax = plt.subplots(figsize=(7, 8))
group_violins(
    ax,
    [  # where on the axis, the values, fill colour, edge colour
        (0.0, control, "#E8A838", "#B97C10"),
        (1.0, treated, "#7C9A6E", "#4A6136"),
    ],
    comparisons=[(0.0, 1.0, 0.003)],  # the two positions, and YOUR p-value
)
ax.set_xticks([0, 1], ["Control", "Treated"])
style_axis_text(ax, "Group")  # the gate refuses group names with no axis title
ax.set_ylabel("Measurement (units)")
value_ticks(ax, count=4)
fit_under_header(fig, titled(fig, "Two groups"))  # titled returns where the header ends
save(fig, "figures", "two_groups")  # runs the gate, then writes figures/two_groups.png and .svg
```

<img src="examples/out/00_quickstart.png" width="420" alt="Two violins with a significance bracket, the output of the quickstart">

<sub><b>0A</b> what the quickstart writes</sub>

Four things the names do not give away:

- **`save` runs the gate and raises instead of writing.** It also closes the figure. A name may
  carry a subfolder (`"panels/a"`), `by_format=True` writes `out/png/` beside `out/svg/`,
  `crop=False` keeps the canvas exactly as declared, and `metadata=` is merged over the defaults
  that keep the files diffable.
- **`titled` returns a float**: where the header ends. `fit_under_header` needs it, or the panels
  grow into the title. `finish(fig, title, subtitle=..., note=...)` runs the title, the layout and
  a source note in the one order that works.
- **`use_house_style()` once per process.** A second call resets the font family, so a project
  that pins its own font after the first call loses the pin. A project that pins a font takes
  `use_house_ink()` alone, which is everything but the type. Pass `PAPER_WHITE` for a manuscript;
  the default page is a warm off-white that composites as a grey rectangle on a journal's white.
- **A bar or violin panel needs a title on the axis its names sit on.** `style_axis_text(ax,
  "Group")` sets it, and the gate refuses the panel without one.

Each function's docstring carries the reasoning and the measurement behind it.

## Check figures you already have

The gate reads the RENDERED figure, so it works on any matplotlib figure and needs none of the
drawing code above. Three ways in, from least to most change:

| You have | Do this | What happens |
|---|---|---|
| A script that draws figures | `python -m ogviz.qc scripts/make_figures.py` | Runs the script, lists every complaint per figure, exits 1 if there are any |
| A build you cannot edit | `OGVIZ_GUARD=1 python make_figures.py` | Every `fig.savefig` is checked; a failing figure raises and is not written |
| Your own code | `import ogviz; ogviz.guard()` | The same, switched on from Python. `guard(mode="warn")` writes and warns |

```bash
uv run python -m ogviz.qc mypackage.figures:build_panel   # a callable returning a figure
uv run python -m ogviz.qc scripts/make_figures.py         # a script; every figure it leaves open
uv run python -m ogviz.qc scripts/make_figures.py --fix out/
uv run python -m ogviz.qc --list-checks
```

A script runs as `python script.py` would (as `__main__`, from its own folder, with only its own
name in `sys.argv`), except under Agg with `plt.show()` a no-op, so its figures stay open to be read.

Exit 0 when clean, 1 otherwise. `--fix` changes presentation only (a label moved, a knockout added,
a buried line raised, default tick labels given a thousands separator) and leaves what it cannot
decide. `save` and `guard()` also refuse a tofu box: text with no glyph in the resolved font.

From Python: `audit(fig)` returns the complaints, `assert_clean(fig)` raises on any, and
`complaints_by_check(fig)` keys them by the check that raised them. Those three are at the top
level. `repair(fig)` and `type_too_small(fig, column_width=...)` (does the smallest type still clear
5 pt at the printed width) are in `ogviz.qc`.

## When the gate refuses

The error lists every complaint, then names the checks that raised them:

```text
AssertionError: figure QC:
  - the x axis carries category names and no title; set one with `style_axis_text(ax, "Method")`
  raised by: category_axis_untitled
  fix the figure, or waive a check for it by name: skip='category_axis_untitled'
```

Most complaints name their own fix. When a figure breaks a rule on purpose (a rendered table whose
text abuts, an axis pinned to an instrument's range), waive that one check and keep the rest:

```python
save(fig, out_dir, "table", skip="text_overlaps")            # one figure
audit(fig, skip=["text_overlaps", "unused_value_headroom"])  # several checks
ogviz.guard(skip="ungrouped_thousands")                      # every figure in the process
```

```bash
uv run python -m ogviz.qc scripts/make_figures.py --skip ungrouped_thousands
```

A name that is no check is refused, so a waiver cannot outlive a renamed check unnoticed.
`save(check_overlap=False)` still switches the whole gate off; `skip=` is the narrower tool.

## Find the helper

Most of what a figure script needs already has a name here. The ones that are easy to miss:

| I want to | Call |
|---|---|
| Title, lay out and caption a figure in one step | `finish(fig, title, subtitle=..., note=...)` |
| Write `png/` and `svg/` into sibling folders | `save(..., by_format=True)` |
| Keep every figure on the same canvas size | `save(..., crop=False)`, with `required_margins` to choose the margins |
| Write with my own `savefig` and keep the layout passes | `settle(fig)`, then `assert_clean(fig)` |
| See what `save` adjusted | `save(..., settled=print)` |
| Format a number as the figure prints it (grouped, true minus sign) | `format_value(x, signed=True)`, `typeset(text)` |
| Pick the decimals a row of numbers needs | `row_decimals(values)` |
| Group the thousands on matplotlib's default ticks | `grouped_ticks(ax, "y")`, or `value_ticks(ax)` for round ticks too |
| End a bounded scale's ticks at its ceiling | `scale_ticks(9)`, `ceiling_ticks(high)` |
| Name each line at its end, with no legend | `label_line_ends(ax, lines)` after `line_panel(..., legend=False)` |
| End the value spine where the scale ends | `save` does it; `bound_value_spines(fig)` for your own `savefig` |
| Letter the panels A, B, C (or a, b, c) | `panel_letters(axes, letters="abc...")` |
| Shrink panel titles as a set until they fit | `fit_titles(fig, axes)` |
| Draw a dashed reference level, labelled or not | `reference_line(ax, value, "label")`, `reference_line(ax, value)` |
| Shade a reference range behind the marks | `reference_band(ax, low, high, "label")` |
| Tell the gate a line or span of mine is a reference or a backdrop | `mark(artist, "reference")`, `mark(artist, "backdrop")` |
| Check the numbers on the canvas are the ones in my table | `assert_printed(fig, expected_strings)` |
| Keep my own fonts and take only the colours and rules | `use_house_ink()` |
| Give SVG ids a per-project salt | `use_house_style(svg_salt="my-project")` |
| Find a colour that stays distinct under colour-vision deficiency | `separated_from(taken_colours)` |
| Scatter with a fitted trend and its interval | `scatter_panel(ax, Leg(...))` |
| A forest-style strip of estimates with intervals | `estimate_strip(ax, [Estimate(...)], limits=...)` |

## Figures

`uv run just figures` renders these from invented data with fixed seeds. The source,
`examples/__main__.py`, is the specification: each plate is the shortest call that produces it.
Each panel is labelled, so one can be asked for by name (1A, 3B).

### 1 · Group comparisons

![](examples/out/03_violin_grid.png)

<sub><b>1A</b> <code>group_violins</code> in a grid, each panel on its own scale: the body, every observation,
the interquartile box, the mean line and the printed mean, with brackets only for the contrasts that clear.
The value spine ends where the scale does, so the brackets sit in room that claims no value.</sub>

<table>
<tr>
<td width="43%"><img src="examples/out/01_two_group_violin.png" width="100%"><br><sub><b>1B</b> the same panel for two groups, in one call</sub></td>
<td width="57%"><img src="examples/out/05_split_violins.png" width="100%"><br><sub><b>1C</b> <code>split_violins</code>: two conditions back to back</sub></td>
</tr>
<tr>
<td width="43%"><img src="examples/out/04_violin_grid_tall.png" width="100%"><br><sub><b>1D</b> a condition grid</sub></td>
<td width="57%"><img src="examples/out/02_display_units.png" width="100%"><br><sub><b>1E</b> <code>display_scale</code>: stored in one unit, printed in another</sub></td>
</tr>
</table>

### 2 · Bar templates

The layouts I build bar figures from. Each is a few calls.

![](examples/out/19_bar_template.png)

<sub><b>2A</b> <code>featured_grid</code> and <code>benchmark_panel</code>: two headline metrics over six more,
every method in every panel. A method keeps its hue; the leader, and any bar tied with it by the rule you pass,
is full strength and outlined; the rest are the same hue faded. Groups sit on named bands, and an ensemble
is striped in its two members' colours. Value labels print last, once the limits are final.</sub>

![](examples/out/20_condition_bars.png)

<sub><b>2B</b> a 2×2 of bars over conditions: left-aligned titles that <code>fit_titles</code> sizes as a set,
ticks that stop where the data does (<code>ceiling_ticks</code>,
<code>scale_ticks</code>), and brackets for the contrasts that clear. <code>assert_printed</code> checks that the numbers
on the canvas are the ones formatted from your results table.</sub>

![](examples/out/09_metric_grid.png)

<sub><b>2C</b> a metric grid: one panel per metric, the same systems in the same hue in each</sub>

### 3 · Relationships and change

![](examples/out/12_coupling_panels.png)

<sub><b>3A</b> <code>coupling_panels</code>: each pair of variables as a scatter with a trend per group and a pooled
one, over the correlation and its interval. The lower half is <code>estimate_strip</code>, which works standalone.</sub>

<table>
<tr>
<td width="54%"><img src="examples/out/11_effort_curves.png" width="100%"><br><sub><b>3B</b> <code>line_panel</code> with <code>label_line_ends</code>: each series named at its line, with no legend to look up</sub></td>
<td width="46%"><img src="examples/out/15_slopegraph.png" width="100%"><br><sub><b>3C</b> <code>slopegraph</code></sub></td>
</tr>
</table>

### 4 · Matrices and tables

<table>
<tr>
<td width="46%"><img src="examples/out/14_effect_heatmap.png" width="100%"><br><sub><b>4A</b> <code>effect_heatmap</code></sub></td>
<td width="54%"><img src="examples/out/16_comparison_table.png" width="100%"><br><sub><b>4B</b> <code>table_panel</code></sub></td>
</tr>
</table>

### 5 · More bars

<table>
<tr>
<td width="47%"><img src="examples/out/07_bars_with_reference.png" width="100%"><br><sub><b>5A</b> <code>bar_panel</code> with a reference level</sub></td>
<td width="53%"><img src="examples/out/17_controlled_comparison.png" width="100%"><br><sub><b>5B</b> one bar that does not compare</sub></td>
</tr>
<tr>
<td width="39%"><img src="examples/out/08_grouped_bars.png" width="100%"><br><sub><b>5C</b> two series, sign-aware labels, printed to the precision the intervals support</sub></td>
<td width="61%"><img src="examples/out/10_horizontal.png" width="100%"><br><sub><b>5D</b> <code>orientation="horizontal"</code></sub></td>
</tr>
</table>

### 6 · Spectra

<table>
<tr>
<td width="46%"><img src="examples/out/06_power_spectrum.png" width="100%"><br><sub><b>6A</b> a power spectrum</sub></td>
<td width="54%"><img src="examples/out/18_stft_spectrogram.png" width="100%"><br><sub><b>6B</b> <code>spectrogram</code></sub></td>
</tr>
</table>

## Every check

24 checks fail a build. One more runs under `--thorough`, and three are advisory and
never fail anything. This table is generated from the registry, and a check's name is what `skip=`
takes.

<details>
<summary><b>The checks</b>, by name</summary>

| Check | Tier | What it reports |
|---|---|---|
| `text_overlaps` | gate | Text pairs sitting so close on one row that they read as a single word. |
| `panels_disagree_about_ticks` | gate | Panels on one value scale must carry the same value ticks. |
| `layout_not_applied` | gate | A figure whose layout engine declined, and which is therefore on default margins. |
| `value_label_off_its_marks` | gate | An axis label centred on the axes box rather than on the marks it names. |
| `unused_value_headroom` | gate | A value axis running well past everything on the panel, with nothing using the room. |
| `series_confusable_under_cvd` | gate | Legend entries that separate for normal vision and merge under colour-vision deficiency. |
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
| `one_minus_sign` | gate | Every negative number in a figure must use the same glyph for its sign. |
| `ungrouped_thousands` | gate | Numbers of a thousand and up printed without a separator. |
| `grid_warnings` | gate | What a grid's shape will cost, for a figure `panel_grid` built. |
| `category_axis_untitled` | gate | A bar or violin panel whose names sit on an axis that has no title. |
| `drawn_but_invisible` | `--thorough` | Marks that would draw something and are covered by something else. |
| `dead_space` | advisory | Advisory notes about space the figure is not using. Never fails a build. |
| `type_too_small` | advisory | Text too small to read once the figure is placed. Advisory. |
| `header_crowds_the_panels` | advisory | A figure header sitting closer to the panels' own text than reads as deliberate. |

</details>

## Testing

`uv run just` is the full local gate, and it writes: reformats, regenerates the gallery, rebuilds
this file. `uv run just ci` is the read-only subset CI runs, on matplotlib 3.10 and 3.11.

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
│   │   └── visible_contribution(fig: Figure, artist: Artist) -> NDArray[np.bool_]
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
│   │   ├── text_width_points(text: str, fontsize: float) -> float
│   │   ├── width_for_bars(count: int, *, minimum: float, per_bar: float) -> float
│   │   ├── wrap_to_panel(ax: Axes, text: str, fontsize: float, *, fraction: float) -> list[str]
│   │   └── wrap_to_width(text: str, width_points: float, fontsize: float) -> list[str]
│   ├── raster
│   │   ├── frame_rgb(fig: Figure) -> NDArray[np.int16]
│   │   └── ink_of(frame: NDArray[np.int16], *, tolerance: int) -> NDArray[np.bool_]
│   ├── render
│   │   ├── ensure_rendered(fig: Figure) -> None
│   │   └── one_render(fig: Figure) -> Iterator[None]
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
│   ├── assert_clean(fig: Figure, *, min_gap: float, skip: Skip | None) -> None
│   ├── audit(fig: Figure, *, thorough: bool, min_gap: float, skip: Skip | None) -> list[str]
│   ├── check_names() -> tuple[str, ...]
│   ├── complaints_by_check(...) -> ...
│   ├── refusal(found: dict[str, list[str]]) -> str
│   ├── skipped_names(skip: Skip | None) -> frozenset[str]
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
│   │   ├── legend_colors(fig: Figure) -> dict[str, str]
│   │   └── series_confusable_under_cvd(fig: Figure) -> list[str]
│   ├── ink
│   │   ├── colliding_ink(fig: Figure) -> list[str]
│   │   └── drawn_but_invisible(fig: Figure) -> list[str]
│   ├── marks
│   │   ├── buried_baselines(fig: Figure) -> list[str]
│   │   └── dots_off_the_marks(fig: Figure) -> list[str]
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

The ideas behind how this package places and checks things:

- **McNutt and Kindlmann**, **Hopkins et al.** (VisuaLint) and **Chen et al.** — the visualization
  linter, and pairing one with a fixer, which is `audit` and `repair`.
- **Viénot, Brettel and Mollon** — the dichromat simulation in `ogviz/color.py`.
- **Crameri et al.** — the scientific colour maps.
- **Hintze and Nelson** — the violin plot; **Tufte** — the slopegraph, and data-ink.
- **Christensen, Marks and Shieber** — why label placement is solved by heuristics: the general
  case is NP-hard, which is why `stack_without_overlap` solves only the one-dimensional one.

Tools: [pypatree](https://github.com/yberreby/pypatree) generates the module tree;
`colorspacious`, `daltonlens` and `cmcrameri` are what to use when the colour answer must be exact.
`ogviz/color.py` says what its own shortcuts cost.

## License

MIT.
