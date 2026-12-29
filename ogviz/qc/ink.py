"""Whether two artists collide in the pixels, decided by rendering rather than by their boxes.

The exact half of the collision question. A bounding box reports a label sitting in the empty corner
above a curve and misses one tucked under it, so boxes are used only to choose the pairs worth
rendering for — a cheap test for what MIGHT collide, an exact one for what does.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from matplotlib.legend import Legend

from ogviz.layout.bounds import figure_levels
from ogviz.layout.ink import exact_overlaps, hidden_artists
from ogviz.qc.reading import (
    artist_name,
    drawn_artists,
    is_backdrop,
    is_excused,
    is_text,
    knocked_out_over,
)

if TYPE_CHECKING:
    from matplotlib.figure import Figure


def drawn_but_invisible(fig: Figure) -> list[str]:
    """Marks that would draw something and are covered by something else.

    The case no geometric check can see: the artist is where it was asked to be, its bounding box is
    fine, and a reader cannot see it. Measured in colour — which pixels change value when it is
    taken away — because in a boolean ink mask a line drawn over a filled area contributes nothing
    whether it is visible or not.

    Backdrops and the marks sitting on them are exempt: a shaded column exists to be covered.
    """
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        artists = [
            artist
            for artist in [*ax.lines, *ax.collections, *ax.patches]
            if not is_backdrop(artist)
        ]
        for index in hidden_artists(fig, artists):
            # `artist_name`, the same namer `colliding_ink` uses below. This said only
            # "a Line2D is drawn and almost entirely covered", which on a panel carrying thirty
            # lines names nothing a reader can go and look at.
            complaints.append(
                f"{artist_name(artists[index])} is drawn and almost entirely covered. "
                "Remove it or raise its zorder above overlapping marks."
            )
    return complaints


def _is_label_or_legend(artist) -> bool:
    return is_text(artist) or isinstance(artist, Legend)


def colliding_ink(fig: Figure) -> list[str]:
    """Artists that genuinely share pixels, decided by the renderer rather than by their boxes.

    The box test cannot settle this. It reports a collision between "Ay" and "1.42" whose boxes
    intersect while no glyph does, and misses one between a label and a curve whose box is mostly
    empty. Boxes are used here only to pick the pairs worth rendering for, which is the split
    Theophil and Schodl's scatter-chart labelling uses and Kakoulis and Tollis survey: a cheap
    test for what MIGHT collide, an exact one for what DOES.

    Deliberately-placed labels are exempt, as everywhere else — a value label sits on its bar and
    a star sits on its bracket by design, and each has a check measuring that relationship
    properly.
    """
    complaints: list[str] = []
    panel_artists: list = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        artists = drawn_artists(ax)
        panel_artists.extend(artists)
        # BY TYPE. `hasattr(a, "get_text")` counted a `QuadContourSet` as text, because it
        # inherits `ContourLabeler.get_text` — a formatter taking `(lev, fmt)`. See `is_text`.
        label_index = {index for index, a in enumerate(artists) if _is_label_or_legend(a)}

        # Filtered BEFORE `exact_overlaps` renders per-artist footprints rather than after: mark-on-
        # mark pairs (violin bodies, clouds, boxes, whiskers, bars and stripes), backdrops, anchored
        # labels and knockouts all overlap by bounding box and were costing dozens of full-canvas
        # renders per panel only to be discarded here. Together with `artist_reaches_box` and a
        # single bare-frame render in `_footprints`, `audit` across the six heaviest gallery plates
        # dropped from 99,991 ms to 1,141 ms (87.7x; 36,317 ms to 336 ms on the 8-panel bar grid).
        def worth_checking(first: int, second: int, *, _a=artists, _l=label_index) -> bool:
            if first not in _l and second not in _l:
                return False  # two marks may overlap; that is a chart, not a defect
            left, right = _a[first], _a[second]
            if is_backdrop(left) or is_backdrop(right):
                return False
            if is_excused(left, right) or is_excused(right, left):
                return False
            return not (knocked_out_over(left, right) or knocked_out_over(right, left))

        for first, second, shared in exact_overlaps(fig, artists, include_pair=worth_checking):
            # THE TEXT FIRST, and "shares … with …" rather than "A and B share …". Both are
            # about `group_by_subject`, which folds every complaint about one label under that
            # label and strips the label out of each line. On the old shape that left a dangling
            # conjunction — "'0.341 units': and Rectangle share 412 px of ink" — and, where the
            # text happened to be the second of the pair, an "and" stranded mid-sentence. It was
            # visible in this package's own gallery plate of the gate's output. This shape reads
            # correctly both grouped and alone, and at least one of the pair is always text or a
            # legend because `worth_checking` skips two marks.
            subject, other = (first, second) if first in label_index else (second, first)
            complaints.append(
                f"{artist_name(artists[subject])} shares {shared} px of ink "
                f"with {artist_name(artists[other])}. Move the label clear or mask behind it "
                "with `knockout_bbox()`."
            )

    # Figure-level furniture (suptitle, subtitle, caption, figure legends) against panel artists
    # and against each other. Bbox pre-filtering makes this zero-cost when clear.
    fig_furniture: list = []
    for level in figure_levels(fig):
        fig_furniture.extend(t for t in level.texts if t.get_visible() and t.get_text().strip())
        fig_furniture.extend(leg for leg in level.legends if leg.get_visible())
    if fig_furniture:
        n_fig = len(fig_furniture)
        combined = [*fig_furniture, *panel_artists]

        def crosses_figure_furniture(first: int, second: int, *, _c=combined, _n=n_fig) -> bool:
            if first >= _n and second >= _n:
                return False  # panel-to-panel already handled per axes above
            left, right = _c[first], _c[second]
            if is_backdrop(left) or is_backdrop(right):
                return False
            return not (knocked_out_over(left, right) or knocked_out_over(right, left))

        for first, second, shared in exact_overlaps(
            fig, combined, include_pair=crosses_figure_furniture
        ):
            complaints.append(
                f"{artist_name(combined[first])} shares {shared} px of ink "
                f"with {artist_name(combined[second])}. Move the label clear or mask behind it "
                "with `knockout_bbox()`."
            )
    return complaints
