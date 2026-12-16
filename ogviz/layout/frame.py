"""The furniture around the marks: rules, baselines and the legend pill.

None of it carries a value. All of it decides how hard the marks have to work to be seen, which is
why it is one module rather than a line in each builder.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

import matplotlib as mpl
from matplotlib.legend_handler import HandlerBase
from matplotlib.lines import Line2D
from matplotlib.offsetbox import DrawingArea

from ogviz.require import require
from ogviz.theme import (
    DARK_BORDER,
    DARK_INK,
    DARK_MUTED_INK,
    GRID,
    INK,
    MUTED_INK,
    PANEL_FILL,
    TICK_SIZE,
    is_dark_color,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from matplotlib.artist import Artist
    from matplotlib.axes import Axes
    from matplotlib.cm import ScalarMappable
    from matplotlib.colorbar import Colorbar
    from matplotlib.figure import Figure
    from matplotlib.legend import Legend
    from matplotlib.text import Annotation, Text


# A scale is a key, not a panel: its numbers are set below the axis ticks so it reads as
# subordinate to the marks it describes. MEASURED against the tick size rather than fixed,
# so `font_scale`-style changes to the house type carry through instead of leaving the bar
# at whatever looked right once.
SCALE_TYPE = 0.85


def hairline_grid(ax: Axes, *, axis: Literal["x", "y"] = "y") -> None:
    """Hairline rules on one axis only, under the data."""
    ax.grid(visible=False)
    ax.grid(visible=True, axis=axis, color=GRID, linewidth=1.0, zorder=0)
    ax.set_axisbelow(True)


def baseline(
    ax: Axes,
    *,
    axis: Literal["x", "y"] = "x",
    linewidth: float = 1.2,
    color: str = MUTED_INK,
) -> None:
    """A quiet rule on the category axis, and a hairline on the value axis.

    Not a heavy black bar. The category axis is a boundary, not data: at 2 pt of ink it competes
    with the marks for attention and, where a tick label sits on it, reads as a broken line rather
    than an axis.

    `linewidth` and `color` are the category rule's, defaulting to the house values; the value-axis
    hairline is not adjustable here, since it is the grid's colour by design. A project
    re-implemented this to set the rule's weight.
    """
    near, far = ("bottom", "left") if axis == "x" else ("left", "bottom")
    ax.spines[near].set(linewidth=linewidth, color=color)
    ax.spines[far].set(linewidth=1.0, color=GRID)


def zero_baseline(
    ax: Axes,
    *,
    axis: Literal["x", "y"] = "x",
    linewidth: float = 1.4,
    color: str = MUTED_INK,
) -> None:
    """Heavy ink line at zero on the VALUE axis, for bars that grow from zero rather than the frame.

    `axis` is the CATEGORY axis, as in `baseline` beside it: `"x"` for an upright panel, where the
    rule runs across at y = 0, and `"y"` for a horizontal one, where it runs up at x = 0. It was
    written for the upright case only and drew `axhline` whatever the panel, so on a horizontal bar
    panel the rule the bars are measured from landed across the categories.

    Drawn wherever zero is — matplotlib clips it when zero is out of view, and a signed panel that
    hides zero is the caller's decision, not this function's. `linewidth` and `color` are the zero
    rule's, defaulting to the house values.
    """
    if axis == "x":
        ax.axhline(0.0, color=color, linewidth=linewidth, zorder=4)
        ax.spines["bottom"].set_visible(False)
        ax.spines["left"].set(linewidth=1.0, color=GRID)
    else:
        ax.axvline(0.0, color=color, linewidth=linewidth, zorder=4)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set(linewidth=1.0, color=GRID)
    ax.tick_params(axis=axis, length=0.0)


def pill_frame(legend: Legend) -> Legend:
    """Give an EXISTING legend the soft filled pill. Returned so it can be used inline.

    Separate from `legend_pill` because a caller that has already built its legend — with its own
    handles, order and anchor — should not have to hand those to a helper just to restyle it.
    """
    legend.get_frame().set(
        facecolor=PANEL_FILL, edgecolor="none", boxstyle="round,pad=0.5,rounding_size=0.5"
    )
    return legend


def legend_pill(target: Axes | Figure, **kwargs: object) -> Legend:
    """Create a legend on an Axes or Figure and give it the pill."""
    return pill_frame(target.legend(frameon=True, **kwargs))  # type: ignore[arg-type]


# Compact dash pattern for short inline legend swatches so multiple dashes show inside the sample.
INLINE_DASH: tuple[int, tuple[float, float]] = (0, (2.2, 1.3))


def inline_key(
    ax: Axes,
    entries: Sequence[tuple[str, str | tuple[float, Sequence[float]]]],
    *,
    color: str | None = None,
    fontsize: float | None = None,
    linewidth: float = 1.6,
    loc: str = "lower left",
    bbox_to_anchor: tuple[float, float] = (0.0, 1.01),
    handlelength: float = 1.45,
    columnspacing: float = 1.0,
) -> Legend:
    """Frameless neutral inline micro-key above a panel for an orthogonal binary encoding.

    Separates a secondary visual channel (such as dashed vs. solid linestyle) from a shared colour
    legend so neither legend mixes two encodings. Long `--` dashes are shortened to `INLINE_DASH`
    so multiple dashes remain visible inside a compact swatch. Preserves any existing legend on
    `ax` rather than replacing it.
    """
    require(len(entries) > 0, "inline_key needs at least one (label, linestyle) entry")
    fig = ax.get_figure(root=True)
    on_dark = is_dark_color(fig.get_facecolor()) if fig is not None else False  # type: ignore[union-attr]
    ink = color if color is not None else (DARK_MUTED_INK if on_dark else MUTED_INK)
    size = (
        fontsize
        if fontsize is not None
        else max(6.0, float(mpl.rcParams["legend.fontsize"]) * 0.90)
    )
    handles: list[Line2D] = []
    labels: list[str] = []
    for label, style in entries:
        linestyle: Any = INLINE_DASH if style in ("--", "dashed") else style
        handles.append(Line2D([0], [0], color=ink, lw=linewidth, ls=linestyle))
        labels.append(label)

    existing = ax.get_legend()
    if existing is not None:
        ax.add_artist(existing)
    leg = ax.legend(
        handles,
        labels,
        loc=loc,  # type: ignore[arg-type]
        bbox_to_anchor=bbox_to_anchor,
        ncol=len(entries),
        frameon=False,
        fontsize=size,
        labelcolor=ink,
        handlelength=handlelength,
        handletextpad=0.45,
        columnspacing=columnspacing,
        borderpad=0.0,
        borderaxespad=0.0,
    )
    return leg


class _LegendToken:
    """Sentinel handle for a bold group header or blank spacer inside `grouped_legend`."""


class _ZeroWidthHandler(HandlerBase):
    """Legend handler that draws nothing and occupies zero horizontal width."""

    def legend_artist(self, legend, orig_handle, fontsize, handlebox):
        return DrawingArea(0.0, 0.0, 0.0, 0.0)


def grouped_legend(
    target: Axes | Figure,
    groups: Sequence[tuple[str, Sequence[tuple[Artist, str]]]],
    *,
    fontsize: float | None = None,
    loc: str = "lower center",
    bbox_to_anchor: tuple[float, float] | None = None,
    frameon: bool = False,
    columnspacing: float = 1.1,
    handlelength: float = 1.6,
    handletextpad: float = 0.5,
    **kwargs: Any,
) -> Legend:
    """Build a multi-row legend whose rows start with bold semantic group headers.

    Each element of `groups` is `(header, [(handle, label), ...])` and forms one horizontal row:
    column 0 holds the bold group headers with zero swatch gap, and subsequent columns align the
    group members cleanly across rows.
    """
    require(len(groups) > 0, "grouped_legend needs at least one group")
    max_items = max((len(items) for _, items in groups), default=0)
    require(max_items > 0, "grouped_legend needs at least one (handle, label) item")

    ncols = 1 + max_items
    handles: list[Any] = []
    labels: list[str] = []
    header_indices: set[int] = set()

    # Matplotlib lays out `ncol` entries column-major (down each column, then right).
    for header, _items in groups:
        header_indices.add(len(handles))
        handles.append(_LegendToken())
        labels.append(header)
    for col in range(max_items):
        for _header, items in groups:
            if col < len(items):
                handle, label = items[col]
                handles.append(handle)
                labels.append(label)
            else:
                handles.append(_LegendToken())
                labels.append("")

    size = fontsize if fontsize is not None else float(mpl.rcParams["legend.fontsize"])
    fig = (
        target
        if hasattr(target, "get_facecolor") and not hasattr(target, "xaxis")
        else target.get_figure(root=True)
    )
    on_dark = is_dark_color(fig.get_facecolor()) if fig is not None else False  # type: ignore[union-attr]
    ink = DARK_INK if on_dark else INK

    extra_map = dict(kwargs.pop("handler_map", {}))
    extra_map[_LegendToken] = _ZeroWidthHandler()

    leg_kwargs: dict[str, Any] = {
        "ncol": ncols,
        "loc": loc,
        "frameon": frameon,
        "fontsize": size,
        "columnspacing": columnspacing,
        "handlelength": handlelength,
        "handletextpad": handletextpad,
        "handler_map": extra_map,
        **kwargs,
    }
    if bbox_to_anchor is not None:
        leg_kwargs["bbox_to_anchor"] = bbox_to_anchor

    leg = target.legend(handles, labels, **leg_kwargs)
    for index, text in enumerate(leg.get_texts()):
        if index in header_indices:
            text.set_fontweight("bold")
            text.set_color(ink)
    return leg


CATEGORY_ROW_STEP = 0.075  # of the axes height, between one row of category labels and the next


def label_rows(
    ax: Axes,
    positions: Sequence[float],
    rows: Sequence[Sequence[str]],
    *,
    sizes: Sequence[float] | None = None,
    colors: Sequence[Sequence[str] | str] | None = None,
    weights: Sequence[str] | None = None,
    step: float = CATEGORY_ROW_STEP,
    first_row: float = -0.02,
) -> list[Text]:
    """Stack several rows of labels under the category axis, each row a level of grouping.

    One row of tick labels can only say what each bar IS. A figure often has more to say about the
    same axis — what each bar is, then which model it belongs to, then how much data that model
    saw — and each of those is a level a reader takes in separately.

    A label may be given per position or once for the whole row, so a row naming a group spanning
    several bars is `["trained on 50 subjects"]` at the midpoint rather than the same string
    repeated. Positions and labels must agree in length otherwise.

    Placed in the axes' x-coordinate / figure-fraction transform, so the rows stay put when the
    value axis rescales. A caller writing this by hand reaches for `ax.get_xaxis_transform()` and
    picks the offsets one at a time, which is how three rows come out unevenly spaced.
    """
    # Checked before the loop: a row given ONE label spans the positions and is placed at their
    # midpoint, so zero positions divided by zero rather than saying what was missing.
    require(len(positions) > 0, "label_rows needs at least one position")
    drawn: list[Text] = []
    for index, labels in enumerate(rows):
        require(
            len(labels) in (1, len(positions)),
            f"row {index} has {len(labels)} labels for {len(positions)} positions",
        )
        places = [sum(positions) / len(positions)] if len(labels) == 1 else list(positions)
        row_color = None if colors is None else colors[index]
        for column, (place, label) in enumerate(zip(places, labels, strict=True)):
            drawn.append(
                ax.text(
                    place,
                    first_row - index * step,
                    label,
                    transform=ax.get_xaxis_transform(),
                    ha="center",
                    va="top",
                    fontsize=None if sizes is None else sizes[index],
                    fontweight="normal" if weights is None else weights[index],
                    color=_row_color(row_color, column),
                )
            )
    return drawn


def _row_color(row_color, column: int) -> str | None:
    """One colour for the whole row, or one per position.

    By the label's INDEX, not by looking its position up in the list. `places.index(place)` returns
    the FIRST match, so two categories sharing a position — which `bar_panel`'s `positions=` exists
    to allow, and which is exactly how a figure sets a non-comparable arm apart — both took the
    first one's colour, and the last row's colour was never used.
    """
    if row_color is None or isinstance(row_color, str):
        return row_color
    return row_color[column]


def _format_scale_tick(value: float, spec: str) -> str:
    """Format one colourbar tick with true Unicode minus and no signed zero (`+0` / `-0`)."""
    from ogviz.layout.ticks import typeset

    if abs(value) < 1e-9:
        cleaned = spec.replace("+", "")
        rendered = cleaned.format(0.0) if "{" in cleaned else (cleaned % 0.0)
        return rendered.replace("-0", "0").replace("\u22120", "0")
    rendered = spec.format(value) if "{" in spec else (spec % value)
    return typeset(rendered)


def color_scale(
    ax: Axes | None,
    mappable: ScalarMappable,
    *,
    cax: Axes | None = None,
    orientation: Literal["vertical", "horizontal"] = "vertical",
    label: str | None = None,
    ticks: Sequence[float] | None = None,
    tick_labels: Sequence[str] | None = None,
    value_format: str | None = None,
    tick_position: Literal["auto", "left", "right", "top", "bottom"] = "auto",
    width: float = 0.030,
    pad: float = 0.02,
    tick_size: float | None = None,
    label_size: float | None = None,
    label_pad: float | None = None,
    dark: bool | None = None,
) -> Colorbar:
    """The key that says what the colours MEAN, set in the house style.

    A colour scale is furniture, like the legend pill: it carries no value of its own and decides
    how hard the marks have to work. matplotlib's default bar is a boxed, black-outlined slab about
    twice this wide with tick marks on it, which on a warm page reads as a second panel competing
    with the one it describes. This is a thin strip with no outline on a light page (or a hairline
    slate frame on a dark imaging plate) and typeset minus signs throughout.

    Pass `cax` (a dedicated axes from `fig.add_axes` or a reserved `GridSpec` slot) for a shared
    scale across multiple panels, or `orientation="horizontal"` to avoid vertical pole-label
    inversion under multi-panel imaging plates. When `cax` is supplied, `ax` may be `None`.

    `ticks` names the values worth reading rather than letting matplotlib choose: on a diverging
    scale the ends and neutral point matter, and an automatic locator often misses them. Pass
    `value_format` (such as `"{:+.0f}"` or `"{:.1f}%"`) to format ticks with U+2212 minus signs
    while keeping zero unsigned (`0`, never `+0`).

    Returns the `Colorbar` so a caller can do more to it. Its axes is a real axes on the figure, so
    every QC check sees it — which is the point, and was checked: a scale added this way leaves the
    gate clean rather than being excused from it.
    """
    from matplotlib.ticker import FuncFormatter

    from ogviz.layout.ticks import typeset

    require(
        ax is not None or cax is not None,
        "color_scale needs either `ax` to attach beside or a dedicated `cax`",
    )
    require(
        orientation in ("vertical", "horizontal"),
        f"orientation must be 'vertical' or 'horizontal', got {orientation!r}",
    )
    owner = cax if cax is not None else ax
    assert owner is not None
    figure = owner.get_figure(root=True)
    require(figure is not None, "the axes must belong to a figure")
    if cax is not None:
        bar = figure.colorbar(  # type: ignore[union-attr]
            mappable, cax=cax, orientation=orientation, ticks=ticks
        )
    else:
        bar = figure.colorbar(  # type: ignore[union-attr]
            mappable, ax=ax, orientation=orientation, fraction=width, pad=pad, ticks=ticks
        )
    on_dark = is_dark_color(figure.get_facecolor()) if dark is None else dark  # type: ignore[union-attr]
    ink = DARK_INK if on_dark else MUTED_INK
    t_size = TICK_SIZE * SCALE_TYPE if tick_size is None else tick_size
    l_size = TICK_SIZE * SCALE_TYPE if label_size is None else label_size

    if on_dark:
        # Subtle hairline border keeps dark stops of a colourmap (e.g. inferno/magma zero) from
        # dissolving into the dark slate plate.
        bar.outline.set_visible(True)  # type: ignore[operator]
        bar.outline.set_edgecolor(DARK_BORDER)  # type: ignore[operator]
        bar.outline.set_linewidth(0.7)  # type: ignore[operator]
        bar.ax.tick_params(length=3.0, width=0.7, pad=3.0, colors=ink, labelsize=t_size)
    else:
        # matplotlib 3.10's stubs type `outline` so that this call does not check; 3.11's do. The
        # 3.10 CI leg never ran 3.10 until the workflow stopped `uv run` re-syncing, so it went
        # unseen.
        bar.outline.set_visible(False)  # type: ignore[operator]
        bar.ax.tick_params(length=0.0, colors=ink, labelsize=t_size)

    if tick_position != "auto":
        if orientation == "vertical":
            if tick_position not in ("left", "right"):
                raise AssertionError(
                    "vertical color_scale tick_position must be 'left' or 'right', "
                    f"got {tick_position!r}"
                )
            bar.ax.yaxis.set_ticks_position(tick_position)
            bar.ax.yaxis.set_label_position(tick_position)
        else:
            if tick_position not in ("top", "bottom"):
                raise AssertionError(
                    "horizontal color_scale tick_position must be 'top' or 'bottom', "
                    f"got {tick_position!r}"
                )
            bar.ax.xaxis.set_ticks_position(tick_position)
            bar.ax.xaxis.set_label_position(tick_position)

    if tick_labels is not None:
        # Passed through `typeset`, so a negative bound on the scale carries the same minus sign as
        # every other number in the figure. A bar labelled with an ASCII hyphen beside axis ticks
        # using U+2212 is exactly what `one_minus_sign` exists to catch, and it would be catching
        # this package rather than a caller. The caller supplies the WORDING; this owns the glyph.
        bar.set_ticklabels([typeset(text) for text in tick_labels])
    elif value_format is not None:
        axis = bar.ax.xaxis if orientation == "horizontal" else bar.ax.yaxis
        axis.set_major_formatter(
            FuncFormatter(lambda value, _pos, _spec=value_format: _format_scale_tick(value, _spec))
        )
    if label:
        bar.set_label(typeset(label), color=ink, size=l_size, labelpad=label_pad)
    return bar


# matplotlib's own name for the axes a colourbar lives on. Public in the sense that matters — it is
# what `Colorbar` sets and what every backend reads — where `cax._colorbar` is the private half of
# the same fact. Both are checked, because a figure this package did not draw has only the first.
COLOR_SCALE_LABEL = "<colorbar>"


def is_color_scale(ax: Axes) -> bool:
    """Whether this axes is a colour scale rather than a panel.

    A scale is a KEY. It is a strip a few pixels wide with its label drawn BESIDE it, and the checks
    that reason about panels have to know the difference: `text_wider_than_its_panel` measured a
    colourbar's own label against the strip it labels and reported it as 3 px too wide — true, and
    true of every colourbar ever drawn, because the label cannot fit inside a 18 px strip and is not
    meant to. That is the gate crying wolf, and it appeared the moment `effect_heatmap` and
    `spectrogram` started drawing scales by default.

    Read from the artist rather than tracked in this module, so it is right for a figure this
    package never touched — a project running `python -m ogviz.qc` over its own work gets the same
    answer as one built with `color_scale`.
    """
    return ax.get_label() == COLOR_SCALE_LABEL or hasattr(ax, "_colorbar")


def callout_arrow(
    ax: Axes,
    target: tuple[float, float],
    text_at: tuple[float, float],
    text: str,
    *,
    rad: float = 0.22,
    color: str | None = None,
    fontsize: float | None = None,
    fontweight: str = "bold",
    linewidth: float = 1.4,
    head_size: float = 10.0,
    knockout: bool = True,
    ha: str | None = None,
    va: str | None = None,
) -> Annotation:
    """Draw a curved callout arrow pointing from `text_at` to `target`.

    Replaces verbose `ax.annotate(..., arrowprops={...})` boilerplate with balanced arrowheads,
    smooth `arc3` curvature, automatic horizontal/vertical alignment away from the arrow tail, and
    an optional page-matched knockout box behind the label.
    """
    from ogviz.theme import knockout_bbox

    fig = ax.get_figure(root=True)
    on_dark = is_dark_color(fig.get_facecolor()) if fig is not None else False  # type: ignore[union-attr]
    ink = color if color is not None else (DARK_INK if on_dark else INK)
    size = fontsize if fontsize is not None else float(mpl.rcParams["xtick.labelsize"]) * 0.92
    resolved_ha = ha if ha is not None else ("left" if text_at[0] >= target[0] else "right")
    resolved_va = va if va is not None else ("bottom" if text_at[1] >= target[1] else "top")
    return ax.annotate(
        text,
        xy=target,
        xytext=text_at,
        ha=resolved_ha,
        va=resolved_va,
        fontsize=size,
        fontweight=fontweight,
        color=ink,
        bbox=knockout_bbox() if knockout else None,
        arrowprops={
            "arrowstyle": "-|>",
            "connectionstyle": f"arc3,rad={rad}",
            "color": ink,
            "lw": linewidth,
            "mutation_scale": head_size,
            "shrinkA": 4.0,
            "shrinkB": 4.0,
        },
        zorder=8,
    )
