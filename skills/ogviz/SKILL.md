---
name: ogviz
description: Matplotlib figure engineering, figure language, typography, and rendered-pixel QC with ogviz. Load whenever creating, revising, styling, or auditing statistical or quantitative figures, figure titles, subtitles, panel titles, axis titles, tick labels, legends, direct labels, panel letters, colorbars, or bottom notes across papers, posters, slides, and standalone reports.
---

# ogviz: Figure Primitives, Figure Language, and QC Gate

Use this skill whenever building or revising any statistical, quantitative, or multi-panel `matplotlib` figure with `ogviz`. It pairs `ogviz`'s plotting primitives and rendered-pixel/geometry gate (`assert_clean`, `save`; run `python -m ogviz.qc --list-checks` to list all rules) with figure-language rules so titles, axis labels, ticks, legends, panel letters, and printed font sizes match the target medium.

For reference tables and examples, see [docs/figure-language.md](../../docs/figure-language.md) and [README.md](../../README.md).

## 1. Choose the Medium First (Before Writing Plotting Code)

Decide where the figure will live before setting `figsize`, `scale=`, titles, or legends:

| Medium | Style preset | Figure suptitle / subtitle | Panel letters | Legends vs. direct labels | Notes / caption |
|---|---|---|---|---|---|
| **Journal / conference paper** (caption below) | `venue_style("nature_double" \| "neurips" \| "word")` or `use_house_style(PAPER_WHITE, scale="paper")` at 1:1 column width | Omit baked-in suptitle and subtitle (manuscript caption owns them); use short panel titles or `grid_headers()` | Mandatory on multi-panel grids: `panel_letters(..., lowercase=True)` if conditions use capitals (`A, B, C`), else uppercase | Orthogonal keys: `grouped_legend()` for colour + frameless `inline_key()` above panel for linestyle | Outside image in manuscript caption (opening finding sentence + operational details) |
| **Conference poster** (no long caption) | Author at scaled physical width; verify printed type is 20 to 24 pt | Short panel title; never duplicate poster section banner | Optional prefixed IDs if poster bullets cite panels | Orthogonal keys + matching colour cues in takeaway bullets | 2 to 3 short bullets below figure |
| **Talk slide** (16:9, 3-second scan) | `venue_style("slide")` or `use_house_style(scale="slide")` | Omit inside chart when slide heading states takeaway | Omit (build sequentially or show 1 panel per slide) | Direct end-of-line labels (`label_line_ends`, `label_band_ends`) with `knockout_bbox()`, or inline `titled(..., highlights=...)` | No paper caption on screen; details go to speaker notes |
| **Standalone report / notebook** | `use_house_style(scale="plate")` | Bold finding headline + muted scope subtitle via `finish()` or `titled()` | Lowercase `a, b, c` or `A, B, C` (avoid condition collisions) | Direct labels or inline `highlights=` for 4 or fewer series; unboxed legend otherwise | Muted bottom `note=` via `finish()` / `caption()` |

## 2. Figure Language Rules

Apply these checks to every string rendered on a figure:

1. **Title polarity and epistemic calibration:**
   - Use a declarative finding title only for a clear directional result (`"Combined model lowers error across all four benchmarks"`).
   - Use a neutral descriptive title for mixed, exploratory, threshold-dependent, or null results (`"Error rates across four preprocessing variants"`).
   - Never overclaim causality, mechanism, or independence in a title or subtitle (`"Within-subject rate tracks variability"` instead of `"Mechanism: faster rate causes lower variability"`).
   - Never write container titles (`"Plot of X"`, `"Figure showing Y"`).
2. **Plain, reader-facing axis and legend labels:**
   - Always format numeric axis titles as `Quantity (unit)` (e.g., `"Heart rate (bpm)"`, `"Reaction time (ms)"`).
   - **Zero internal pipeline slugs, version strings, or script flags** on axes, ticks, or legends (`"Method A"`, never `"method_a_v3_final"` or `"run_04_raw"`).
   - **Zero double-encoded units:** do not write `(%)` on the axis title when every tick already carries `%`, or `(×)` when every tick carries `×`.
   - **Always title category axes** on the bottom row (`"Method"`, `"Condition"`, `"Region"`, or a figure-level `supxlabel`). `category_axis_untitled` fails the gate across high-level panels, low-level `ogviz.marks.violin()`, and plain Matplotlib bar or categorical panels; pass `extra_checks=[ogviz.qc.value_axis_untitled]` when you also want numeric axes gated.
   - Keep math symbols verbatim with surrounding prose (`r"Timestep $t$"`) and write exponents via mathtext (`r"$\mathregular{s^{-1}}$"`) rather than Unicode superscripts that fonts may lack (`glyphs_must_render`).
3. **Human-readable tick language (3 to 5 round ticks):**
   - Pick round steps via `value_ticks()`, `scale_ticks()`, or `ceiling_ticks()`.
   - Replace raw scientific notation (`1e12`, `1e-3`) and four-digit prefixes (`10000G`) with compact formatters:
     - `si_ticks(ax, axis="x")` -> `0`, `50k`, `200G`, `1T`, `10T`
     - `percent_ticks(ax, axis="y", fraction=True)` -> `0.1%`, `1%`, `10%`, `100%`
     - `multiplier_ticks(ax, axis="y")` -> `1×`, `5×`, `10×`
   - Always format custom numbers with `format_value()` or `typeset()` so negative values use Unicode minus (`−`, U+2212) and numbers from `1,000` carry commas (years and hyphenated IDs stay ungrouped).
   - Keep decimal precision uniform within a row (`row_decimals()`), drop minor ticks on discrete integer axes (`NullLocator()`), stop upper limits short of panel-letter collisions, and drop doubled corner zeros with `settle_corner_tick()`.
4. **Uniform grids and panel letters:**
   - On `R x C` grids with shared row/column factors, replace repeated panel titles and y-labels with bold outer headers via `grid_headers(axes, col_headers=..., row_headers=...)`.
   - Shrink multi-panel titles as a uniform set with `fit_titles()`.
   - Pass `panel_letters(axes, lowercase=True)` whenever conditions or groups use uppercase letters (`A, B, C`). `panel_letters` aligns letters down every grid column and across every row, and `panel_letters_misaligned` gates row or column drift.
5. **Orthogonal legends and visual hierarchy:**
   - Never mix colour, linestyle, and marker shape in one legend. Put colour in one shared `grouped_legend(fig, groups)` with bold semantic group headers, put binary linestyle toggles (dashed vs. solid) in a frameless neutral `inline_key(ax, ...)` above the panel, colour-code 2 to 3 series inline in the subtitle via `titled(..., highlights={...})` / `finish(..., highlights={...})`, or use direct end-of-line labels (`label_line_ends`, `label_band_ends`, `place_end_labels`) on slides and sparse curves.
   - Keep raw data points and primary curves forward; keep distribution fills quiet (`raincloud_panel()` or `estimation_panel()` for distribution and effect-size panels; `Band(..., inner=...)` for nested 50%/95% ribbons), use `group_brackets()` for white-background bar grouping, or let `mark_leaders()` fade non-leading bars and their error bars together.
   - **Never silently subsample or drop data** to fix crowded or slow plots: plot every observation provided (use `rasterized=True` or density summaries for very large point clouds), and state any explicitly excluded rows in the bottom note or caption.
   - Keep all caveats, sample sizes, and secondary stats outside the plot box (in `note=` via `finish()`/`caption()` or in the manuscript caption), never in multi-line `ax.text(...)` paragraphs inside the axes. For single focal callouts use `callout_arrow()`.
   - Keep caption/note prose in sync with plotted marks (zero stale descriptions of removed error bars or bands).
6. **Significance brackets and stars:**
   - Pass real `p`/`q`-values to `ogviz.bracket_stack()` or `ogviz.significance_row()`. `bracket_stack()` already defaults to `spaced=True` (emitting `ogviz.significance.STAR_SEPARATOR`, `\u2009\u2009`, between stars; `unspaced_stars` enforces this in `ogviz.qc`), and passing `label_for=lambda p: ogviz.spaced_stars(p, ns="")` suppresses `"n.s."` brackets on non-significant comparisons.
   - Keep `ogviz`'s native `ogviz.significance.STAR_SIZE` and bracket `linewidth`; never override `fontsize` down below `ogviz.significance.STAR_SIZE` (or smaller than `value_labels()`), never feed raw unspaced `"**"` / `"***"` strings via a dummy `p=0.0`, place brackets in headroom above the topmost data gridline so no horizontal rule cuts through the stars, and ensure every bracket span is wider than the rendered star ink so stars never overhang bracket end-ticks (`undersized_stars` and `star_overhangs_bracket` enforce both in `ogviz.qc`).

## 3. Physical Width, Vector Output, and Mandatory Gate

1. **Author at 1:1 target placement width** whenever possible (never author a 15 in canvas that silently shrinks to 6.5 in). Use `venue_style(...)` (all 22 presets in `ogviz.VENUES`: `nature_single/double`, `science_single/2col/double/3col`, `cell_single/double`, `pnas_single/double`, `elife`, `plos_single/double`, `nih_r01`, `biorxiv`, `neurips`, `icml_single/double`, `ieee_single/double`, `word`, `slide`) to set exact width and matched font scale, and pass `venue=` to `save()`, `render_svg()`, or `render_bytes()` to gate final printed font size (`ogviz.qc.type_too_small`), minimum stroke width (`hairline_stroke`), and baked-in `"Figure N:"` title leaks (`figure_number_in_title` on print venues) automatically:
   ```python
   with og.venue_style("word") as v:
       fig, ax = plt.subplots(figsize=v.figsize())
       ...
       og.save(fig, out_dir, "fig1", venue=v)
   ```
   For asymmetric multi-panel journal plates (2+3 magazine grids, full-width top banners over 3 columns, hero-left + stacked sidebar), use `og.FigureCanvas.for_venue("nature_double", height_mm=118.0)` with top-left millimeter placement (`cv.ax(x, y, w, h)`, `cv.row(...)`, `cv.column(...)`, `cv.cax(...)`, `cv.panel_letters()`, `cv.save(...)`), which preserves exact declared millimeter dimensions (`crop=False`) while still enforcing the full QC and venue gates.
2. **Preserve selectable vector text and grounded SVG metadata:** `use_house_style()` sets `svg.fonttype = "none"`, `pdf.fonttype = 42`, and `ps.fonttype = 42`; `save()` and `render_svg()` automatically inject grounded `<title>` and `<desc>` elements into SVG output.
3. **Never bypass the gate:** Finalize with `finish()` (or `settle()` when building a paper figure without a baked-in suptitle) and write via `save(fig, out_dir, stem)` so all gating checks (including `non_perceptual_colormap`, `shared_colorbar_scale_mismatch`, `star_overhangs_bracket`, `unspaced_stars`, `undersized_stars`, `panel_letters_misaligned`) and `glyphs_must_render()` run before disk output. For plain Matplotlib scripts not built with `ogviz`, run `OGVIZ_GUARD=1 python script.py` (activated at startup via the installed `ogviz_guard.pth` hook with zero code edits and zero `import ogviz`) or `python -m ogviz.qc script.py --json` (also installed as `ogviz-qc`).
