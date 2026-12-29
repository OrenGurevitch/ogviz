"""Everything a figure needs around its marks: the header, the frame, the axis, the page.

A facade and nothing else — every name here is defined in one of the modules below, and this file
exists so a caller writes `from ogviz.layout import save` without needing to know which. It used to
hold ten function bodies as well, so a reader had no way to tell what lived here from what was
passing through.

  canvas      millimeter-accurate layout-free canvas for asymmetric multi-panel plates
  header      the title band, and fitting panels under it
  frame       rules, baselines, the legend pill
  axis        which ticks belong to the data, and how far the marks reach
  write       saving, with the checks in front of it
  caption     a heading above and a source note below, neither able to exceed the figure
  collision   whether a label lands on the marks, and where else it could go
  overlap     labels against other labels
  ink         overlap decided on rendered pixels
  density     how much of the page is unused
  ticks       round numbers, and values in their display unit
  ceilings    ticks for an axis that ends at a ceiling
  axis_text   the type of a bar panel's axes, and its category axis title
  titles      panel titles sized as a set
  panels      a row of panels with a reserved caption row
  bounds      text that leaves the canvas or reaches across its neighbour
  stacking    labels sharing a column, placed without overlap
  raster      the rendered frame as pixels, and which of them are ink
  render      one render for a whole pass, and a renderer for a figure with no canvas
"""

from ogviz.layout.axis import drawn_value_extent, ticks_over_data
from ogviz.layout.axis_text import (
    LARGE_AXIS_TEXT,
    SMALL_AXIS_TEXT,
    TEMPLATE_AXIS_TEXT,
    AxisText,
    style_axis_text,
)
from ogviz.layout.canvas import MM_PER_INCH, FigureCanvas
from ogviz.layout.caption import caption, overflowing_text
from ogviz.layout.ceilings import ceiling_ticks, scale_ticks
from ogviz.layout.collision import (
    annotate_clear,
    clear_position,
    hits_data,
    point_offsets,
    text_over_data,
)
from ogviz.layout.density import Margins, dead_space, figure_margins, required_margins, trim_margins
from ogviz.layout.density import measure as measure_density
from ogviz.layout.finish import finish
from ogviz.layout.frame import (
    INLINE_DASH,
    baseline,
    callout_arrow,
    color_scale,
    grouped_legend,
    hairline_grid,
    inline_key,
    label_rows,
    legend_pill,
    pill_frame,
    zero_baseline,
)
from ogviz.layout.header import fit_under_header, panel_left_edge, room_below, settle_header, titled
from ogviz.layout.overlap import (
    assert_no_text_overlap,
    assert_nothing_clipped,
    clipped_artists,
    text_overlaps,
)
from ogviz.layout.panels import (
    grid_warnings,
    panel_grid,
    panel_row,
    rows_that_fit,
    text_width_points,
    width_for_bars,
    wrap_to_panel,
    wrap_to_width,
)
from ogviz.layout.stacking import place_end_labels, stack_without_overlap
from ogviz.layout.ticks import (
    auto_decimals,
    format_si,
    format_value,
    multiplier_ticks,
    percent_ticks,
    round_ticks,
    si_ticks,
    value_ticks,
)
from ogviz.layout.titles import fit_titles, grid_headers
from ogviz.layout.write import render_bytes, render_svg, reproducible_metadata, save, settle

__all__ = [
    "INLINE_DASH",
    "LARGE_AXIS_TEXT",
    "MM_PER_INCH",
    "SMALL_AXIS_TEXT",
    "TEMPLATE_AXIS_TEXT",
    "AxisText",
    "FigureCanvas",
    "Margins",
    "annotate_clear",
    "assert_no_text_overlap",
    "assert_nothing_clipped",
    "auto_decimals",
    "baseline",
    "callout_arrow",
    "caption",
    "ceiling_ticks",
    "clear_position",
    "clipped_artists",
    "color_scale",
    "dead_space",
    "drawn_value_extent",
    "figure_margins",
    "finish",
    "fit_titles",
    "fit_under_header",
    "format_si",
    "format_value",
    "grid_headers",
    "grid_warnings",
    "grouped_legend",
    "hairline_grid",
    "hits_data",
    "inline_key",
    "label_rows",
    "legend_pill",
    "measure_density",
    "multiplier_ticks",
    "overflowing_text",
    "panel_grid",
    "panel_left_edge",
    "panel_row",
    "percent_ticks",
    "pill_frame",
    "place_end_labels",
    "point_offsets",
    "render_bytes",
    "render_svg",
    "reproducible_metadata",
    "required_margins",
    "room_below",
    "round_ticks",
    "rows_that_fit",
    "save",
    "scale_ticks",
    "settle",
    "settle_header",
    "si_ticks",
    "stack_without_overlap",
    "style_axis_text",
    "text_over_data",
    "text_overlaps",
    "text_width_points",
    "ticks_over_data",
    "titled",
    "trim_margins",
    "value_ticks",
    "width_for_bars",
    "wrap_to_panel",
    "wrap_to_width",
    "zero_baseline",
]
