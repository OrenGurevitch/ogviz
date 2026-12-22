"""Whether the parts of a figure ended up where the layout intended.

These are the checks with a memory: each compares what is on the page against something the drawing
code recorded when it knew the answer — a mean row that a grid put on one line, a layout the engine
declined to apply, the headroom a bracket stack reserved. A figure can be perfectly legible and
still have quietly lost one of those, which is why none of them shows up as a collision.
"""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING

from matplotlib.container import BarContainer

from ogviz.layout.axis import drawn_value_extent
from ogviz.layout.bounds import panel_prefix
from ogviz.layout.collision import quoted
from ogviz.layout.render import ensure_rendered
from ogviz.layout.titles import axes_titles
from ogviz.orientation import is_vertical
from ogviz.qc.reading import (
    bracket_tops_px,
    orientation_of,
)
from ogviz.qc.typography import _NUMERIC_TICK
from ogviz.tags import marked, value_of
from ogviz.units import value_to_px

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.axis import Axis
    from matplotlib.figure import Figure


def _is_tickless_image_panel(ax: Axes) -> bool:
    """Whether `ax` is a 2-D spatial image slice with no tick scale of its own.

    A slice panel shows a full image frame (`imshow`) with ticks hidden; any contour or ROI patch
    drawn over the slice sits inside that fixed field of view rather than defining a 1-D value
    scale whose limits should be tightened around the contour.
    """
    return bool(ax.images) and len(ax.get_xticks()) == 0 and len(ax.get_yticks()) == 0


def _draws_anything(ax: Axes) -> bool:
    """Whether this axes carries VISIBLE marks of any kind, whatever kind they are."""
    return any(artist.get_visible() for artist in (*ax.collections, *ax.patches, *ax.lines))


def mean_rows_unaligned(fig: Figure) -> list[str]:
    """Panels sharing a value scale must print their means on one line, at one size.

    Four rows at four heights read as four different kinds of number. The row's distance from the
    frame is a visual constant a reader uses without noticing, and it only means something if it is
    the same in every panel being compared.

    Only checked where the panels genuinely share a scale — panels on different scales are separate
    figures that happen to share a page, and there is no line for them to share.
    """
    rows = [
        (ax, text)
        for ax in fig.axes
        if ax.get_visible()
        for text in ax.texts
        if marked(text, "mean_row")
    ]
    if len({id(ax) for ax, _text in rows}) < 2:
        return []
    # The VALUE axis, whichever screen axis that is. A row of printed means only exists on a
    # vertical panel today, so reading `get_ylim` was right and looked like a fact about y.
    scales = {
        tuple(
            round(v, 9)
            for v in (ax.get_ylim() if orientation_of(ax) == "vertical" else ax.get_xlim())
        )
        for ax, _text in rows
    }
    if len(scales) > 1:
        return []
    heights = {round(_value_position(text, orientation_of(ax)), 6) for ax, text in rows}
    sizes = {round(float(text.get_fontsize()), 3) for _ax, text in rows}
    complaints = []
    if len(heights) > 1:
        complaints.append(
            f"printed means sit at {len(heights)} different heights: {sorted(heights)}"
        )
    if len(sizes) > 1:
        complaints.append(f"printed means are set at {len(sizes)} different sizes: {sorted(sizes)}")
    return complaints


def rows_outside_their_panel(fig: Figure) -> list[str]:
    """A printed mean must land between the frame and the marks it belongs to.

    The failure this exists for put the row at -0.25 on an axis running 0.0004 to 0.006 — off the
    panel entirely — because the code measuring "the lowest mark" was reading a scatter's MARKER
    OUTLINE instead of its offsets, and a marker outline is a unit circle about the origin whatever
    the data is. On values of order one that is a small error; on values of order 0.001 the answer
    is not on the page.

    Cheap, and it asks the question directly rather than trusting the measurement that failed.
    """
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        rows = [text for text in ax.texts if marked(text, "mean_row")]
        if not rows:
            continue
        orientation = orientation_of(ax)
        extent = drawn_value_extent(ax, orientation=orientation)
        if extent is None:
            continue
        floor, _top = _value_span(ax)
        for text in rows:
            where = _value_position(text, orientation)
            if not floor <= where <= extent[0]:
                complaints.append(
                    f"the printed mean {quoted(text.get_text())!r} sits at {where:g}, outside "
                    f"the band between the frame ({floor:g}) and the lowest mark ({extent[0]:g})"
                )
    return complaints


def layout_not_applied(fig: Figure) -> list[str]:
    """A figure whose layout engine declined, and which is therefore on default margins.

    `tight_layout` warns and does nothing when the axis decorations will not fit the rect it was
    given, leaving whatever margins were already set. `fit_under_header` catches that and returns
    whether it ran — and nothing read the answer, so a figure could be laid out by nobody and look
    merely a bit loose. Recorded on the figure so the gate can say it out loud.

    Not fatal on its own: default margins are usually survivable and the rest of the checks still
    measure what was actually drawn. It is here because "nobody laid this out" should be a sentence
    someone reads, not a warning swallowed by a build log.

    A figure whose gridspec PINS its own margins is deliberately NOT reported: it carries
    `layout_pinned` rather than `layout_refused`. `panel_row` and `panel_grid` both pin,
    `tight_layout` skips every axes when they do, and that is the arrangement working as intended —
    a complaint would fire on every figure either of them builds. Whether those pinned margins are
    wide ENOUGH is a different question, and `text_off_canvas` and `clipped_artists` are the ones
    that ask it.

    The complaint QUOTES matplotlib's reason. The tag carried one from the start "so the gate can
    say which of the two happened", and the gate never read it.
    """
    if marked(fig, "layout_refused"):
        reason = str(value_of(fig, "layout_refused", "")).strip()
        return [
            "the layout engine declined — the decorations do not fit, so this figure kept default "
            "margins. Give it more height, or shorten what grows out of the axes"
            + (f" (matplotlib: {reason})" if reason else "")
        ]
    return []


def panels_disagree_about_ticks(fig: Figure) -> list[str]:
    """Panels on one value scale must carry the same value ticks.

    The rules are what a reader compares panels with, so different rules in each panel make the
    same height look like different heights. A grid arrived with five in one row and eight in the
    next, because each panel chose its own from its own data before the scale was shared.

    Only checked where the panels genuinely share a scale — panels on different scales are separate
    figures that happen to share a page.

    It used to skip any axes with no `collections`, which is every panel that is not a violin or a
    scatter: measured, two BAR panels on one 0-2.5 scale carrying three ticks and five produced no
    complaint at all, which is the defect this exists for, on the panel type most likely to have it.
    The filter was a leftover from the violin grid it was written against. What replaces it is a
    question about the panel rather than about its artist types — does it draw anything at all.
    """
    scales: dict[tuple[float, float], set[tuple[float, ...]]] = {}
    for ax in fig.axes:
        if not ax.axison or not ax.get_visible() or not _draws_anything(ax):
            continue
        upright = orientation_of(ax) == "vertical"
        low, high = ax.get_ylim() if upright else ax.get_xlim()
        key = (round(low, 9), round(high, 9))
        drawn = ax.get_yticks() if upright else ax.get_xticks()
        ticks = tuple(round(float(t), 9) for t in drawn if low <= t <= high)
        scales.setdefault(key, set()).add(ticks)
    complaints = []
    for (low, high), sets in scales.items():
        if len(sets) > 1:
            counts = sorted(len(one) for one in sets)
            complaints.append(
                f"panels sharing the scale {low:g}..{high:g} carry different value ticks "
                f"({counts} of them) — the rules a reader compares the panels with disagree"
            )
    return complaints


def _value_span(ax: Axes) -> tuple[float, float]:
    """The limits of the VALUE axis, whichever screen axis that is."""
    return ax.get_ylim() if orientation_of(ax) == "vertical" else ax.get_xlim()


def _value_ticks(ax: Axes) -> list[float]:
    ticks = ax.get_yticks() if orientation_of(ax) == "vertical" else ax.get_xticks()
    return [float(tick) for tick in ticks]


def _value_position(text, orientation: str) -> float:
    """The value coordinate of a text placed in data coordinates."""
    x, y = text.get_position()
    return float(y if orientation == "vertical" else x)


def _sharing_the_value_axis(ax: Axes) -> list[Axes]:
    group = ax.get_shared_y_axes() if orientation_of(ax) == "vertical" else ax.get_shared_x_axes()
    return list(group.get_siblings(ax))


def _on_one_scale(fig: Figure, ax: Axes) -> list[Axes]:
    """Every visible panel this one is deliberately on one value scale with, itself included.

    Two ways onto one scale, and both count: matplotlib's own `sharey=True`, and this package's
    `shared_scale` tag, which `share_value_limits` and `coupling_panels` set on panels whose limits
    they made equal without linking the axes. Each check that asks "does anything on this scale use
    the room" has to ask it of the same group, or one forgives a shared grid the other refuses.
    """
    group = [other for other in _sharing_the_value_axis(ax) if other.get_visible()]
    if marked(ax, "shared_scale"):
        group += [
            other
            for other in fig.axes
            if other not in group and other.get_visible() and _same_scale(other, ax)
        ]
    return group


def _data_reach(ax: Axes) -> float | None:
    """The highest value any mark reaches, or None where the panel draws no marks."""
    extent = drawn_value_extent(ax, orientation=orientation_of(ax))
    return extent[1] if extent is not None else None


def ticks_in_the_headroom(fig: Figure) -> list[str]:
    """A value tick above every mark on the panel, in the space reserved for brackets.

    The space above the data is layout, held open so a bracket stack has somewhere to go. A tick
    and its gridline there say a measurement could sit at that height when none can, and they make
    panels disagree for no reason a reader can see — one whose stack happens to clear a round
    number carries an extra rule, its neighbour does not, and the two are meant to be compared.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if (
            not ax.axison
            or not ax.get_visible()
            or marked(ax, "pinned_scale")
            or not bracket_tops_px(ax)
        ):
            # A panel with its axis off shows no ticks to be in anyone's headroom.
            # No stack, so nothing is being held open. A scatter with a top margin is ordinary
            # breathing room, not reserved space, and ticks in it are the axis doing its job.
            continue
        # Across everything on this panel's scale — linked or tagged — not just this panel. Two
        # panels deliberately on ONE scale — a blocks panel beside its condition averages, so the
        # two stay comparable — have a tick that is real on the left and above every mark on the
        # right, and a per-axes reach reported the right one for a tick the shared scale requires.
        # The check survives: a tick above ALL the shared data is still in the headroom.
        reaches = [_data_reach(sibling) for sibling in _on_one_scale(fig, ax)]
        measured = [value for value in reaches if value is not None]
        if not measured:
            continue
        reach = max(measured)
        _low, high = _value_span(ax)
        stray = [tick for tick in _value_ticks(ax) if reach + 1e-9 < tick <= high]
        # One tick above the marks is the axis closing the data in, and is wanted: without it a
        # coarse axis leaves the top of a violin with nothing to read against. Two or more is a
        # ladder climbing through the space held open for brackets.
        if len(stray) > 1:
            complaints.append(
                f"ticks {stray[1:]} climb above the marks into the bracket headroom "
                f"(one bracketing tick at {stray[0]:g} is expected)"
            )
    return complaints


# A header clearing the panels by less than this reads as crowded rather than as deliberate.
# ADVISORY, and the number is this package's own — importing the one it was borrowed from would
# have been wrong. Measured 2026-08-13 across the gallery, header bottom against the highest panel
# text below it: the tightest shipped figure clears by 17.6 px, the next by 18.3, then 26.6 and
# 36.4, with a median of 52. The idea came from a project with roomier headers, whose own floor
# would complain about two figures that ship here and are correct. So the floor sits below
# everything shipped, as a regression guard rather than a target: a figure that drops under 12 px
# has changed for a reason worth looking at.
CROWDED_HEADER_PX = 12.0


def _visible(texts) -> list:
    return [text for text in texts if text.get_text().strip() and text.get_visible()]


def header_crowds_the_panels(fig: Figure, *, floor: float = CROWDED_HEADER_PX) -> list[str]:
    """A figure header sitting closer to the panels' own text than reads as deliberate.

    The one pair of labels no overlap rule catches, because they are positioned by two mechanisms
    that do not know about each other: a header is laid out against the CANVAS and a panel title
    against its AXES. `text_overlaps` fires when they touch, and a figure is uncomfortable well
    before that — several rounds of "this is too tight" have been caught by eye here and by nothing
    else, which is what makes it worth a number.

    ONLY WHEN THE GAP IS POSITIVE, and that is not a detail. Measured naively — the lowest figure
    text against the highest panel text anywhere — two gallery figures come back hundreds of pixels
    NEGATIVE: a table panel's top row of cells and a coupling grid's upper scatter legitimately sit
    above where the header ends, and neither is crowding anything. A negative gap means either a
    real overlap, which `text_overlaps` owns and reports properly, or text that is not in the
    header's band at all. So this speaks only about the case it can actually judge — clear, but
    not clear enough — and stays silent on the rest rather than inventing a complaint.

    Advisory. It is a judgement about comfort, and `guard` reports it beside `dead_space` rather
    than failing a build on it.
    """
    ensure_rendered(fig)
    header = _visible(fig.texts)
    panel = _visible([text for ax in fig.axes if ax.get_visible() for text in ax.texts])
    panel += [text for ax in fig.axes if ax.get_visible() for text in axes_titles(ax)]
    if not header or not panel:
        return []
    lowest = min(text.get_window_extent().y0 for text in header)
    below = [text for text in panel if text.get_window_extent().y1 <= lowest]
    if not below:
        return []
    gap = lowest - max(text.get_window_extent().y1 for text in below)
    if gap >= floor:
        return []
    return [
        f"the header clears the panels' own text by {gap:.0f} px, under the {floor:.0f} px that "
        "reads as deliberate — lower the panels, or shorten the subtitle"
    ]


# A label further than this from the middle of the marks it names is not naming them. Measured
# 2026-08-13: an ordinary unpadded panel sits at 0.00 px against this reference at every figure
# size and tick count tried, and a panel holding bracket headroom at 154 — so signal and noise are
# separated with wide margin and the floor only has to sit between them. It is not a comfort
# judgement like `header_crowds_the_panels`: a label centred on reserved headroom names empty space.
LABEL_OFF_ITS_MARKS_PX = 8.0


def value_label_off_its_marks(fig: Figure, *, floor: float = LABEL_OFF_ITS_MARKS_PX) -> list[str]:
    """An axis label centred on the axes box rather than on the marks it names.

    matplotlib centres an axis label on the axes rectangle, which is correct for a panel whose data
    fills it. This package pads panels asymmetrically ON PURPOSE — a violin panel grows its top for
    a bracket stack, `central_clearance` holds a lane at the bottom for a printed mean — and
    `ticks_over_data` then drops the ticks that would sit in that headroom, because nothing can be
    measured there. The marks end up low in the box and the label stays at the box's middle,
    floating in the reserved space with nothing beside it.

    So the panel is mislabelled in a way no overlap or clipping rule can see: nothing collides,
    nothing leaves the canvas, and the label simply names a part of the axis that carries no data.
    It was found by a reader looking at a figure, which is the definition of a defect this package
    should have caught.

    Measured against the MARKS, not the ticks and not the spine — `settle_axis_labels` records what
    each of those two wrong references cost, and both of them pass on the broken figure or fire on
    a correct one.

    `save` runs `settle_axis_labels` and this stays quiet for anything written through it. What it
    catches is a figure saved another way, or a label a caller placed by hand — and `repair` fixes
    it, so `--fix` closes it without a decision.

    `guard()` REPORTS this and does not repair it, which is deliberate: guard polices somebody
    else's `savefig` and has never moved an artist on them. So a project that guards rather than
    saves will see it newly, and the complaint names the one call that closes it rather than
    leaving them to find it.
    """
    from ogviz.layout.axis import marks_span_px
    from ogviz.layout.frame import is_color_scale

    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible() or is_color_scale(ax) or _is_tickless_image_panel(ax):
            continue
        for axis, along, name in ((ax.xaxis, 0, "x"), (ax.yaxis, 1, "y")):
            label = axis.label
            if not label.get_text().strip() or not label.get_visible():
                continue
            span = marks_span_px(ax, along=along)
            if span is None:
                continue
            drawn = label.get_window_extent()
            middle = (drawn.y0 + drawn.y1) / 2 if along else (drawn.x0 + drawn.x1) / 2
            off = middle - (span[0] + span[1]) / 2.0
            if abs(off) < floor:
                continue
            # The direction in the words a reader of THIS axis uses. It said above/below for both,
            # so an x-label was reported as sitting "above" the marks when it had moved sideways.
            if name == "x":
                way = "right of" if off > 0 else "left of"
            else:
                way = "above" if off > 0 else "below"
            complaints.append(
                f"{panel_prefix(fig, ax)}the {name}-label {quoted(label.get_text())!r} sits "
                f"{abs(off):.0f} px {way} the middle of the marks it names — it is centred on the "
                "axes box, which is not where the data is. `settle_axis_labels(fig)` moves it; "
                "`save` and `repair` already do"
            )
    return complaints


# How much of the value axis may sit above everything drawn before it reads as a mistake. Measured
# 2026-08-13 across the gallery, against the reach of every artist INCLUDING brackets, reference
# levels and in-panel text — so headroom a bracket stack occupies is headroom that is being used:
#
#     the worst shipped panel   27.7%   a log spectrum, deliberately airy at the top
#     the next four             20-23%  metric-grid cells and coupling scatters
#     the median                 ~8%
#
# 0.40 sits well clear of the worst correct figure, which is what a gate threshold has to do — this
# is not a taste question like `header_crowds_the_panels`, but it is next to one, and a figure that
# is merely generous must not be refused. Only the TOP is judged. A floor at zero is a deliberate
# and often required choice for bars, so empty space at the BOTTOM has an innocent explanation that
# empty space at the top does not.
EMPTY_HEADROOM = 0.40


def _same_scale(other: Axes, ax: Axes) -> bool:
    """Whether `other` is on the same value scale as `ax`, and drawing something."""
    if not other.axison or _highest_drawn(other) is None:
        return False
    return tuple(round(v, 9) for v in _value_span(other)) == tuple(
        round(v, 9) for v in _value_span(ax)
    )


def _highest_drawn(ax: Axes) -> float | None:
    """The highest value anything in this panel occupies, or None where nothing is drawn.

    In-panel TEXT counts as surely as a mark does — a printed mean, a bracket's star, an
    annotation. Left out, a panel whose top band holds a row of labels and nothing else read as
    empty, which is the shape `dead_space` gets wrong for a table.

    ON THE VALUE AXIS, whichever screen axis that is. This and `unused_value_headroom` read y
    unconditionally, so on a horizontal panel they measured the CATEGORY axis and could never fire:
    a horizontal bar panel with bars to 0.5 on an axis run to 3.0 drew no complaint. Orientation is
    what the neighbours in this module already ask.
    """
    orientation = orientation_of(ax)
    extent = drawn_value_extent(ax, orientation=orientation, include_furniture=True)
    if extent is None:
        return None
    tops = [extent[1]]
    tops += [
        _value_position(text, orientation)
        for text in ax.texts
        if text.get_visible() and text.get_text().strip() and text.get_transform() is ax.transData
    ]
    return max(tops)


def unused_value_headroom(fig: Figure, *, floor: float = EMPTY_HEADROOM) -> list[str]:
    """A value axis running well past everything on the panel, with nothing using the room.

    `ticks_in_the_headroom` covers the case where the space IS spoken for — a bracket stack was
    given room and the locator put ticks in it — and it returns early when the panel has no
    brackets. So the plainer failure went unreported: an axis simply set too tall, leaving a band of
    empty grid above the data with no marks, no brackets and no reference in it. The reader is shown
    ticks and gridlines for values nothing reaches, and every mark is squashed into what is left.

    Everything drawn counts as using the space, brackets and reference levels included, because
    they are what headroom is normally FOR. What is reported is room nobody asked for.
    """
    from ogviz.layout.frame import is_color_scale

    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if (
            not ax.axison
            or not ax.get_visible()
            or marked(ax, "pinned_scale")
            or is_color_scale(ax)
            or _is_tickless_image_panel(ax)
        ):
            continue
        # In-panel TEXT occupies the axis as surely as a mark does — a printed mean, a bracket's
        # star, an annotation. Left out, a panel whose top band holds a row of labels and nothing
        # else was reported as empty, which is the shape `dead_space` gets wrong for a table.
        own_reach = _highest_drawn(ax)
        if own_reach is None:
            continue
        low, high = _value_span(ax)
        if high <= low:
            continue
        # ON A SHARED SCALE, THE ROOM BELONGS TO THE TALLEST PANEL. A short panel beside a tall one
        # is empty at the top by construction, and tightening it is the one action that would stop
        # the grid being comparable — the same distinction `dead_space` was taught to make, and
        # this check shipped without it. Measured against every panel on the same scale, so the
        # question becomes "does anything in this GROUP use the room", which is the honest one.
        #
        # Two ways onto one scale, and both count. The tag is how this package says it; matplotlib's
        # own `sharey=True` is how everything else does, and reading the tag alone told the short
        # panel of a plain shared grid to tighten a limit it cannot move without un-sharing it.
        group = _on_one_scale(fig, ax)
        tops = (_highest_drawn(other) for other in group)
        reach = max([own_reach, *(top for top in tops if top is not None)])
        # IN PIXELS, because the share is a claim about how much of the PANEL is empty. In data
        # units the two agree only on a linear axis: on a log axis, data to 1000 under a limit of
        # 2000 is half the numbers and under a tenth of the height, and a fitted panel was refused
        # as mostly empty. Clamped into the view first, since a reach at or below zero has no pixel
        # on a log axis at all.
        orientation = orientation_of(ax)
        top_px, bottom_px, reach_px = (
            value_to_px(ax, value, orientation=orientation)
            for value in (high, low, min(max(reach, low), high))
        )
        span_px = abs(top_px - bottom_px)
        share = abs(top_px - reach_px) / span_px if span_px else math.nan
        if not math.isfinite(share) or share < floor:
            continue  # a share that is not a number is a measurement failure, not a verdict
        # `reach`, the number the decision was made on — on a shared scale that is the group's
        # tallest, and quoting this panel's own top beside a percentage computed from the group's
        # did not add up.
        complaints.append(
            f"{panel_prefix(fig, ax)}{share:.0%} of the value axis is empty above everything drawn "
            f"— it "
            f"runs to {high:g} and nothing reaches past {reach:g}. Tighten the limit, or give "
            "the room to something (a bracket stack, a reference level)"
        )
    return complaints


_MATHTEXT_TOKENS = re.compile(
    r"\\(?:mathdefault|mathrm|mathregular|times|cdot|pm|left|right|quad|,|;)"
)
_MATHTEXT_NUMERIC_PUNCT = re.compile(r"[\d\s.,+\-\u2212^{}()$_]+")
_SUPER_OR_DEGREE_TICK = re.compile(
    r"^[+\-\u2212]?\d[\d,.]*(?:\s*[\u00b0\u00b2\u00b3\u2070-\u2079%]+)?$"
)
_GRID_OR_TIME_TICK = re.compile(r"^\d+\s*[\u00d7x/:]\s*\d+$")
_ISO_DATE_TICK = re.compile(r"^\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?$")


def _is_numeric_tick(text: str) -> bool:
    """Whether a rendered tick label represents a numeric, power, ratio, or date value."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return True
    if (
        _NUMERIC_TICK.match(cleaned)
        or _SUPER_OR_DEGREE_TICK.match(cleaned)
        or _GRID_OR_TIME_TICK.match(cleaned)
        or _ISO_DATE_TICK.match(cleaned)
    ):
        return True
    if cleaned.startswith("$") and cleaned.endswith("$") and any(c.isdigit() for c in cleaned):
        stripped = _MATHTEXT_TOKENS.sub("", cleaned)
        return _MATHTEXT_NUMERIC_PUNCT.sub("", stripped) == ""
    return False


def _visible_tick_texts(axis: Axis) -> list[str]:
    """Visible non-empty major tick label strings inside `axis`'s current view interval."""
    low, high = sorted(float(edge) for edge in axis.get_view_interval())
    locations = axis.get_majorticklocs()
    texts: list[str] = []
    for loc, tick in zip(locations, axis.get_major_ticks(len(locations)), strict=True):
        pos = float(loc)
        if not tick.get_visible() or not (low - 1e-9 <= pos <= high + 1e-9):
            continue
        for label in (tick.label1, tick.label2):
            if label.get_visible():
                rendered = label.get_text().strip()
                if rendered:
                    texts.append(rendered)
    return texts


def _looks_categorical(texts: list[str], *, allow_single: bool = False) -> bool:
    """Whether a set of tick strings reads as category names rather than numeric values."""
    if len(texts) < (1 if allow_single else 2):
        return False
    non_numeric = sum(1 for t in texts if not _is_numeric_tick(t))
    return non_numeric >= 1 and non_numeric * 2 >= len(texts)


def _category_axis_upright(ax: Axes) -> bool | None:
    """Whether `ax` carries a category axis, and if so whether it is upright (x) or horizontal (y).

    Returns True when x carries categories, False when y carries categories, and None when `ax`
    should not be judged as a 1-D category-vs-value panel (images, colourbars, 2-D matrices where
    both axes carry category names, plain numeric plots, or panels explicitly opted out with
    `mark(ax, "category_axis", False)`).
    """
    from ogviz.layout.frame import is_color_scale

    if not ax.get_visible() or not ax.axison or is_color_scale(ax) or bool(ax.images):
        return None
    tagged = value_of(ax, "category_axis", None)
    if tagged is False:
        return None
    if tagged is True:
        return is_vertical(orientation_of(ax))

    bar = next((c for c in ax.containers if isinstance(c, BarContainer)), None)
    x_cat = _looks_categorical(
        _visible_tick_texts(ax.xaxis),
        allow_single=bar is not None and bar.orientation != "horizontal",
    )
    y_cat = _looks_categorical(
        _visible_tick_texts(ax.yaxis),
        allow_single=bar is not None and bar.orientation == "horizontal",
    )
    if x_cat and y_cat:
        return None  # 2-D matrix (both rows and columns are named)
    if x_cat:
        return True
    if y_cat:
        return False
    return None


def _title_can_be_shared(fig: Figure, ax: Axes, *, upright: bool) -> bool:
    """Whether another panel sits where this one's category axis title would be shared.

    A grid titles its bottom row only: under the top row the title ran into the panel titles below
    it (measured at -87 px on a two-row template). So a panel is excused when another visible panel
    overlaps it across and lies beyond its category axis, below an upright one and left of a
    horizontal one.
    """
    here = ax.get_position()
    for other in fig.axes:
        if other is ax or not other.get_visible():
            continue
        there = other.get_position()
        if upright:
            across = min(here.x1, there.x1) - max(here.x0, there.x0) > 0
            beyond = there.y1 <= here.y0 + 1e-6
        else:
            across = min(here.y1, there.y1) - max(here.y0, there.y0) > 0
            beyond = there.x1 <= here.x0 + 1e-6
        if across and beyond:
            return True
    return False


def _shared_numeric_neighbor(fig: Figure, ax: Axes, *, is_x: bool) -> bool:
    """Whether an adjacent panel in the same column (x) or row (y) shares this numeric scale."""
    here = ax.get_position()
    siblings = set((ax.get_shared_x_axes() if is_x else ax.get_shared_y_axes()).get_siblings(ax))
    own_lim = tuple(round(v, 9) for v in (ax.get_xlim() if is_x else ax.get_ylim()))
    for other in fig.axes:
        if other is ax or not other.get_visible() or not other.axison:
            continue
        there = other.get_position()
        if is_x:
            across = min(here.x1, there.x1) - max(here.x0, there.x0) > 0
            beyond = there.y1 <= here.y0 + 1e-6
        else:
            across = min(here.y1, there.y1) - max(here.y0, there.y0) > 0
            beyond = there.x1 <= here.x0 + 1e-6
        if not (across and beyond):
            continue
        if other in siblings:
            return True
        other_lim = tuple(round(v, 9) for v in (other.get_xlim() if is_x else other.get_ylim()))
        if other_lim == own_lim:
            return True
        if (other.xaxis if is_x else other.yaxis).label.get_text().strip():
            return True
    return False


def category_axis_untitled(fig: Figure) -> list[str]:
    """A bar, violin, or categorical panel whose category axis has no title.

    Under the bars or violins the reader sees "Ensemble", "A", "B" and has to guess whether those
    are methods, folds, or sites. The title is the caller's words, so the package can only say
    there is none; `style_axis_text` sets it, bold and at a size that reads.

    A grid is asked for one title per column, on the bottom row (or leftmost column for horizontal
    panels), because a title under the top row runs into the panel titles beneath it. A figure-level
    `supxlabel` (or `supylabel` for horizontal panels) also satisfies the check.

    Inspects both panels tagged with `mark(ax, "category_axis")` (including `bar_panel`,
    `group_violins`, `split_violins`, `raincloud_panel`, `estimation_panel`, and low-level
    `ogviz.marks.violin`) and untagged plain-matplotlib panels that carry non-numeric category
    tick labels on one axis (such as raw `ax.bar`, `ax.barh`, `ax.boxplot`, or categorical dot
    plots). Plain numeric axes, histograms, spatial images, 2-D matrices with names on both axes,
    and panels opted out with `mark(ax, "category_axis", False)` (such as `slopegraph` and
    `estimate_strip`) are skipped.

    GATING. A panel with nothing to say about its categories can still pass by setting a one-word
    title or opting out with `mark(ax, "category_axis", False)`.
    """
    ensure_rendered(fig)
    out: list[str] = []
    supx = fig.get_supxlabel().strip()
    supy = fig.get_supylabel().strip()
    for ax in fig.axes:
        upright = _category_axis_upright(ax)
        if upright is None:
            continue
        axis = ax.xaxis if upright else ax.yaxis
        names = _visible_tick_texts(axis)
        if not names or axis.label.get_text().strip():
            continue
        if supx if upright else supy:
            continue
        if _title_can_be_shared(fig, ax, upright=upright):
            continue
        out.append(
            f"{panel_prefix(fig, ax)}the {'x' if upright else 'y'} axis carries category names "
            'and no title; set one with `style_axis_text(ax, "Method")`'
        )
    return out


def value_axis_untitled(fig: Figure) -> list[str]:
    """A numeric axis that prints tick values and has no title saying what quantity they measure.

    Advisory rather than gating: grids whose metric name sits in each panel's title (such as a row
    of metric panels) and minimal scratch plots legitimately omit a y-label. Projects that want
    every numeric axis titled can promote this check to a gate via
    `assert_clean(fig, extra_checks=[value_axis_untitled])` or `save(..., extra_checks=...)`.
    """
    from ogviz.layout.frame import is_color_scale

    ensure_rendered(fig)
    out: list[str] = []
    supx = fig.get_supxlabel().strip()
    supy = fig.get_supylabel().strip()
    for ax in fig.axes:
        if (
            not ax.get_visible()
            or not ax.axison
            or is_color_scale(ax)
            or _is_tickless_image_panel(ax)
        ):
            continue
        cat_upright = _category_axis_upright(ax)
        for name, axis, is_x in (("x", ax.xaxis, True), ("y", ax.yaxis, False)):
            if cat_upright is not None and cat_upright == is_x:
                continue  # owned by `category_axis_untitled`
            if axis.label.get_text().strip() or (supx if is_x else supy):
                continue
            texts = _visible_tick_texts(axis)
            if not texts or _looks_categorical(texts):
                continue
            if _shared_numeric_neighbor(fig, ax, is_x=is_x):
                continue
            out.append(
                f"{panel_prefix(fig, ax)}the {name} axis carries numeric ticks and no title; "
                f"set one with `ax.set_{name}label(...)`"
            )
    return out


INTRUSION_TOLERANCE_PX = 1.0  # rendering rounds to the pixel grid
PANEL_LETTER_TOLERANCE_PX = 4.0  # sub-pixel and glyph rounding floor for aligned panel letters
_PANEL_FRAME_GROUP_PX = 6.0  # axes frames within this distance share a grid row or column


def _is_bold_weight(weight: object) -> bool:
    if isinstance(weight, (int, float)):
        return float(weight) >= 600.0
    return str(weight).lower() in {
        "semibold",
        "demibold",
        "demi",
        "bold",
        "heavy",
        "extra bold",
        "black",
    }


def _cluster_by(items: list, key, *, tol: float = _PANEL_FRAME_GROUP_PX) -> list[list]:
    ordered = sorted(items, key=key)
    groups: list[list] = []
    for item in ordered:
        val = float(key(item))
        if not groups or abs(val - float(key(groups[-1][0]))) > tol:
            groups.append([item])
        else:
            groups[-1].append(item)
    return groups


def panel_letters_misaligned(
    fig: Figure,
    *,
    tolerance_px: float = PANEL_LETTER_TOLERANCE_PX,
) -> list[str]:
    """Panel letters in the same grid row or column whose edges or baselines drift apart.

    Measures tagged (`panel_letters(...)`) and hand-placed bold single-letter identifiers above
    each panel's top-left corner. Panels sharing a grid row must keep their letters on one
    horizontal baseline, and panels sharing a grid column must keep their letters on one vertical
    left edge.
    """
    ensure_rendered(fig)
    renderer = fig.canvas.get_renderer()  # type: ignore[attr-defined]
    entries: list[tuple[str, Axes, float, float, float, float, float]] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        ax_box = ax.get_window_extent(renderer)
        for text in ax.texts:
            if not text.get_visible():
                continue
            label = text.get_text().strip()
            if not label:
                continue
            box = text.get_window_extent(renderer)
            if box.width <= 0 or box.height <= 0:
                continue
            is_tagged = marked(text, "panel_letter")
            if not is_tagged:
                if not (len(label) == 1 and label.isascii() and label.isalpha()):
                    continue
                if not _is_bold_weight(text.get_fontweight()):
                    continue
                if box.y0 < ax_box.y1 - 4.0 or box.x0 > ax_box.x0 + ax_box.width * 0.25:
                    continue
            _, _, descent = renderer.get_text_width_height_descent(
                label, text.get_fontproperties(), ismath=False
            )
            baseline_y = float(box.y0) + float(descent)
            entries.append(
                (
                    label,
                    ax,
                    float(ax_box.x0),
                    float(ax_box.y1),
                    float(box.x0),
                    float(box.y0),
                    baseline_y,
                )
            )
    if len({id(item[1]) for item in entries}) < 2:
        return []

    complaints: list[str] = []
    for row in _cluster_by(entries, lambda item: item[3]):
        if len({id(item[1]) for item in row}) < 2:
            continue
        row_sorted = sorted(row, key=lambda item: item[2])
        spread_y0 = max(item[5] for item in row_sorted) - min(item[5] for item in row_sorted)
        spread_base = max(item[6] for item in row_sorted) - min(item[6] for item in row_sorted)
        drift = min(spread_y0, spread_base)
        if drift > tolerance_px:
            names = ", ".join(repr(item[0]) for item in row_sorted)
            complaints.append(
                f"panel letters {names} in the same row drift vertically by {drift:.0f} px "
                f"(tolerance {tolerance_px:g} px); align them on one baseline with `panel_letters`"
            )

    for col in _cluster_by(entries, lambda item: item[2]):
        if len({id(item[1]) for item in col}) < 2:
            continue
        col_sorted = sorted(col, key=lambda item: -item[3])
        drift = max(item[4] for item in col_sorted) - min(item[4] for item in col_sorted)
        if drift > tolerance_px:
            names = ", ".join(repr(item[0]) for item in col_sorted)
            complaints.append(
                f"panel letters {names} in the same column drift horizontally by {drift:.0f} px "
                f"(tolerance {tolerance_px:g} px); align them on one left edge with `panel_letters`"
            )
    return complaints


def label_intrudes_neighbor(fig: Figure) -> list[str]:
    """An axis label whose rendered box reaches into another panel's plot frame.

    `text_wider_than_its_panel` checks a label against its own panel width, and `text_overlaps`
    checks text against text. On a tight grid with small `wspace` or `hspace`, a y-axis label can
    extend into the column to its left (or an x-axis label into the row below) and sit on top of
    the adjacent panel's plot area while passing both checks.

    Overlapping axes (such as `twinx`/`twiny` twins or inset axes) are skipped because their frames
    intentionally share screen space.
    """
    ensure_rendered(fig)
    visible = [(ax, ax.get_window_extent()) for ax in fig.axes if ax.get_visible() and ax.axison]
    if len(visible) < 2:
        return []
    complaints: list[str] = []
    for ax, own_box in visible:
        for axis_name, label in (("x", ax.xaxis.label), ("y", ax.yaxis.label)):
            if not label.get_visible() or not label.get_text().strip():
                continue
            box = label.get_window_extent()
            if box.width <= 0 or box.height <= 0:
                continue
            for other, other_box in visible:
                if other is ax or own_box.overlaps(other_box):
                    continue
                over_x = min(box.x1, other_box.x1) - max(box.x0, other_box.x0)
                over_y = min(box.y1, other_box.y1) - max(box.y0, other_box.y0)
                if over_x > INTRUSION_TOLERANCE_PX and over_y > INTRUSION_TOLERANCE_PX:
                    depth = over_x if axis_name == "y" else over_y
                    target = panel_prefix(fig, other).rstrip(": ") or "an adjacent panel"
                    complaints.append(
                        f"{panel_prefix(fig, ax)}the {axis_name}-label "
                        f"{quoted(label.get_text())!r} reaches {depth:.0f} px into {target} "
                        "- widen `wspace` or `hspace`, or shorten the label"
                    )
    return complaints
