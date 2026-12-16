---
name: ogviz
description: Publication-grade matplotlib figure engineering, figure language, typography, and rendered-pixel QC with ogviz. Load whenever creating, revising, styling, or auditing statistical or quantitative figures, figure titles, subtitles, panel titles, axis titles, tick labels, legends, direct labels, panel letters, colorbars, or bottom notes across papers, posters, slides, and standalone reports.
---

# ogviz: Figure Primitives, Figure Language, and QC Gate

Use this skill whenever building or revising any statistical, quantitative, or multi-panel `matplotlib` figure with `ogviz`. It pairs `ogviz`'s plotting primitives and 28-check rendered-pixel/geometry gate (`assert_clean`, `save`) with strict figure-language rules so titles, axis labels, ticks, legends, panel letters, and printed font sizes never ship sloppy or misleading.

For the full reference tables and examples, see [docs/figure-language.md](../../docs/figure-language.md) and [README.md](../../README.md).

## 1. Choose the Medium First (Before Writing Plotting Code)

Decide where the figure will live before setting `figsize`, `scale=`, titles, or legends:

| Medium | Style preset | Figure suptitle / subtitle | Panel letters | Legends vs. direct labels | Notes / caption |
|---|---|---|---|---|---|
| **Journal / conference paper** (caption below) | `use_house_style(PAPER_WHITE, scale="paper")` at 1:1 column width (or `"compact"`) | Omit baked-in suptitle and subtitle (manuscript caption owns them); use short panel titles or `grid_headers()` | Mandatory on multi-panel grids: `panel_letters(..., lowercase=True)` if conditions use capitals (`A, B, C`), else uppercase | Orthogonal keys: `grouped_legend()` for colour + frameless `inline_key()` above panel for linestyle | Outside image in manuscript caption (opening finding sentence + operational details) |
| **Conference poster** (no long caption) | Author at scaled physical width; verify printed type is 20 to 24 pt | Short panel title; never duplicate poster section banner | Optional prefixed IDs if poster bullets cite panels | Orthogonal keys + matching colour cues in takeaway bullets | 2 to 3 crisp bullets below figure |
| **Talk slide** (16:9, 3-second scan) | `use_house_style(scale="slide")` | Omit inside chart when slide heading states takeaway | Omit (build sequentially or show 1 panel per slide) | Direct end-of-line labels (`label_line_ends`, `label_band_ends`) with `knockout_bbox()` | No paper caption on screen; details go to speaker notes |
| **Standalone report / notebook** | `use_house_style(scale="plate")` | Bold finding headline + muted scope subtitle via `finish()` or `titled()` | Lowercase `a, b, c` or `A, B, C` (avoid condition collisions) | Direct labels for 4 or fewer series; clean unboxed legend otherwise | Muted bottom `note=` via `finish()` / `caption()` |

## 2. Hard Rules for Figure Language (Zero Mistakes)

Apply these checks to every string rendered on a figure:

1. **Title polarity and epistemic calibration:**
   - Use a declarative finding title only for a clear directional result (`"Combined model lowers error across all four benchmarks"`).
   - Use a neutral descriptive title for mixed, exploratory, threshold-dependent, or null results (`"Error rates across four preprocessing variants"`).
   - Never overclaim causality, mechanism, or independence in a title or subtitle (`"Within-subject rate tracks variability"` instead of `"Mechanism: faster rate causes lower variability"`).
   - Never write container titles (`"Plot of X"`, `"Figure showing Y"`).
2. **Plain, reader-facing axis and legend labels:**
   - Always format numeric axis titles as `Quantity (unit)` (e.g., `"Heart rate (bpm)"`, `"Reaction time (ms)"`).
   - **Zero internal pipeline slugs, version strings, or script flags** on axes, ticks, or legends (`"Method A"` or `"TFI"`, never `"method_a_v3_final"`, `"peel-0"`, `"nlls_tv"`).
   - **Zero double-encoded units:** do not write `(%)` on the axis title when every tick already carries `%`, or `(×)` when every tick carries `×`.
   - **Always title category axes** on the bottom row (`"Method"`, `"Condition"`, `"Region"`). `category_axis_untitled` fails the gate if omitted.
   - Keep math symbols verbatim with surrounding prose (`r"Timestep $t$"`) and write exponents via mathtext (`r"$\mathregular{s^{-1}}$"`) rather than Unicode superscripts that fonts may lack (`glyphs_must_render`).
3. **Human-readable tick language (3 to 5 round ticks):**
   - Pick clean round steps via `value_ticks()`, `scale_ticks()`, or `ceiling_ticks()`.
   - Replace raw scientific notation (`1e12`, `1e-3`) and four-digit prefixes (`10000G`) with compact formatters:
     - `si_ticks(ax, axis="x")` -> `0`, `50k`, `200G`, `1T`, `10T`
     - `percent_ticks(ax, axis="y", fraction=True)` -> `0.1%`, `1%`, `10%`, `100%`
     - `multiplier_ticks(ax, axis="y")` -> `1×`, `5×`, `10×`
   - Always format custom numbers with `format_value()` or `typeset()` so negative values use Unicode minus (`−`, U+2212) and numbers from `1,000` carry commas (years and hyphenated IDs stay ungrouped).
   - Keep decimal precision uniform within a row (`row_decimals()`), drop minor ticks on discrete integer axes (`NullLocator()`), stop upper limits short of panel-letter collisions, and drop doubled corner zeros with `settle_corner_tick()`.
4. **Uniform grids and panel letters:**
   - On `R x C` grids with shared row/column factors, replace repeated panel titles and y-labels with bold outer headers via `grid_headers(axes, col_headers=..., row_headers=...)`.
   - Shrink multi-panel titles as a uniform set with `fit_titles()`.
   - Pass `panel_letters(axes, lowercase=True)` whenever conditions or groups use uppercase letters (`A, B, C`).
5. **Orthogonal legends and visual hierarchy:**
   - Never mix colour, linestyle, and marker shape in one legend. Put colour in one shared `grouped_legend(fig, groups)` with bold semantic group headers, put binary linestyle toggles (dashed vs. solid) in a frameless neutral `inline_key(ax, ...)` above the panel, and use direct end-of-line labels (`label_line_ends`, `label_band_ends`, `place_end_labels`) on slides and sparse curves.
   - Keep raw data points and primary curves forward; keep distribution fills quiet, and let `mark_leaders()` fade non-leading bars and their error bars together.
   - Keep all caveats, sample sizes, and secondary stats outside the plot box (in `note=` via `finish()`/`caption()` or in the manuscript caption), never in multi-line `ax.text(...)` paragraphs inside the axes.
   - Keep caption/note prose in sync with plotted marks (zero stale descriptions of removed error bars or bands).

## 3. Physical Width, Vector Output, and Mandatory Gate

1. **Author at 1:1 target placement width** whenever possible (never author a 15 in canvas that silently shrinks to 6.5 in). Check final printed legibility explicitly:
   ```python
   from ogviz.qc.typography import type_too_small

   assert not type_too_small(fig, column_width=6.5, min_pt=9.0)  # wide single-column print
   assert not type_too_small(fig, column_width=5.5, min_pt=6.0)  # dense multi-panel conference column
   ```
2. **Preserve selectable vector text:** `use_house_style()`, `use_house_ink()`, `use_house_type()`, and `use_dark_style()` call `use_reproducible_svg()`, setting `svg.fonttype = "none"`, `pdf.fonttype = 42`, and `ps.fonttype = 42` automatically.
3. **Never bypass the gate:** Finalize with `finish()` (or `settle()` when building a paper figure without a baked-in suptitle) and write via `save(fig, out_dir, stem)` so all 28 gating checks (`audit(fig)`) and `glyphs_must_render()` run before disk output. For scripts not built with `ogviz`, run `OGVIZ_GUARD=1` or `python -m ogviz.qc script.py`.
