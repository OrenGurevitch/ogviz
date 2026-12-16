"""How to read a finished figure — the questions every check asks first.

A check measures what was drawn, so it sees rectangles and lines and has to work out what they MEAN
before it can judge them. That work is shared: which way the panel runs, where its brackets sit,
which artists are marks and which are the frame, whether a label was placed against a particular
thing on purpose. Each of those is asked by several checks and must be answered the same way for all
of them — two checks disagreeing about what a backdrop is would report the same figure two ways.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from matplotlib.text import Text

from ogviz.layout.collision import line_points, quoted
from ogviz.layout.overlap import (
    opaque_backing,
)
from ogviz.orientation import read_orientation
from ogviz.tags import marked, value_of

if TYPE_CHECKING:
    from matplotlib.axes import Axes

    from ogviz.orientation import Orientation


def orientation_of(ax: Axes) -> Orientation:
    """The panel's orientation: what it recorded, or failing that what its marks suggest.

    The marks are a fallback for a figure this package did not draw. Inferring it where the answer
    was known produced the worst class of QC failure — a confident complaint about a correct
    figure. A grouped bar panel votes exactly once, and wrongly: `errorbar` keeps its bars and caps
    in a LineCollection, so the only two-point line is the zero baseline, whose y is constant, and
    the panel reads as horizontal. Brackets were then measured along x, none matched the bracket
    shape, and all five stars were reported as having no bracket under them.

    The vote itself is unchanged and still right for what it is: an IQR whisker is a two-point line
    on the group's centre, constant x in a vertical panel and constant y in a horizontal one.
    """
    recorded = read_orientation(ax)
    if recorded is not None:
        return recorded
    from matplotlib.container import BarContainer

    for container in ax.containers:
        if isinstance(container, BarContainer):
            return "horizontal" if container.orientation == "horizontal" else "vertical"
    vertical = horizontal = 0
    for line in ax.lines:
        points = line_points(line)
        xdata, ydata = points[:, 0], points[:, 1]
        if xdata.size != 2:
            continue
        if float(xdata[0]) == float(xdata[1]):
            vertical += 1
        elif float(ydata[0]) == float(ydata[1]):
            horizontal += 1
    return "horizontal" if horizontal > vertical else "vertical"


def _is_bracket(data: np.ndarray) -> bool:
    """A bracket is [edge, top, top, edge]: two equal middles, two equal lower ends.

    Counting four points alone is not enough — an error bar's cap is also a four-point line, and
    treating those as brackets reported a whole bar panel as an "uneven stack" with brackets 0 px
    apart. The shape is the discriminator.
    """
    if data.size != BRACKET_POINTS:
        return False
    edge_a, top_a, top_b, edge_b = (float(v) for v in data)
    return top_a == top_b and edge_a == edge_b and edge_a < top_a


BRACKET_POINTS = 4  # a bracket is drawn as four points: down, across, down


def brackets_of(ax: Axes) -> list:
    """The bracket lines on this axes: what was TAGGED, or failing that what looks like one.

    The same shape as `orientation_of` above, and for the same reason. `bracket_stack` marks every
    bracket it draws, so where the answer is known it is read rather than guessed; the shape test
    is the fallback for a figure this package did not draw.

    It was shape-only, and that disagreed with the rest of the package in two ways.

    A HIDDEN BRACKET WAS STILL MEASURED. Neither reader filtered on visibility, though
    `drawn_artists` and `filled_marks_over` both do — so hiding every bracket on a panel left
    `bracket_tops_px` still reporting one, and every check built on it (`ticks_in_the_headroom`,
    `significance_gaps`, `stack_spacing`) measuring ink that is not drawn.

    AND `layout/axis.py` ALREADY ASKED BY TAG. `_is_furniture` excludes a bracket from the data
    extent using `marked(line, "bracket")`, so a bracket-shaped line nobody tagged was furniture to
    one file and data to the other — one package, one artist, two answers. That is precisely the
    failure this module's own docstring says it exists to prevent.
    """
    # Asked of whether the tag is PRESENT, not whether the tagged line is showing. Filtering
    # visibility first meant that hiding a real bracket dropped the axes back to shape inference,
    # which then picked up whatever else happened to be bracket-shaped — the fallback firing on a
    # panel whose brackets are perfectly well known, just not drawn.
    claimed = [line for line in ax.lines if marked(line, "bracket")]
    if claimed:
        return [line for line in claimed if line.get_visible()]
    # Nothing on this axes claims to be a bracket, so it was not drawn by this package. Infer.
    axis = 1 if orientation_of(ax) == "vertical" else 0
    return [
        line for line in ax.lines if line.get_visible() and _is_bracket(line_points(line)[:, axis])
    ]


def bracket_tops_px(ax: Axes) -> list[float]:
    """Where each bracket's outer edge sits, in display pixels along the axis it grows on."""
    axis = 1 if orientation_of(ax) == "vertical" else 0
    tops = []
    for line in brackets_of(ax):
        data = line_points(line)[:, axis]
        point = (0.0, float(np.max(data))) if axis == 1 else (float(np.max(data)), 0.0)
        tops.append(float(ax.transData.transform(point)[axis]))
    return sorted(tops)


def drawn_artists(ax) -> list:
    """Everything on one axes that a reader can see, in one list."""
    from ogviz.layout.overlap import drawn_tick_labels
    from ogviz.layout.titles import axes_titles

    items: list = [
        *ax.texts,
        *axes_titles(ax),
        *ax.lines,
        *ax.patches,
        *ax.collections,
    ]
    for label in (ax.xaxis.label, ax.yaxis.label):
        if label.get_visible() and label.get_text().strip():
            items.append(label)
    legend = ax.get_legend()
    if legend is not None and legend.get_visible():
        items.append(legend)
    if ax.axison:
        items += drawn_tick_labels(ax)
    return [artist for artist in items if artist.get_visible()]


def is_backdrop(artist) -> bool:
    """A shaded region text is MEANT to sit on — a highlighted column, a reference band.

    Not a mark: it carries no value of its own and is there to tint the marks that do. Text over it
    is the design, and the value labels knock out to its colour rather than to the page precisely so
    they stay readable on it.
    """
    return bool(marked(artist, "backdrop"))


def is_text(artist) -> bool:
    """Whether `artist` is a text artist — asked by TYPE, never by `hasattr(a, "get_text")`.

    Duck-typing this is wrong in matplotlib, and the way it is wrong crashes rather than misjudges.
    `QuadContourSet` inherits `ContourLabeler.get_text`, which is a FORMATTER — it takes `(lev,
    fmt)` and returns the string for one contour level. So a contour set answers `hasattr` yes,
    and every site that then called `get_text()` with no arguments raised `TypeError: get_text()
    missing 2 required positional arguments`. Reported from a project whose figure draws contours:
    the audit did not fail the figure, it died on it, which is worse — a gate that crashes tells a
    caller nothing about their figure.

    Three sites duck-typed it, and each broke differently, which is why this is one function:
    `artist_name` crashed on the call; `knocked_out_over` passed the `hasattr` guard and reached
    `opaque_backing`, which asks for `get_bbox_patch` that a contour has not got; and
    `colliding_ink` counted a contour as TEXT, so a contour overlapping a mark was reported as a
    label collision instead of being passed over as one mark meeting another, which is a chart.

    `Text` is the right test and not too narrow: `Annotation` subclasses it, and tick labels,
    titles and legend entries are all `Text`.
    """
    return isinstance(artist, Text)


def artist_name(artist) -> str:
    if is_text(artist):
        return repr(quoted(artist.get_text()))
    return type(artist).__name__


def is_excused(label, other) -> bool:
    """Whether `label` is deliberately placed against `other`, and only against `other`.

    An anchored label is pardoned for touching the thing it labels — a star over its bracket, a
    value printed past its own whisker. It is not pardoned for landing on anything else. Treating
    the flag as a blanket exemption is what let a reference-line label sit on a bar without a word:
    the label is pinned to its line vertically and free to slide along it, so the one axis it could
    actually be wrong on was the one being excused.
    """
    anchor = value_of(label, "anchor", None)
    if anchor is not None and anchor is other:
        return True
    # A star in a stack sits between its own bracket and the next one up, and how close it may come
    # to either is measured by `significance_gaps` and `stack_spacing` — in points of ink, against
    # the glyph's own extents, far more precisely than "these two share a pixel". Contact there is
    # their business, not this check's.
    return bool(marked(label, "bracket_star")) and bool(marked(other, "bracket"))


def knocked_out_over(label, other) -> bool:
    """Whether `label` carries an opaque box that hides `other` where the two overlap.

    A knockout is the sanctioned way for a value label to stay legible over a rule, and it works:
    on the figure that raised this, the label and a reference edge shared 62 px of ink and NONE of
    those pixels were visible — the box covered every one. Reporting them is the "gate that cries
    wolf" failure, and it appeared the moment a band grew dashed edges under labels with boxes.

    Paint order decides it, so a box under the other artist excuses nothing.
    """

    if not is_text(label) or label.get_zorder() < other.get_zorder():
        return False
    return opaque_backing(label) is not None


GAP_TOLERANCE_PX = 1.5  # rendering rounds to the pixel grid; past this it is a real drift


def bracket_spans_px(ax: Axes) -> list[tuple[float, float, float]]:
    """Each bracket as (outer edge, near end, far end) in display pixels.

    The ends matter because two brackets only have to clear each other when they OVERLAP along the
    category axis. Two independent comparisons side by side in one panel — one spanning the first
    pair of groups, one the last — cannot collide however close their heights are, and reporting
    them as a crowded stack is a complaint about a figure that is right.
    """
    upright = orientation_of(ax) == "vertical"
    value_axis, category_axis = (1, 0) if upright else (0, 1)
    spans: list[tuple[float, float, float]] = []
    for line in brackets_of(ax):
        points = line_points(line)
        along, across = (points[:, 1], points[:, 0]) if upright else (points[:, 0], points[:, 1])
        top = float(np.max(along))
        near, far = float(np.min(across)), float(np.max(across))

        def at(value: float, axis: int, other: float = 0.0) -> float:
            point = (other, value) if axis == 1 else (value, other)
            return float(ax.transData.transform(point)[axis])

        spans.append(
            (
                at(top, value_axis),
                at(near, category_axis),
                at(far, category_axis),
            )
        )
    return sorted(spans)


def filled_marks_over(ax: Axes, box, zorder: float) -> list:
    """Collections above `zorder` whose FILLED OUTLINE actually enters `box`.

    HERE rather than beside either caller, because `buried_baselines` and `raise_buried_lines`
    both need it and a check and its repair disagreeing about what buries a line is exactly the
    failure this module exists to prevent — the gate would report a covered spine the repair then
    declined to lift.

    The narrow pre-filter that closes the collection gap without the box test's false positives.
    Two conditions, and each rules out one half of the problem:

    A POINT CLOUD IS EXCLUDED OUTRIGHT. `point_offsets` identifies it — one marker path repeated at
    many offsets. Its bounding box spans the whole cloud and overlaps the spine while every dot is
    somewhere else, which is exactly what made adding `ax.collections` to the box test fail 17
    tests. A cloud cannot cover a line the way a filled body can.

    THE REST ARE TESTED AS PATHS, not as boxes. `Path.intersects_bbox(..., filled=True)` asks
    whether the shape itself enters the rectangle, which for a `fill_between` band is the question
    — and for a violin body correctly answers no when the body does not reach the axis.

    The z-order condition does most of the work in practice: matplotlib gives a collection zorder 1
    and a spine 2.5, so a default `fill_between` is UNDER the frame and never arrives here. What
    does arrive is a collection someone deliberately raised over the spine, which is the defect.
    """
    from ogviz.layout.collision import point_offsets

    found = []
    for collection in ax.collections:
        if not collection.get_visible() or collection.get_zorder() <= zorder:
            continue
        if point_offsets(collection) is not None:
            continue
        transform = collection.get_transform()
        if any(
            path.transformed(transform).intersects_bbox(box, filled=True)
            for path in collection.get_paths()
        ):
            found.append(collection)
    return found
