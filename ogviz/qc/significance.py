"""Whether a significance mark says what it appears to say.

A star is read against its bracket, so the checks here are about that relationship: every star the
same distance above its own line, no star touching one, and a stack whose steps are even and wider
than the gap between a star and its own bracket. Consistency is the subject rather than any absolute
number — a `tight_layout` moves the whole stack together and that is harmless; one star at a
different distance from the rest is what a reader notices.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ogviz import units
from ogviz.layout.bounds import panel_prefix
from ogviz.layout.collision import quoted
from ogviz.layout.render import ensure_rendered
from ogviz.qc.reading import (
    GAP_TOLERANCE_PX,
    bracket_spans_px,
    orientation_of,
)
from ogviz.significance import STACK_GAP_PX, ink_extents_points
from ogviz.tags import marked, value_of

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure
    from matplotlib.text import Text


def _looks_like_stars(text: str) -> bool:
    """A row of asterisks, spaced or unspaced. For figures with no tag to read."""
    inked = "".join(ch for ch in text if not ch.isspace())
    return bool(inked) and set(inked) == {"*"}


def _stars(ax: Axes) -> list[Text]:
    """Every label `bracket_stack` placed over a bracket, whatever it says.

    Read from the tag the stack already sets, not from the wording. Matching asterisks instead
    excluded `"n.s."` — so the one label in a stack that is not a row of asterisks was the one
    exempt from the check that they all sit at the same height, and a figure shipped with `n.s.`
    visibly below its neighbours while the audit stayed silent. `label_for` means a project can
    print any wording it likes, so no list of strings could have covered this.

    The wording test remains for a figure this package did not draw, where there is no tag.
    A forest strip marks whole rows and flags those, so they are skipped.
    """
    tagged = [t for t in ax.texts if t.get_visible() and marked(t, "bracket_star")]
    candidates = tagged or [
        t for t in ax.texts if t.get_visible() and _looks_like_stars(t.get_text())
    ]
    return [t for t in candidates if not marked(t, "column_star")]


MIN_STAR_GAP_PX = 1.0  # below this the glyph is touching its own bracket


def _anchor_top_px(ax: Axes, star: Text, *, axis: int) -> float | None:
    """Pixel height of `star`'s tagged anchor bracket, or None if unanchored/hidden."""
    anchor = value_of(star, "anchor")
    if anchor is None or not getattr(anchor, "get_visible", lambda: True)():
        return None
    if hasattr(anchor, "get_xdata") and hasattr(anchor, "get_ydata"):
        xdata = np.asarray(anchor.get_xdata(), dtype=float)
        ydata = np.asarray(anchor.get_ydata(), dtype=float)
        if xdata.size >= 2 and xdata.size == ydata.size:
            pts = ax.transData.transform(np.column_stack([xdata, ydata]))
            return float(pts[:, axis].max())
    return None


def _star_ink_bounds_px(
    fig: Figure, ax: Axes, star: Text, *, axis: int, px_per_point: float
) -> tuple[float, float, float]:
    """`(ink_bottom_px, ink_top_px, cat_px)` respecting `star`'s vertical/horizontal alignment."""
    size = float(star.get_fontsize())
    ink_low, ink_high = ink_extents_points(
        star.get_text(), size, axis=axis, weight=str(star.get_fontweight())
    )
    star_px = ax.transData.transform(star.get_position())
    cat_px = float(star_px[1 - axis])
    if axis == 1 and star.get_verticalalignment() != "baseline":
        from matplotlib.text import Text as MplText

        renderer = fig.canvas.get_renderer()  # type: ignore[attr-defined]
        box = star.get_window_extent(renderer)
        probe = MplText(*star.get_position(), star.get_text())
        probe.update_from(star)
        probe.set_verticalalignment("baseline")
        probe.set_figure(fig)
        probe.axes = ax
        probe_box = probe.get_window_extent(renderer)
        baseline_px = float(star_px[axis]) + (float(box.y0) - float(probe_box.y0))
    else:
        baseline_px = float(star_px[axis])
    return baseline_px + ink_low * px_per_point, baseline_px + ink_high * px_per_point, cat_px


def significance_gaps(fig: Figure) -> list[str]:
    """Every star must sit the same distance above its own bracket, and never on it.

    CONSISTENCY is the check, not the absolute number. A `tight_layout` after the marks are drawn
    rescales the axes, and the gap is a pixel quantity converted through the transform, so the
    whole stack drifts a little together — harmless, and even. What is not harmless is one star
    sitting at a different distance from the rest, which is what a reader notices and what a lone
    "*" did for as long as `spaced_stars` existed: `TextPath` counts a space as an empty contour at
    the origin, so the ink bottom of "* * *" measured as zero and every spaced star sat 7.7 pt low
    while a single one was placed correctly.

    Measured from the glyph's INK, never its layout box.
    """
    ensure_rendered(fig)
    px_per_point = units.px_per_point(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        spans = bracket_spans_px(ax)
        gaps: list[tuple[str, float]] = []
        for star in _stars(ax):
            axis = 1 if orientation_of(ax) == "vertical" else 0
            ink_bottom_px, ink_top_px, cat_px = _star_ink_bounds_px(
                fig, ax, star, axis=axis, px_per_point=px_per_point
            )
            own_bracket = _anchor_top_px(ax, star, axis=axis)
            if own_bracket is None:
                below = [
                    top
                    for top, near, far in spans
                    if near - GAP_TOLERANCE_PX <= cat_px <= far + GAP_TOLERANCE_PX
                    and top <= ink_bottom_px + GAP_TOLERANCE_PX
                ]
                if not below:
                    complaints.append(
                        f"{panel_prefix(fig, ax)}the star {quoted(star.get_text())!r} has no "
                        "bracket under it"
                    )
                    continue
                own_bracket = max(below)
            gap_below = ink_bottom_px - own_bracket
            gaps.append((star.get_text(), gap_below))
            above = [
                top
                for top, near, far in spans
                if near - GAP_TOLERANCE_PX <= cat_px <= far + GAP_TOLERANCE_PX
                and top > own_bracket + GAP_TOLERANCE_PX
            ]
            if above:
                gap_above = min(above) - ink_top_px
                if gap_above <= gap_below:
                    complaints.append(
                        f"{panel_prefix(fig, ax)}the star {quoted(star.get_text())!r} sits closer "
                        f"to the bracket above ({gap_above:.1f} px) than to its own "
                        f"({gap_below:.1f} px). Anchor stars by glyph ink with `bracket_stack()`."
                    )
        for label, gap in gaps:
            if gap < MIN_STAR_GAP_PX:
                complaints.append(
                    f"{panel_prefix(fig, ax)}the star {quoted(label)!r} is {gap:.1f} px from its "
                    "bracket (touching). Anchor stars by glyph ink with `bracket_stack()`."
                )
        if len(gaps) > 1:
            spread = max(g for _l, g in gaps) - min(g for _l, g in gaps)
            if spread > GAP_TOLERANCE_PX:
                complaints.append(
                    "stars sit at different distances from their brackets: "
                    + ", ".join(f"{g:.1f}" for _l, g in gaps)
                    + " px"
                )
    return complaints


def _levels(tops: list[float]) -> list[float]:
    """The distinct heights brackets sit at, brackets on one line counted once.

    A panel with one comparison per category puts every bracket at the SAME height — siblings on one
    line, which is what `significance_row` draws. Treating each bracket as a step of its own then
    reported "brackets are 0 px apart", a complaint about the very thing that made the row a row.

    Clustering by height covers all three arrangements with one rule: a stack has one bracket per
    level, a row has one level, and a row of stacks has several brackets on each of several levels.
    """
    levels: list[float] = []
    for top in sorted(tops):
        if not levels or top - levels[-1] > GAP_TOLERANCE_PX:
            levels.append(top)
    return levels


def stack_spacing(fig: Figure) -> list[str]:
    """Stacked brackets must be even, and further apart than a star is from its own line.

    Judged per COLUMN of brackets that actually overlap along the category axis. Two independent
    comparisons drawn side by side — one over the first pair of groups, one over the last — share no
    x and cannot collide however close their heights come, and were reported as a crowded stack.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        for column in _overlapping_columns(bracket_spans_px(ax)):
            tops = _levels(sorted(column))
            if len(tops) < 2:
                continue
            steps = np.diff(tops)
            if float(steps.std()) > GAP_TOLERANCE_PX * 2:
                complaints.append(
                    f"brackets are unevenly stacked: steps {np.round(steps, 1).tolist()} px"
                )
            if float(steps.min()) < STACK_GAP_PX * 0.5:
                complaints.append(
                    f"brackets are {steps.min():.0f} px apart, closer than a star is to its "
                    "own line"
                )
    return complaints


def _overlapping_columns(spans: list[tuple[float, float, float]]) -> list[list[float]]:
    """Group brackets into the sets that share category space, and return each set's heights.

    A bracket joins a column when it overlaps ANY bracket already in it, so a wide bracket spanning
    two narrow ones below it puts all three in one column — which is right, since the wide one has
    to clear both.

    MERGED TRANSITIVELY. The first spelling stopped at the first column a span touched, so a wide
    bracket arriving after two disjoint narrow ones joined the first and was never compared with
    the second: `[(10, 0, 1), (11, 3, 4), (12, 0, 4)]` came back as two columns, `[10, 12]` and
    `[11]`, and the docstring above described what the code did not do. Every column the new span
    touches is folded into one.
    """
    columns: list[tuple[float, float, list[float]]] = []
    for top, near, far in spans:
        touching = [
            index for index, (low, high, _) in enumerate(columns) if near <= high and low <= far
        ]
        merged_low, merged_high, merged_tops = near, far, [top]
        for index in reversed(touching):
            low, high, tops = columns.pop(index)
            merged_low, merged_high = min(merged_low, low), max(merged_high, high)
            merged_tops = [*tops, *merged_tops]
        columns.append((merged_low, merged_high, merged_tops))
    return [tops for _low, _high, tops in columns]


def _bracket_span_for_star(ax: Axes, star: Text, *, upright: bool) -> float | None:
    """Category-axis span of `star`'s anchor bracket in display pixels, or None if none found."""
    cat_axis = 0 if upright else 1
    anchor = value_of(star, "anchor")
    if anchor is not None and hasattr(anchor, "get_xdata") and hasattr(anchor, "get_ydata"):
        xdata = np.asarray(anchor.get_xdata(), dtype=float)
        ydata = np.asarray(anchor.get_ydata(), dtype=float)
        if xdata.size >= 2 and xdata.size == ydata.size:
            pts = ax.transData.transform(np.column_stack([xdata, ydata]))
            return float(pts[:, cat_axis].max() - pts[:, cat_axis].min())
    star_px = ax.transData.transform(star.get_position())
    star_cat = float(star_px[cat_axis])
    star_val = float(star_px[1 - cat_axis])
    candidates = [
        (top, far - near)
        for top, near, far in bracket_spans_px(ax)
        if near - GAP_TOLERANCE_PX <= star_cat <= far + GAP_TOLERANCE_PX
        and top <= star_val + GAP_TOLERANCE_PX
    ]
    if not candidates:
        return None
    # Highest bracket still beneath the star is its own line.
    return max(candidates, key=lambda item: item[0])[1]


def star_overhangs_bracket(fig: Figure) -> list[str]:
    """Every bracket label's rendered ink must fit inside its own bracket span.

    Vertical checks (`significance_gaps`, `stack_spacing`) guard height and separation, not width.
    On narrow grouped panels a spaced three-star mark can extend past both end-ticks of its own
    bracket, visually merging with neighbouring comparisons.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        upright = orientation_of(ax) == "vertical"
        cat_axis = 0 if upright else 1
        for star in _stars(ax):
            if not star.get_visible():
                continue
            label = star.get_text().strip()
            if not label:
                continue
            span_px = _bracket_span_for_star(ax, star, upright=upright)
            if span_px is None or span_px <= 0.0:
                continue
            span_pt = units.to_points(span_px, fig=fig)
            low_pt, high_pt = ink_extents_points(
                label,
                float(star.get_fontsize()),
                axis=cat_axis,
                weight=str(star.get_fontweight()),
            )
            ink_pt = high_pt - low_pt
            if ink_pt > span_pt + 0.5:
                complaints.append(
                    f"{panel_prefix(fig, ax)}the bracket label {quoted(label)!r} is "
                    f"{ink_pt:.1f} pt wide on a {span_pt:.1f} pt bracket. Widen the bracket "
                    "span or category spacing."
                )
    return complaints


def unspaced_stars(fig: Figure) -> list[str]:
    """Multi-star significance labels must carry spacing between asterisks (`spaced_stars`).

    Raw `"**"` and `"***"` jam their glyphs together and read as a blotch at publication sizes.
    `bracket_stack` spaces them by default via `spaced_stars`; this catches scripts that bypass it
    with raw `"**"` / `"***"` strings.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        for star in _stars(ax):
            if not star.get_visible():
                continue
            text = star.get_text().strip()
            if "**" in text:
                complaints.append(
                    f"{panel_prefix(fig, ax)}the star {quoted(text)!r} has unspaced asterisks. "
                    "Format it with `spaced_stars()`."
                )
    return complaints


def undersized_stars(fig: Figure) -> list[str]:
    """Significance stars must not be set noticeably smaller than the panel's own value/tick type.

    Measured proportionally against the panel's own typography rather than a fixed point size, so
    uniformly scaled paper figures pass while a script that manually shrinks bracket stars below
    adjacent bar labels or tick numbers is caught. Word labels like `"n.s."` are intentionally
    smaller than stars and are excluded.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        peers = [
            float(t.get_fontsize())
            for t in ax.texts
            if t.get_visible()
            and marked(t, "anchored")
            and not marked(t, "bracket_star")
            and t.get_text().strip()
        ]
        if not peers:
            peers = [
                float(t.get_fontsize())
                for t in (*ax.get_xticklabels(), *ax.get_yticklabels())
                if t.get_visible() and t.get_text().strip()
            ]
        if not peers:
            continue
        floor = max(peers) * 0.85
        for star in _stars(ax):
            if not star.get_visible():
                continue
            text = star.get_text().strip()
            if not _looks_like_stars(text):
                continue
            size = float(star.get_fontsize())
            if size < floor - 1e-6:
                complaints.append(
                    f"{panel_prefix(fig, ax)}the star {quoted(text)!r} is {size:g} pt, "
                    f"smaller than the panel's labels ({max(peers):g} pt). Keep `STAR_SIZE` "
                    "or scale uniformly with the figure."
                )
    return complaints
