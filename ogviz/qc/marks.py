"""Whether the marks are where the panel put them, and still visible.

Two failures, both silent. A jittered dot can land on the central marks it is meant to sit beside,
which hides the mean line under the cloud that surrounds it. And a line a reader measures against —
the category axis a bar stands on, a threshold the bars are compared to — can end up under the marks
drawn over it, where it survives only in the gaps and reads as broken.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from matplotlib.patches import FancyBboxPatch, Rectangle

from ogviz.layout.bounds import panel_prefix
from ogviz.layout.collision import line_points
from ogviz.layout.render import ensure_rendered
from ogviz.qc.reading import (
    filled_marks_over,
    orientation_of,
)
from ogviz.tags import marked, value_of

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure


def dots_off_the_marks(fig: Figure) -> list[str]:
    """No jittered point may sit on the central marks it is there to leave readable.

    Compares against the lane `points` RECORDED at draw time, not a recomputed one. The lane is a
    step function of y and its steps move when the axes are resized, so a lane recomputed after a
    `tight_layout` can put a dot in a different band than the one it was placed against — which
    reported perfectly placed dots as violations, twice, while I tuned thresholds at it.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        upright = orientation_of(ax) == "vertical"
        across = 0 if upright else 1
        for collection in ax.collections:
            lane = value_of(collection, "lane", None)
            position = value_of(collection, "position", None)
            if lane is None or position is None:
                continue
            offsets = np.asarray(collection.get_offsets(), dtype=float)
            if offsets.shape[0] != np.asarray(lane).shape[0]:
                # A stale tag is a defect, not a reason to go quiet: the lane was recorded for a
                # different number of dots than the collection now holds, so the check cannot be
                # made and used to return clean instead of saying so.
                complaints.append(
                    f"{panel_prefix(fig, ax)}a point cloud's recorded lane has "
                    f"{np.asarray(lane).shape[0]} entries for {offsets.shape[0]} dots — it was "
                    "tagged before the dots changed"
                )
                continue
            # Strictly inside, with a hair of tolerance: a dot placed exactly AT the lane's edge by
            # `jitter_x` is clear, and `<` against the same float arithmetic was reporting it.
            inside = int(np.count_nonzero(np.abs(offsets[:, across] - position) < lane * 0.999))
            if inside:
                # NAMED, because this is a per-panel defect and the complaint used to identify no
                # panel at all: a grid of six violins reported "3 dot(s) sit on the central marks"
                # six times over with nothing to tell them apart, and neither the panel nor the
                # position was in the sentence. `panel_prefix` is the one convention for the first
                # half; the group's own position on the category axis is the second.
                complaints.append(
                    f"{panel_prefix(fig, ax)}{inside} dot(s) sit on the central marks of the "
                    f"group at {float(position):g}"
                )
    return complaints


def _reference_lines(ax: Axes) -> list:
    return [line for line in ax.lines if marked(line, "reference")]


def buried_baselines(fig: Figure) -> list[str]:
    """A spine or a threshold must not be covered by the marks it is there to be read against.

    A bar grows from the category axis, so its base lies exactly along that spine. matplotlib
    draws spines at zorder 2.5 and bars above them, so the axis survives only in the gaps between
    bars and reads as a broken line. Caught by comparing z-order against the marks that actually
    overlap the spine, not by assuming which panel type is being drawn.

    Translucency is no defence and is deliberately not exempted: the house bars are drawn at 0.85,
    and 0.85 over a 1.6-point rule is exactly the washed-out segment this check exists to catch.
    Marks a panel puts UNDER the axis on purpose — a highlight column, a reference band — sit below
    the spine's z-order and never reach this test.

    TWO TESTS, one per artist type, and mixing them is the mistake. A PATCH is judged by its BOX:
    a bar whose box overlaps the spine is a solid rectangle standing on it, so the overlap IS the
    covering. A COLLECTION cannot be judged that way — a scatter's box spans its whole cloud and
    overlaps the spine while every dot is somewhere else. Measured: adding `ax.collections` to the
    box test fails 17 tests, four of them shipped examples, all false positives.

    So collections go through `filled_marks_over`, which excludes point clouds outright and tests
    the rest as PATHS rather than boxes. That closes the gap this had for a `fill_between` band
    covering a spine — invisible here until 2026-08-10 — without the ink test, which is the
    expensive per-artist render reserved for `--thorough`. The z-order condition does most of the
    work: matplotlib gives a collection zorder 1 against a spine's 2.5, so a default band is under
    the frame and never arrives; what arrives is one deliberately raised over it.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.axison or not ax.get_visible():
            continue  # `ax.axis("off")` leaves the spine objects visible but draws none of them
        upright = orientation_of(ax) == "vertical"
        for side, spine in ax.spines.items():
            if not spine.get_visible():
                continue
            spine_box = spine.get_window_extent()
            spine_z = spine.get_zorder()
            buried = [
                patch
                for patch in ax.patches
                if patch.get_zorder() > spine_z and patch.get_window_extent().overlaps(spine_box)
            ] + filled_marks_over(ax, spine_box, spine_z)
            if buried:
                # NAMED, because the cause is invisible from a count. A single
                # `axhspan(..., color=PAGE)` masking a cropped band does this: it spans the full
                # width of the axes, so it erases the spine through the whole headroom, and the
                # figure ships with its axis line stopping partway up. Ordinary bars standing on
                # the baseline cover it in chunks instead and want the spine raised above them.
                from matplotlib.patches import Patch

                which = ", ".join(sorted({type(patch).__name__ for patch in buried}))
                highest = max(patch.get_zorder() for patch in buried)
                ax_box = ax.get_window_extent()
                full_span = any(
                    not isinstance(patch, Patch)
                    or patch.get_transform() != ax.transData
                    or (
                        patch.get_window_extent().width >= 0.95 * ax_box.width
                        if side in ("bottom", "top")
                        else patch.get_window_extent().height >= 0.95 * ax_box.height
                    )
                    for patch in buried
                )
                remedy = (
                    "a full-width band belongs under the frame"
                    if full_span
                    else "raise the spine above its marks"
                )
                complaints.append(
                    f"{panel_prefix(fig, ax)}the {side} spine is covered by {len(buried)} "
                    f"mark(s) drawn over it "
                    f"({which} at zorder {highest:g}, spine at {spine_z:g}) — {remedy}"
                )
        for line in _reference_lines(ax):
            # A threshold is there to be compared against the bars. Behind them it survives only in
            # the gaps between them, and the reader loses the one comparison the line was added to
            # make — the same defect as bars covering the category axis, one artist along.
            line_box = line.get_window_extent()
            over = [
                patch
                for patch in ax.patches
                if patch.get_zorder() > line.get_zorder()
                and patch.get_window_extent().overlaps(line_box)
            ] + filled_marks_over(ax, line_box, line.get_zorder())
            if over:
                value = _level_of(line, upright=upright)
                which = ", ".join(sorted({type(artist).__name__ for artist in over}))
                complaints.append(
                    f"{panel_prefix(fig, ax)}the reference line at {value:g} is behind "
                    f"{len(over)} mark(s) ({which}) — "
                    "a threshold has to stay readable across the panel"
                )
    return complaints


def _level_of(line, *, upright: bool) -> float:
    """The value a reference line sits at, asked of the LINE rather than of the panel.

    A rule is constant along one axis by construction, and that is knowable from its own data — so
    the panel's orientation is a fallback here, not the answer. It used to be the answer, and read
    y whenever the panel was upright: right for every panel this package draws, because those are
    STAMPED with the orientation they were told.

    On a panel ogviz did not draw, the orientation is INFERRED, and the inference gets a plain
    `ax.bar` grid wrong — measured, a vertical bar panel with an `axhline` at 0.52 was read as
    horizontal, so the complaint named the line's x data and reported "the reference line at 0",
    sending a reader to look for a line that is not there. That is the exact failure the previous
    comment here recorded as fixed; it was fixed only for the panels that carry a tag, and the
    README's promise is that these checks work on any matplotlib figure, from any project.
    """
    points = line_points(line)
    horizontal, vertical = points[:, 1], points[:, 0]
    if horizontal.size and np.ptp(horizontal) == 0.0 and np.ptp(vertical) != 0.0:
        return float(horizontal[0])  # a rule drawn across the panel: its level is y
    if vertical.size and np.ptp(vertical) == 0.0 and np.ptp(horizontal) != 0.0:
        return float(vertical[0])  # a rule drawn up the panel: its level is x
    along = horizontal if upright else vertical  # degenerate both ways; fall back to the panel
    return float(along[0]) if along.size else 0.0


def _bar_upright(ax: Axes) -> bool:
    """Whether bars on `ax` grow vertically — asked of `BarContainer` before line-count inference.

    Plain `ax.barh` with no lines leaves `orientation_of(ax)` defaulting to `"vertical"`, while
    plain `ax.bar` with a horizontal threshold votes `"horizontal"`. Matplotlib's `BarContainer`
    records `.orientation` directly on both, and `ogviz`'s own rounded bars stamp the axes.
    """
    from matplotlib.container import BarContainer

    from ogviz.orientation import read_orientation

    recorded = read_orientation(ax)
    if recorded is not None:
        return recorded == "vertical"
    for container in ax.containers:
        if isinstance(container, BarContainer):
            return container.orientation == "vertical"
    return orientation_of(ax) == "vertical"


def truncated_bar_baseline(fig: Figure) -> list[str]:
    """Bars grounded at zero whose value axis has cropped zero off the panel.

    A bar encodes a quantity by its length from zero, so `ax.bar(["A", "B"], [82, 88])` with
    `ylim(80, 90)` draws 88 four times as tall as 82 for a 7% difference — Tufte's textbook lie
    factor, and Wilke's rule that a bar scale includes zero without exception.

    Only patches in full `transData` coordinates with one edge at `0.0` are read as zero-grounded
    bars: IQR boxes (`Q25..Q75`), floating range bars, axes-fraction backdrops and table cells all
    start elsewhere and are untouched.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.axison or not ax.get_visible():
            continue
        upright = _bar_upright(ax)
        axis = ax.yaxis if upright else ax.xaxis
        if axis.get_scale() != "linear":
            continue
        low, high = sorted(float(edge) for edge in axis.get_view_interval())
        if low <= 1e-9 and high >= -1e-9:
            continue
        truncated = []
        for patch in ax.patches:
            if (
                not patch.get_visible()
                or marked(patch, "backdrop")
                or marked(patch, "reference")
                or not isinstance(patch, Rectangle | FancyBboxPatch)
                or not all(patch.get_transform().contains_branch_seperately(ax.transData))
            ):
                continue
            base = float(patch.get_y() if upright else patch.get_x())
            span = float(patch.get_height() if upright else patch.get_width())
            across = float(patch.get_width() if upright else patch.get_height())
            if abs(span) <= 1e-12 or abs(across) <= 1e-12:
                continue
            end = base + span
            if (
                (abs(base) <= 1e-9 or abs(end) <= 1e-9)
                and min(base, end) < high
                and max(base, end) > low
            ):
                truncated.append(patch)
        if truncated:
            complaints.append(
                f"{panel_prefix(fig, ax)}{len(truncated)} bar(s) stand on zero while the value "
                f"axis runs {low:g} to {high:g} — cropping a bar's baseline distorts length "
                "ratios; include 0 in the limits, or plot points and intervals instead of bars"
            )
    return complaints
