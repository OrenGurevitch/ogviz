# Figure Language, Typography, and Clarity

`ogviz.qc` checks geometry, rendered-pixel collisions, minus-sign consistency, thousands grouping, duplicate ticks, untitled category axes, and printed type floors automatically. It cannot judge whether a title overclaims causality, whether an axis label leaks an internal pipeline slug, or whether a baked-in title duplicates a manuscript caption. This guide covers the wording and typographic choices that sit beside the mechanical gate.

## 1. Medium Matrix

Adapt what lives inside the figure to how the reader encounters it.

| Element | Journal / conference paper (caption below) | Conference poster (no long caption) | Talk slide (16:9, 3-second scan) | Standalone report / notebook |
|---|---|---|---|---|
| **Figure title** | Usually omitted (manuscript caption owns it); use short panel titles or `grid_headers()` | Short panel title; do not duplicate poster section banner | Omit inside chart when slide heading states the takeaway | Bold finding headline via `finish()` or `titled()` |
| **Subtitle** | Omit (details live in caption) | Omit (context lives in section lead) | Short muted scope line only if heading needs `n` or scale | Muted serif scope/method line (`n`, units, scale, test) |
| **Panel letters** | Mandatory on multi-panel grids (`panel_letters()`); lowercase `a, b, c` when conditions use capitals (`A, B, C`), else `A, B, C` | Optional prefixed IDs if poster bullets cite panels | Omit (build sequentially or show one panel per slide) | Lowercase `a, b, c` or `A, B, C` (avoid condition collisions) |
| **Axis titles** | Concise `Quantity (unit)` or `Quantity` + math symbol; share on outer edges of uniform grids | Self-contained (`Dataset metric (scale)`) because no caption sits below | Plain room English (`Cost multiplier`, `Concentration (mg/100 g)`), zero internal slugs | Plain `Quantity (unit)`; always title category axes too |
| **Ticks** | 3 to 5 round ticks (`value_ticks`, `si_ticks`, `percent_ticks`, `multiplier_ticks`); Unicode minus `−`; commas from `1,000` | Same round ticks scaled uniformly for viewing distance | 3 to 4 bolder ticks, unit-bearing where faster (`1×`, `5×`, `10×`) | 4 to 5 round ticks, grouped thousands, no doubled origin `0` |
| **Legends vs. direct labels** | Separate channels: shared `grouped_legend()` for colour + frameless `inline_key()` for linestyle | Same orthogonal keys + matching inline colour cues in takeaway bullets | Direct end-of-line labels (`label_line_ends`, `label_band_ends`) or inline `titled(..., highlights=...)` | Direct labels or inline `highlights=` for 4 or fewer series; unboxed legend otherwise |
| **In-plot text** | Direct data/point labels only; never caveats or prose paragraphs inside axes | Direct data labels + 1 to 2 focal callouts (`callout_arrow()`) | 1 focal callout max (`callout_arrow()`); zero clutter | Direct value labels only; move notes to `note=` below |
| **Bottom note / caption** | Outside image in manuscript text: bold finding sentence first, then operational details | 2 to 3 concise takeaway bullets below figure | No paper caption on screen; move details to speaker notes | Muted `note=` via `finish()` / `caption()`: source, `n`, error bars, caveats |
| **`ogviz` scale preset** | `venue_style("nature_double" \| "neurips" \| "word")` (see `ogviz.VENUES` for all 22 presets) or `use_house_style(PAPER_WHITE, scale="paper")` | Uniform scaling at target print width | `venue_style("slide")` or `use_house_style(scale="slide")` | `use_house_style(scale="plate")` |

## 2. Titles, Subtitles, and Panel Headers

- **Calibrate title polarity to the evidence.** Use a declarative finding title only for a clear directional result (`"Combined model lowers error across all four benchmarks"`). Use a neutral, descriptive title for mixed, exploratory, threshold-dependent, or null results (`"Error rates across four preprocessing variants"`). Never overclaim causality, mechanism, or statistical independence in a title or subtitle (`"Within-subject rate tracks variability"` instead of `"Mechanism: faster rate causes lower variability"`).
- **Avoid double titles.** When a figure sits in a paper with a journal caption below it, or on a slide under an assertion heading, omit the baked-in figure suptitle so the reader does not read two competing headlines. Reserve `finish()` and `titled()` for standalone plates, notebooks, and reports where the figure travels alone.
- **Eliminate repetition on uniform grids.** On an `R x C` grid where every column shares a condition and every row shares a regime, use outer bold headers via `grid_headers(axes, col_headers=..., row_headers=...)` instead of repeating the same prefix across every panel title and y-axis label.
- **Keep panel titles uniform in size.** Use `fit_titles()` so all panel titles on a figure step down together rather than mixing mismatched point sizes. If a title still overflows at the floor, shorten or wrap it rather than shrinking it further.
- **Prevent panel-letter collisions and drift.** Label every panel in a multi-panel figure with `panel_letters(axes, lowercase=True)` (`a, b, c`) whenever experimental conditions, arms, or groups use single uppercase letters (`A, B, C`, `NA`), or uppercase (`A, B, C`) when no condition uses single capitals (subject to journal house style). `panel_letters` aligns letters across each grid column and row, and `panel_letters_misaligned` gates vertical row drift and horizontal column drift.

## 3. Axis Titles and Colorbars

- **Use plain, reader-facing `Quantity (unit)` phrasing.** State what was measured and its unit (`"Heart rate (bpm)"`, `"Reaction time (ms)"`, `"Cumulative operations"`). Keep internal pipeline slugs, script names, version tags, and run identifiers (`"v3_final"`, `"model_a_opt"`, `"run04_raw"`) out of axis titles, tick labels, and legends; record internal identifiers in code or captions only if needed for traceability.
- **Never double-encode units.** If every tick carries `%` or `×`, do not repeat `(%)` or `(×)` in the axis title unless needed to resolve ambiguity. Conversely, when ticks are bare numbers (`0, 50, 100`), put the unit in the axis title (`"Accuracy (%)"`).
- **Always title category axes.** Every bar, violin, or grouped categorical plot needs a plain category-axis title (`"Method"`, `"Condition"`, `"Region"`, or a figure-level `supxlabel`) on the bottom row. `category_axis_untitled` enforces this across high-level panels, low-level `ogviz.marks.violin()`, and plain Matplotlib bar or categorical panels; `ogviz.qc.value_axis_untitled` advises on untitled numeric axes (and can be promoted to a gate via `extra_checks=[ogviz.qc.value_axis_untitled]`).
- **Keep math notation synced with prose.** Use the exact symbol spelling and case that appear in the surrounding text (for example, italic math symbols via matplotlib mathtext such as `r"Timestep $t$"`), and write exponents with mathtext (`r"$\mathregular{s^{-1}}$"`) rather than Unicode superscripts that display fonts may lack (`glyphs_must_render` catches missing glyphs).
- **Adapt colorbars to layout.** Use `color_scale(..., orientation="horizontal")` beneath multi-panel image plates when vertical colorbars would invert or crowd pole labels. Always typeset negative bounds with U+2212 and keep zero unsigned (`0`, never `+0`).

## 4. Tick Language and Numeric Typography

- **Pick 3 to 5 round ticks.** Use `value_ticks()`, `scale_ticks()`, or `ceiling_ticks()` so adjacent panels share round steps and identical tick counts (`panels_disagree_about_ticks` catches drift across a row).
- **Replace raw scientific notation and four-digit prefixes with compact suffixes:**
  - Large counts and budgets: `si_ticks(ax, axis="x")` (`0`, `50k`, `200G`, `1T`, `10T`, never `10000G` or `1e12`).
  - Proportions and log-scale fractions: `percent_ticks(ax, axis="y", fraction=True)` (`0.1%`, `1%`, `10%`, `100%`, never `1e-3` to `1e0`).
  - Ratios and speedups: `multiplier_ticks(ax, axis="y")` (`1×`, `5×`, `10×` with real multiplication sign `U+00D7`).
- **Keep numeric typography consistent across the entire figure:**
  - True Unicode minus (`−`, U+2212) everywhere via `format_value()` and `typeset()` (`one_minus_sign` enforces consistency across axes, titles, subtitles, annotations, and legends).
  - Thousands grouping from `1,000` upward via `grouped_ticks()` and `format_value()`, while leaving four-digit years (`2024`) and hyphenated identifiers (`sub-1007`) ungrouped (`ungrouped_thousands`).
  - Uniform decimal precision across a row of numbers (`row_decimals()`), matched to measurement uncertainty, and fine enough that adjacent ticks never collapse onto the same printed string (`duplicate_tick_labels`).
  - Drop minor ticks on discrete integer axes (`NullLocator()`).
  - Stop upper axis limits slightly below a tick that would sit beside a panel letter, and drop doubled origin zeros at panel corners (`settle_corner_tick()`).

## 5. Legends, Direct Labels, and Visual Hierarchy

- **Separate orthogonal visual channels.** Never mix colour (series), linestyle (condition toggle), and marker shape (baseline family) into one crowded legend:
  - **Colour = primary series:** one shared bottom or top legend with bold semantic group headers via `grouped_legend(fig, groups)`.
  - **Linestyle = binary toggle (dashed vs. solid):** a frameless neutral-gray micro-key right above the panel via `inline_key(ax, [("Frozen", "--"), ("Fine-tuned", "-")])`, which shortens dash swatches so multiple dashes remain legible.
  - **Slides and sparse curves (4 or fewer series):** drop the legend and place direct end-of-line labels (`label_line_ends()`, `label_band_ends()`, `place_end_labels()`) with `knockout_bbox()`, or colour-code series inline in the subtitle via `titled(..., highlights={...})`.
- **Keep raw evidence and leading marks forward; keep context quiet.**
  - Plot individual data points and primary summary curves at full contrast (`raincloud_panel()` and `estimation_panel()` separate raw points, density slabs, and uncertainty intervals; `Band(..., inner=...)` layers inner quantiles inside outer ribbons).
  - Use `group_brackets()` for white-background bar grouping beneath the x-axis, or let `mark_leaders()` fade non-leading bars and their error bars together so secondary intervals do not out-shout the leader.
  - Use perceptually uniform colormaps (`non_perceptual_colormap` rejects `jet`, `rainbow`, and `hsv`).
- **Keep significance stars legible.** Format multi-star marks with `spaced_stars()` at `ogviz.significance.STAR_SIZE` inside brackets wider than the rendered star ink (`unspaced_stars`, `undersized_stars`, and `star_overhangs_bracket` enforce all three).
- **Maintain cross-figure consistency.** Use one mark grammar, colour mapping, and condition order across every figure in a document unless the data type forces a different chart form. Favour balanced multi-panel grids (`2 x 3`, `2 x 2`, `1 x 3`) over ragged orphan-cell layouts (`2, 2, 1`).

## 6. Physical Scaling and Print Legibility

- **Author at 1:1 target placement width.** Decide final printed width before picking font sizes so a figure authored at 15 inches is never silently shrunk to 6.5 inches (turning 10 pt text into 4.3 pt).
  - Use `venue_style(...)` (22 built-in presets in `ogviz.VENUES`, including `"nature_double"`, `"nature_single"`, `"neurips"`, `"ieee_double"`, `"word"`, and `"slide"`) to set exact column width and matched typography scale, and pass `venue=` to `save()`, `render_svg()`, or `render_bytes()` to check `ogviz.qc.type_too_small(fig, column_width=..., min_pt=...)`, `hairline_stroke`, and (on print venues) `figure_number_in_title` automatically.
  - Large standalone plates: default `scale="plate"`.
- **Export selectable vector text and grounded SVG metadata.** `use_reproducible_svg()` sets `svg.fonttype = "none"`, `pdf.fonttype = 42`, and `ps.fonttype = 42`, keeping text selectable in SVG, PDF, and EPS outputs; `save()` and `render_svg()` inject grounded `<title>` and `<desc>` elements into SVGs automatically.

## 7. Captions, Notes, and Plot-Text Sync

- **Open paper captions with the empirical finding, never `"Figure shows..."`.** Structure every paper caption in two parts: (1) one declarative opening sentence stating the takeaway, followed by (2) exact operational details (quantity, units, conditions, `n`, panel-by-panel breakdown, statistical test, and mark/error-bar definitions). Define shared visual conventions once in Figure 1 and refer back in later figures.
- **Keep notes and caveats outside the plot box.** Never place multi-line explanations, sample-size notes, or secondary test results in `ax.text(...)` inside the axes. Put them in the manuscript caption (papers) or in `note=` via `finish()` / `caption()` (standalone figures).
- **Prevent phantom-mark drift.** Whenever a visual element changes (error bars switched from SEM to 95% CI, mean tick added or removed, band definition updated), update the caption or `note=` in the same edit so every mark described in text exists on the figure.
