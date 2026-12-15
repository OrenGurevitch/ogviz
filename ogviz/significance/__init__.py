"""Significance brackets whose stars belong to the line beneath them.

The problem this module exists for: asterisks float high inside their layout box. Measured at
18 pt in a sans face (the house `STAR_SIZE` is 20; the proportions hold): the visible ink of
`***` runs roughly 5-13 pt above the baseline while the box also covers a
descender ~5 pt *below* it. Anchoring with `va="bottom"` therefore parks the glyph ~10 pt above
its own bracket even when the box is one pixel away, and in a stack of brackets the star reads
as belonging to the line ABOVE it. Nudging the y offset by hand fixes one figure and breaks the
next, because the error is in points while the nudge is in data units.

`bracket_stack` measures the glyph's ink with `TextPath` and anchors THAT: the ink bottom sits
`INK_GAP_PX` above its own bracket and `STACK_GAP_PX` below the next. Both are pixels, so the
asymmetry survives any font size, figure size or data range.

Ported from the sibling project that solved this first.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath

from ogviz import units
from ogviz.orientation import (
    is_vertical,
    place_many,
    require_linear_value_axis,
    stamp_orientation,
)
from ogviz.tags import mark, marked, value_of
from ogviz.theme import INK, MUTED_INK, STAR_SIZE, WORD_LABEL_SIZE

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from matplotlib.axes import Axes
    from matplotlib.figure import Figure

    from ogviz.orientation import Orientation

NOT_SIGNIFICANT = "n.s."  # the wording this module owns; other modules read it, never repeat it
INK_GAP_PX = 3.0  # star ink to its OWN bracket
STACK_GAP_PX = 26.0  # star ink to the NEXT bracket up — must stay >> INK_GAP_PX
TICK_FRACTION = 0.022  # bracket end-tick length, as a fraction of the data span


def stars(p: float, *, ns: str = NOT_SIGNIFICANT) -> str:
    """Conventional significance stars; `ns` (default `"n.s."`) when nothing clears 0.05.

    Pass `ns=""` to suppress non-significant labels: `bracket_stack` skips any comparison whose
    label is empty, so passing `label_for=lambda p: spaced_stars(p, ns="")` draws brackets only for
    comparisons that clear 0.05.

    A p outside [0, 1] is refused rather than mapped: everything below 0.001 becomes three stars,
    so a sign error or an uninitialised value upstream would otherwise print as the most
    significant result on the figure.

    RAISED rather than asserted, because `python -O` deletes an `assert` - measured, `stars(-5.0)`
    returned `"***"` under that flag, which is the exact outcome this refusal exists to prevent.
    Every check in this package on a number a CALLER passed in is written this way for that reason.
    """
    if not 0.0 <= p <= 1.0:
        raise AssertionError(f"p must be in [0, 1], got {p}")
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return ns


STAR_SEPARATOR = "\u2009\u2009"  # two thin spaces: wider than one space, tighter than two


def spaced_stars(p: float, *, ns: str = NOT_SIGNIFICANT) -> str:
    """Stars with breathing room, which reads better than "***" at any size. `ns` unchanged.

    The separator is two THIN spaces rather than a word space: an asterisk is narrow and sits
    high, so a full space between two of them reads as a gap in the label rather than as spacing.
    """
    label = stars(p, ns=ns)
    return STAR_SEPARATOR.join(label) if label and set(label) <= {"*"} else label


def ink_bounds_points(text: str, fontsize: float, *, weight: str = "bold") -> tuple[float, float]:
    """(bottom, top) of the visible ink relative to the baseline, in points."""
    return ink_extents_points(text, fontsize, axis=1, weight=weight)


def ink_extents_points(
    text: str, fontsize: float, *, axis: int, weight: str = "bold"
) -> tuple[float, float]:
    """Ink bounds along one axis: vertical uses the baseline-relative height, horizontal the width.

    A bracket that grows rightward must be cleared by the label's WIDTH. Reusing the vertical ink
    there offsets a star by its own height, which lands it back on its bracket.

    The VERTICAL measurement drops whitespace first. `TextPath` emits an empty contour at the
    origin for a space, and `get_extents` counts it, so the ink bottom of "* * *" measured as 0.0
    instead of 7.7 pt, so every spaced star was placed 7.7 pt too low while a lone "*" was placed
    correctly. Width keeps the spaces, since they are part of how wide the label is.
    """
    font = FontProperties(size=fontsize, weight=weight)
    if axis == 0:
        box = TextPath((0, 0), text, prop=font).get_extents()
        return float(box.x0), float(box.x1)
    inked = "".join(character for character in text if not character.isspace())
    if not inked:
        return 0.0, 0.0
    box = TextPath((0, 0), inked, prop=font).get_extents()
    return float(box.y0), float(box.y1)


WORD_LABEL_RATIO = WORD_LABEL_SIZE / STAR_SIZE


def label_size(label: str, star_size: float) -> float:
    """How big a bracket label is set, decided by what it IS rather than by the caller.

    "***" is three glyphs and "n.s." is a word. Set at one size they do not read as one family: the
    word carries several times the ink and dominates a panel where some comparisons clear the
    threshold and some do not, which inverts the emphasis — the non-result shouts.

    Sized here rather than passed in, because the caller does not choose the text either: it comes
    from `stars(p)` or from a project's own `label_for`, and the rule should hold for both.
    """
    inked = label.replace("\u2009", "").replace(" ", "")
    if inked and set(inked) == {"*"}:
        return star_size
    return star_size * WORD_LABEL_RATIO


def bracket_stack(
    ax: Axes,
    comparisons: Sequence[tuple[float, float, float]],
    *,
    start: float,
    span: float,
    fontsize: float = STAR_SIZE,
    linewidth: float = 1.6,
    line_color: str = MUTED_INK,
    text_color: str = INK,
    fontweight: str = "bold",
    spaced: bool = True,
    label_for: Callable[[float], str] | None = None,
    orientation: Orientation = "vertical",
    draw: bool = True,
) -> float:
    """Stack brackets bottom-up, each star anchored by its ink. Returns the topmost ink top.

    `comparisons` is [(x_left, x_right, p), ...] in the order they should stack, lowest first.
    `start` is the data y of the first bracket and `span` sets the end-tick length.

    `draw=False` measures where the stack would reach and adds nothing, so a caller can reserve
    exactly the room it needs. Predicting that room arithmetically is circular — the stack
    advances in pixels, and reserving more room rescales the axis, which changes what a pixel is
    worth — so measure it instead.

    ogviz owns where the label sits, never what it says: a project that writes "" for
    non-significant where another writes "n.s." passes its own `label_for`. A BLANK label draws no
    bracket at all and takes no room in the stack, so the two conventions give structurally
    different figures rather than different text: writing "" is choosing to show only what cleared.
    """
    if not comparisons:
        return start
    # A LOG VALUE AXIS IS REFUSED, as `group_violins`' marks and `value_ticks` refuse one. The end
    # ticks are `span * TICK_FRACTION` in data units and the stack advances by converting pixels
    # through one ratio; on a log axis neither means anything, and a bracket started at 1 on a
    # 1-to-10000 axis with a span of 999 put its end ticks at -21, below anything a log axis can
    # draw. Measuring the ticks in pixels would fix that one number and leave `span` meaningless.
    require_linear_value_axis(ax, orientation, "bracket_stack")
    # Before anything is drawn, and even for `draw=False`: the panel this stack belongs to may have
    # nothing else that reveals which way it runs, and a bracket is the artist QC most needs to
    # measure along the right axis.
    stamp_orientation(ax, orientation)
    figure = ax.get_figure(root=True)
    assert figure is not None, "the axes must belong to a figure"
    from ogviz.layout.render import render_now

    render_now(figure)  # realise a renderer so transforms are meaningful
    px_per_pt = units.px_per_point(figure)
    tick = span * TICK_FRACTION
    upright = is_vertical(orientation)
    # The ink measurement is along the axis the bracket grows on. Vertical brackets stack
    # upward, so that is screen y; horizontal ones grow rightward, so it is screen x.
    axis = 1 if upright else 0
    if label_for is None:
        label_for = spaced_stars if spaced else stars

    y = top = start
    for x_left, x_right, p in comparisons:
        label = label_for(p)
        if not label:
            continue
        bracket = None
        if draw:
            (bracket,) = ax.plot(
                *place_many(
                    orientation,
                    [x_left, x_left, x_right, x_right],
                    [y - tick, y, y, y - tick],
                ),
                color=line_color,
                lw=linewidth,
                zorder=10,
            )
            mark(bracket, "bracket")
        size = label_size(label, fontsize)
        ink_low, ink_high = (
            v * px_per_pt
            # The same weight the label is set in: the placement is measured from the glyph's ink,
            # and a lighter weight is a different glyph shape. Measuring bold and drawing regular
            # would offset every label in the stack by the difference.
            for v in ink_extents_points(label, size, axis=axis, weight=fontweight)
        )
        # Place the BASELINE so that the ink bottom lands INK_GAP_PX beyond this bracket.
        anchor = units.value_to_px(ax, y, orientation=orientation)
        baseline_px = anchor + INK_GAP_PX - ink_low

        def at(pixels: float) -> float:
            return units.px_to_value(ax, pixels, orientation=orientation)

        label_x, label_y = place_many(orientation, (x_left + x_right) / 2, at(baseline_px))
        if draw:
            drawn = ax.text(
                label_x,
                label_y,
                label,
                ha="center" if upright else "left",
                va="baseline" if upright else "center",
                fontsize=size,
                fontweight=fontweight,
                color=text_color,
                zorder=10,
            )
            # Placed against its own bracket on purpose; `significance_gaps` owns that
            # relationship and measures it far more precisely than a box test could.
            mark(drawn, "bracket_star")
            mark(drawn, "anchored")
            mark(drawn, "anchor", bracket)  # its own line, only
        top = at(baseline_px + ink_high)
        y = at(baseline_px + ink_high + STACK_GAP_PX)
    return top


def significance_row(
    ax: Axes,
    comparisons: Sequence[tuple[float, float, float]],
    *,
    start: float,
    span: float,
    **kwargs,
) -> float:
    """Every bracket at ONE height, for one comparison per category across a panel.

    `bracket_stack` stacks bottom-up, right for several comparisons WITHIN a group and wrong for a
    panel of seven categories each carrying its own test: those brackets are siblings and belong on
    one line. Getting that from the stack meant seven separate calls of one comparison each — the
    workaround a project wrote, and the one that surfaced the orientation bug, since seven
    one-bracket stacks is not a shape the checks were built to read.

    Returns the topmost ink top, so a caller can reserve room the same way.
    """
    tops = [
        bracket_stack(ax, [comparison], start=start, span=span, **kwargs)
        for comparison in comparisons
    ]
    return max(tops, default=start)


def settle_bracket_labels(fig: Figure) -> list[str]:
    """Re-anchor every bracket label to its own bracket, in the pixels as they now are.

    The gap between a star's ink and its bracket is chosen in PIXELS, the only unit in which "3 px
    of air" means anything. Anything that rescales the value axis afterwards — `ax.margins`,
    a `tight_layout`, a shared scale applied across a grid — moves the bracket through the data
    transform while the ink offset, measured in points, stays put. The gap therefore changes, and it
    changes by DIFFERENT amounts for labels set at different sizes: on a real figure whose builder
    called `ax.margins(y=0.36)` after drawing, the asterisks ended 7.5 px above their brackets and
    the smaller `n.s.` 0.9 px above its own — touching.

    Re-settling at save time makes the placement independent of what a caller does next — the same
    argument that moved the caption out of `panel_row` and into `settle_caption`.

    Returns what moved, for the same reason `repair` does: a silent adjustment is unreviewable.
    """
    import numpy as np

    from ogviz.layout.render import render_now
    from ogviz.orientation import read_orientation

    render_now(fig)
    px_per_pt = units.px_per_point(fig)
    moved: list[str] = []
    for ax in fig.axes:
        orientation = read_orientation(ax) or "vertical"
        axis = 1 if is_vertical(orientation) else 0
        for text in ax.texts:
            bracket = value_of(text, "anchor", None)
            if not marked(text, "bracket_star") or bracket is None:
                continue
            along = bracket.get_ydata() if axis == 1 else bracket.get_xdata()
            top = float(np.max(np.asarray(along, dtype=float)))
            ink_low, _high = ink_extents_points(
                text.get_text(),
                float(text.get_fontsize()),
                axis=axis,
                weight=str(text.get_fontweight()),
            )
            anchor_px = units.value_to_px(ax, top, orientation=orientation)
            baseline_px = anchor_px + INK_GAP_PX - ink_low * px_per_pt
            settled = units.px_to_value(ax, baseline_px, orientation=orientation)
            position = list(text.get_position())
            if abs(position[axis] - settled) < 1e-12:
                continue
            position[axis] = settled
            text.set_position((position[0], position[1]))
            moved.append(f"re-anchored {text.get_text()!r} to its bracket")
    return moved
