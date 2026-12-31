"""Whether the numbers in a figure are set the way the house sets numbers.

Two rules, both about a reader reading a value rather than deciphering it: one glyph for the minus
sign throughout, and a separator from a thousand up. Both are defaults everywhere this library
prints, so what these catch is the numbers a CALLER formatted itself.
"""

from __future__ import annotations

import re
from itertools import pairwise
from typing import TYPE_CHECKING

from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgba
from matplotlib.text import Text
from matplotlib.ticker import ScalarFormatter

from ogviz.layout.bounds import figure_text, panel_prefix
from ogviz.layout.collision import quoted
from ogviz.layout.render import ensure_rendered

# Defined beside the formatter that obeys them, so the rule and the fix read one set of patterns.
from ogviz.layout.ticks import IDENTIFIER_TAIL, UNGROUPED, YEARS
from ogviz.orientation import is_vertical, read_orientation
from ogviz.require import require
from ogviz.tags import marked

if TYPE_CHECKING:
    from matplotlib.figure import Figure


CANDIDATE_MINUS = re.compile(r"(?<![^\s(\[])-(?=\d)")


def one_minus_sign(fig: Figure) -> list[str]:
    """Every negative number in a figure must use the same glyph for its sign.

    matplotlib typesets its own tick labels with U+2212 while `"{:.2f}".format` writes an ASCII
    hyphen, so a panel that prints its values lands both in one figure — different glyphs, at
    different widths, for the same sign.
    """
    hyphen: set[str] = set()
    minus: set[str] = set()
    # `figure_text`, the same walk `_smallest_text` and `ungrouped_thousands` use. This looped over
    # `ax.texts` plus the tick labels by hand, so a sign in a FIGURE-level subtitle or a LEGEND
    # entry was invisible — measured, a subtitle reading "change of -3.5 units" beside ticks
    # matplotlib had typeset with U+2212 drew no complaint at all. Three functions in one module
    # asking three different questions about "the text in this figure" is how that happens.
    for text, _owner in figure_text(fig, ticks=True, legend=True):
        content = text.get_text().strip()
        if not content or not any(character.isdigit() for character in content):
            continue
        # INDEPENDENTLY, not as an either/or. Written as a chained conditional, a single label
        # carrying both glyphs — "\u22123.5 to -1.2" — landed only in `hyphen`, so a figure whose
        # mixture is inside one string was the one case that reported nothing.
        if CANDIDATE_MINUS.search(content):
            hyphen.add(content)
        if "\u2212" in content:
            minus.add(content)
    if hyphen and minus:
        # The examples are listed BARE rather than as a repr'd list. Like a buried spine, this
        # complaint is about the figure and has no one label as its subject. But a repr'd list of
        # strings puts quotes in it, and `report.subject_of` reads the first quoted run as the
        # subject: the whole complaint was filed under a VALUE, and folded together with any other
        # complaint about a label that happened to read the same. Nothing quoted, nothing to
        # mis-group, and it reads better.
        mixed = hyphen & minus
        only_hyphen = hyphen - mixed
        only_minus = minus - mixed
        parts: list[str] = []
        if only_hyphen:
            shown = sorted(only_hyphen)[:3]
            parts.append(f"{', '.join(shown)} {'uses' if len(shown) == 1 else 'use'} a hyphen")
        if only_minus:
            shown = sorted(only_minus)[:3]
            parts.append(f"{', '.join(shown)} {'uses' if len(shown) == 1 else 'use'} \u2212")
        if mixed:
            shown = sorted(mixed)[:3]
            parts.append(
                f"{', '.join(shown)} {'mixes' if len(shown) == 1 else 'mix'} a hyphen and \u2212"
            )
        return [f"two different minus signs in one figure: {', '.join(parts)}"]
    return []


# A figure whose smallest type would stack more than this many times up its short side is dense
# enough to be worth a second look. MEASURED, not chosen: across the shipped gallery (2026-08) the
# densest is the comparison table, at 1.37% of its short side — about 73 lines stacked up the page.
# The floor sits below that, so the gallery is silent, and a many-row table on a tall canvas — the
# shape that gets reported as unreadable — falls under it.
#
# ADVISORY, and that is the finding rather than a hedge. The reported shape and the densest figure
# here are about 1.3x apart on this measurement, which is not a separation a build should be failed
# on. The same table is comfortable transposed to a handful of rows and cramped at twenty, with no
# change of type size at all, so what the number really tracks is the ASPECT RATIO. A gate needs a
# rule that is right; this is a rule that is worth reading.
CRAMPED_SHARE = 0.012
LINES_UP_THE_PAGE = "would stack {count:.0f} times up the figure's short side"

# The floor a journal states, in POINTS AT FINAL PUBLISHED SIZE. Nature asks for 5-7 pt and takes
# 5 pt as the minimum; Science and ACS also 5 pt; IEEE 6 pt. So 5 is the permissive one — a figure
# under it is under everybody's floor, and a caller submitting to IEEE passes 6.0.
#
# This is the number the short-side ratio below could never be. That ratio is a property of the
# figure ALONE, which is what makes it answerable with no argument — but legibility is decided
# by how far the figure is scaled when placed, and the ratio can only stand in for that. Told
# the width it will be placed at, the question stops being a proxy and becomes the journal's.
JOURNAL_MINIMUM_PT = 5.0
# Minimum stroke weight that survives offset printing and PDF viewers at final placed width.
# Measured 2026-12 across all 25 shipped gallery plates: the thinnest authored stroke is 0.50 pt,
# leaving 2x margin at 1:1 while catching wide plates whose strokes shrink below 0.25 pt in print.
HAIRLINE_MINIMUM_PT = 0.25


def _smallest_text(fig: Figure) -> tuple[float, float, str] | None:
    """(one-line height px, point size, content) of the smallest visible label, or None.

    SMALLEST BY POINT SIZE, which is what "small type" means. It was ranked by the height of the
    label's box, and a box is only as tall as one line when the label is one upright line: turned
    on its side, a label's box is as tall as the label is long, and a label of twelve lines is
    twelve lines tall. So 3 pt type set vertically or in a block lost to 16 pt tick labels, and the
    check reported on type that was fine. Ties on size go to the shorter box, which is what the old
    ranking did for the only case it got right.

    The height handed back is ONE UPRIGHT LINE of that type, for the same reason: the ratio branch
    divides it by the canvas, and a sideways label's full length would read as large type. For an
    upright single line it is the box height exactly, so the measurement `CRAMPED_SHARE` was set
    from is unchanged.
    """
    ensure_rendered(fig)
    smallest: tuple[float, float, Text] | None = None
    for text, _owner in figure_text(fig, ticks=True, legend=True):
        height = float(text.get_window_extent().height)
        if height <= 0:
            continue
        size = float(text.get_fontsize())
        if smallest is None or (size, height) < smallest[:2]:
            smallest = (size, height, text)
    if smallest is None:
        return None
    size, height, text = smallest
    return _one_line_height(fig, text, height), size, text.get_text()


def _one_line_height(fig: Figure, text: Text, height: float) -> float:
    """The height of one upright line of `text`'s type, in display pixels."""
    content = text.get_text()
    if float(text.get_rotation()) % 180.0 == 0.0 and "\n" not in content:
        return height
    probe = Text(0.0, 0.0, content.split("\n")[0].strip() or "lp")
    probe.update_from(text)
    probe.set_rotation(0.0)
    probe.set_figure(fig)
    return float(probe.get_window_extent(fig.canvas.get_renderer()).height)  # type: ignore[attr-defined]


def type_too_small(
    fig: Figure,
    *,
    column_width: float | None = None,
    min_pt: float = JOURNAL_MINIMUM_PT,
) -> list[str]:
    """Text too small to read once the figure is placed. Advisory.

    The gap `assert_clean` structurally cannot see: every check it runs is about COLLISION, and
    cramped type collides with nothing. A table can pass the whole gate at every size and be
    unreadable, which is what happened — the report was "hard to read", the cause was the aspect
    ratio, and nothing in the package had a word to say about it.

    TWO WAYS TO ASK IT, and the second is much the sharper.

    With no argument, measured as a share of the figure's SHORT SIDE, which is a property of the
    figure alone. That is its virtue and its limit: legibility is decided by how far the figure is
    scaled when it is placed, the figure cannot know that, and a ratio can only stand in for it. The
    threshold is correspondingly soft — the shape that gets reported as unreadable and the densest
    figure shipped here are only about 1.3x apart on it, which is why this is advisory.

    Given `column_width` — the inches the figure will be PLACED at — it stops being a proxy. A
    figure authored 18 in wide and placed in a 6.5 in column is scaled by 0.35, and its 10 pt type
    reads as 3.6. That is the number a journal specifies: Nature 5 pt, Science and ACS 5 pt, IEEE
    6 pt, all at final published size. Pass `min_pt` when targeting a stricter floor (for example
    6.0 pt for dense conference columns or 9.0 pt for wide single-column print manuscripts).

    Three of the figures shipped here (gallery of 2026-08) fall under 5 pt at a 6.5 in single
    column. They are not defective — all three are wide and would run double-column or full-width,
    where they pass. That is exactly why the width is an argument: it is the one thing only the
    caller knows.
    """
    smallest = _smallest_text(fig)
    if smallest is None:
        return []
    height_px, point_size, content = smallest

    if column_width is not None:
        require(column_width > 0, f"a column width is inches on the page, got {column_width}")
        require(min_pt > 0, f"minimum printed type size must be positive, got {min_pt}")
        placed = point_size * (column_width / float(fig.get_figwidth()))
        if placed >= min_pt - 1e-4:
            return []
        return [
            f"the smallest type ({quoted(content)!r}, {point_size:g} pt) reads as {placed:.1f} pt "
            f"when this {fig.get_figwidth():g} in figure is placed at {column_width:g} in — under "
            f"the {min_pt:g} pt floor. Place it wider, or set the type larger"
        ]

    short = min(float(fig.bbox.width), float(fig.bbox.height))
    if short <= 0:
        return []
    share = height_px / short
    if share >= CRAMPED_SHARE:
        return []
    stacked = LINES_UP_THE_PAGE.format(count=1.0 / share)
    return [
        f"the smallest type on this figure ({quoted(content)!r}) {stacked} — it is the SHAPE "
        "of the canvas rather than the point size that usually does this, so check the aspect "
        "ratio before reaching for larger type. Pass `column_width` to ask the sharper question: "
        "whether it clears the point size a journal requires at final size"
    ]


def _stroke_alpha(color: object) -> float:
    try:
        return float(to_rgba(color)[3])  # type: ignore[arg-type]
    except ValueError:
        return 0.0


def hairline_stroke(
    fig: Figure,
    *,
    column_width: float | None = None,
    min_pt: float = HAIRLINE_MINIMUM_PT,
) -> list[str]:
    """A drawn stroke thinner than the journal print floor once placed at `column_width`.

    Advisory by default and enforced automatically when `save(..., venue=...)` checks a target
    publication venue. Inspects visible spines, non-backdrop lines, line collections (error bars,
    contours), and stroked patches.
    """
    require(min_pt > 0, f"minimum printed stroke width must be positive, got {min_pt}")
    if column_width is not None:
        require(column_width > 0, f"a column width is inches on the page, got {column_width}")
    ensure_rendered(fig)

    thinnest: tuple[float, str, object] | None = None

    def consider(lw: float, label: str, owner: object) -> None:
        nonlocal thinnest
        if lw <= 0.0:
            return
        if thinnest is None or lw < thinnest[0]:
            thinnest = (lw, label, owner)

    for ax in fig.axes:
        if not ax.get_visible() or not ax.axison:
            continue
        for side, spine in ax.spines.items():
            if not spine.get_visible():
                continue
            if spine.get_alpha() == 0 or _stroke_alpha(spine.get_edgecolor()) == 0.0:
                continue
            consider(float(spine.get_linewidth()), f"{side} spine", ax)
        for line in ax.lines:
            if not line.get_visible() or marked(line, "backdrop"):
                continue
            if line.get_linestyle() in ("None", "none", ""):
                continue
            if line.get_alpha() == 0 or _stroke_alpha(line.get_color()) == 0.0:
                continue
            consider(float(line.get_linewidth()), "line", ax)
        for collection in ax.collections:
            if not collection.get_visible() or marked(collection, "backdrop"):
                continue
            if not isinstance(collection, LineCollection):
                continue
            if collection.get_alpha() == 0 or len(collection.get_segments()) == 0:
                continue
            lws = collection.get_linewidth()
            for lw in (lws,) if isinstance(lws, (int, float)) else lws:
                consider(float(lw), "line collection", ax)
        for patch in ax.patches:
            if not patch.get_visible() or marked(patch, "backdrop"):
                continue
            if patch.get_alpha() == 0 or _stroke_alpha(patch.get_edgecolor()) == 0.0:
                continue
            consider(float(patch.get_linewidth()), type(patch).__name__, ax)

    if thinnest is None:
        return []
    lw, desc, owner = thinnest
    scale = (column_width / float(fig.get_figwidth())) if column_width is not None else 1.0
    placed = lw * scale
    if placed >= min_pt - 1e-4:
        return []
    prefix = panel_prefix(fig, owner)  # type: ignore[arg-type]
    if column_width is not None:
        return [
            f"{prefix}the thinnest stroke ({desc}, {lw:g} pt) scales to {placed:.2f} pt when "
            f"this {fig.get_figwidth():g} in figure is placed at {column_width:g} in, under the "
            f"{min_pt:g} pt print floor. Thicken the stroke or place the figure wider"
        ]
    return [
        f"{prefix}the thinnest stroke ({desc}, {lw:g} pt) is under the {min_pt:g} pt print "
        "floor. Thicken the stroke so it stays visible in print and PDF viewers"
    ]


_FIGURE_NUMBER_PREFIX = re.compile(
    r"^\s*(?:supplementary\s+)?fig(?:ure)?\.?\s*s?\d+\b",
    re.IGNORECASE,
)


def figure_number_in_title(fig: Figure) -> list[str]:
    """A figure-level header or panel title carrying a baked-in `"Figure N:"` / `"Fig. N"` prefix.

    Journal and manuscript captions supply the figure number outside the image; baking `"Figure 3:"`
    into the figure pixels causes duplicate numbering or stale numbers when figures are reordered.
    Advisory by default, and enforced automatically by `save(..., venue=...)` for manuscript and
    journal venues (exempt on `slide`).
    """
    from ogviz.layout.bounds import figure_levels
    from ogviz.layout.titles import axes_titles

    ensure_rendered(fig)
    complaints: list[str] = []
    for level in figure_levels(fig):
        for text in level.texts:
            if not text.get_visible() or marked(text, "caption_row"):
                continue
            _x, y = text.get_position()
            if float(y) < 0.5 and text is not getattr(level, "_suptitle", None):
                continue
            content = text.get_text().strip()
            if content and _FIGURE_NUMBER_PREFIX.match(content):
                complaints.append(
                    f"figure text {quoted(content)!r} bakes a figure number into the image; "
                    "leave 'Figure N' to the manuscript caption"
                )
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        for title in axes_titles(ax):
            if not title.get_visible():
                continue
            content = title.get_text().strip()
            if content and _FIGURE_NUMBER_PREFIX.match(content):
                complaints.append(
                    f"{panel_prefix(fig, ax)}title {quoted(content)!r} bakes a figure number into "
                    "the image; leave 'Figure N' to the manuscript caption"
                )
    return complaints


def _top_figure_title(fig: Figure) -> Text | None:
    """Return the main figure-level title (`fig.suptitle` or topmost header text), or None."""
    from ogviz.layout.bounds import figure_levels

    suptitle = getattr(fig, "_suptitle", None)
    if suptitle is not None and suptitle.get_visible() and suptitle.get_text().strip():
        return suptitle
    candidates: list[tuple[float, float, Text]] = []
    for level in figure_levels(fig):
        for text in level.texts:
            if (
                not text.get_visible()
                or marked(text, "panel_letter")
                or marked(text, "caption_row")
            ):
                continue
            content = text.get_text().strip()
            if not content:
                continue
            x, y = text.get_position()
            # Exclude right-aligned top-corner badges (e.g. `n = 48` at x=0.95) that are not
            # figure titles unless explicitly tagged as header text.
            is_header = marked(text, "header_left") or marked(text, "rich_span")
            if float(y) >= 0.85 and (
                is_header or (float(x) <= 0.80 and text.get_horizontalalignment() != "right")
            ):
                candidates.append((round(float(y), 3), float(text.get_fontsize()), text))
    if not candidates:
        return None
    top_y = max(item[0] for item in candidates)
    top_row = [item for item in candidates if abs(item[0] - top_y) <= 0.015]
    return max(top_row, key=lambda item: item[1])[2]


def undersized_title(fig: Figure) -> list[str]:
    """A panel title or figure title set smaller than the axis titles or ticks beneath it.

    A title anchors the visual hierarchy of a panel or figure; setting a panel title smaller than
    its own x/y axis titles or tick labels (or a figure suptitle smaller than its panel or axis
    titles) inverts that hierarchy so the heading reads as secondary text.
    """
    from ogviz.layout.frame import is_color_scale
    from ogviz.layout.titles import axes_titles

    ensure_rendered(fig)
    complaints: list[str] = []
    all_axis_floors: list[tuple[float, str]] = []
    all_panel_titles: list[tuple[float, str]] = []

    for ax in fig.axes:
        if not ax.get_visible() or not ax.axison or is_color_scale(ax):
            continue
        ref_sizes: list[tuple[float, str]] = []
        for axis_name, label in (
            ("x-axis title", ax.xaxis.label),
            ("y-axis title", ax.yaxis.label),
        ):
            if label.get_visible() and label.get_text().strip():
                ref_sizes.append((float(label.get_fontsize()), axis_name))
        tick_sizes = [
            float(tick.get_fontsize())
            for tick in (*ax.get_xticklabels(), *ax.get_yticklabels())
            if tick.get_visible() and tick.get_text().strip()
        ]
        if tick_sizes:
            ref_sizes.append((max(tick_sizes), "tick labels"))
        all_axis_floors.extend(ref_sizes)

        titles = [
            title for title in axes_titles(ax) if title.get_visible() and title.get_text().strip()
        ]
        panel_loc = "" if len(fig.axes) == 1 else f"panel {fig.axes.index(ax)} of {len(fig.axes)}: "
        for title in titles:
            tsz = float(title.get_fontsize())
            all_panel_titles.append((tsz, title.get_text().strip()))
            if not ref_sizes:
                continue
            floor_size, floor_kind = max(ref_sizes, key=lambda item: item[0])
            if tsz < floor_size - 0.1:
                complaints.append(
                    f"{panel_loc}title {quoted(title.get_text().strip())!r} is {tsz:g} pt, "
                    f"smaller than the panel's {floor_kind} ({floor_size:g} pt). Set the title at "
                    "least as large as its axis titles and ticks."
                )

    fig_title = _top_figure_title(fig)
    if fig_title is not None:
        ft_size = float(fig_title.get_fontsize())
        fig_refs: list[tuple[float, str]] = list(all_axis_floors)
        if all_panel_titles:
            fig_refs.append((max(sz for sz, _ in all_panel_titles), "panel titles"))
        if fig_refs:
            floor_size, floor_kind = max(fig_refs, key=lambda item: item[0])
            if ft_size < floor_size - 0.1:
                complaints.append(
                    f"figure title {quoted(fig_title.get_text().strip())!r} is {ft_size:g} pt, "
                    f"smaller than the {floor_kind} ({floor_size:g} pt). Set the figure title at "
                    "least as large as its panel and axis titles."
                )
    return complaints


def ungrouped_thousands(fig: Figure) -> list[str]:
    """Numbers of a thousand and up printed without a separator.

    The house rule: from 1000 a number is grouped, because an ungrouped "1200000" is counted digit
    by digit while "1,200,000" is read at a glance. Everything this library prints does it by
    default; this catches the numbers a caller formatted itself, which is where the rule is
    forgotten — a custom `value_format`, a hand-placed annotation, a title carrying a total.

    A four-digit number that could be a year is left alone. A year is an identifier, not a quantity,
    and no figure carries the fact of which it is.

    So is a digit run inside a hyphenated identifier — `sub-1007`, `ses-02`, `acq-1200`. Grouping
    one would produce `sub-1,007`, which is not the participant's name. The rule is about numbers a
    reader counts, and an identifier is read as a label. Found blocking a real figure build: a
    slice panel captioned with its subject id could not be written at all.

    A TICK LABEL matplotlib generated is reported like any other, because the reader counts its
    digits the same way, and the complaint then names the call that groups it. On a figure this
    package did not draw those are most of what the check finds — a plain `ax.plot` to 50,000 —
    and "prints 20000 without a separator" alone leaves the caller hunting for a formatter.
    `repair` applies the same call.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    generated = _default_tick_labels(fig)
    for text, _owner in figure_text(fig, ticks=True):
        content = text.get_text()
        for match in UNGROUPED.finditer(content):
            run = match.group(0)
            if len(run) == 4 and int(run) in YEARS:
                continue
            if IDENTIFIER_TAIL.search(content[: match.start()]):
                continue
            axis = generated.get(id(text))
            fix = f"; `grouped_ticks(ax, {axis!r})` groups this axis" if axis else ""
            complaints.append(
                f"{quoted(text.get_text())!r} prints {run} without a thousands separator{fix}"
            )
    return complaints


def _default_tick_labels(fig: Figure) -> dict[int, str]:
    """The id of every tick label on an axis still using matplotlib's default formatter, by axis.

    Those are the labels `grouped_ticks` can group, so they are the ones whose complaint may
    promise it. An axis with a caller's own formatter is the caller's to fix and gets no hint.
    """
    found: dict[int, str] = {}
    for ax in fig.axes:
        for name, axis in (("x", ax.xaxis), ("y", ax.yaxis)):
            if type(axis.get_major_formatter()) is ScalarFormatter:
                found.update((id(label), name) for label in axis.get_ticklabels())
    return found


_NUMERIC_TICK = re.compile(
    r"^[+\-\u2212]?[$]?\d[\d,.]*(?:[eE][+\-\u2212]?\d+)?(?:\s*(?:[kMGTP](?:Hz|B|W|V)?|%|dB|ms|s|Hz|x|\u00d7))?$"
)


def duplicate_tick_labels(fig: Figure) -> list[str]:
    """Two adjacent in-view ticks on a numeric scale printing the exact same number.

    Happens whenever a formatter's precision is coarser than the tick step — `"%.0f"` on an axis
    running 0 to 1.5 with four ticks prints `"0", "0", "1", "2"`, and `"%.1f"` across 0.00 to 0.12
    prints `"0.0", "0.0", "0.1", "0.1"`. Two marks on a ruler claiming different positions and the
    same value cannot both be right.

    Checked on adjacent sorted ticks rather than across the whole axis, and only on numeric labels
    off a category axis, so neither a diverging mirrored scale (`"20", "10", "0", "10", "20"`) nor
    a repeated category word triggers a complaint.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.axison or not ax.get_visible():
            continue
        upright = is_vertical(read_orientation(ax) or "vertical")
        category_axis = (ax.xaxis if upright else ax.yaxis) if marked(ax, "category_axis") else None
        for name, axis in (("x", ax.xaxis), ("y", ax.yaxis)):
            if axis is category_axis:
                continue
            low, high = sorted(float(edge) for edge in axis.get_view_interval())
            locations = axis.get_majorticklocs()
            seen_locs: dict[float, tuple[float, str]] = {}
            for loc, tick in zip(locations, axis.get_major_ticks(len(locations)), strict=True):
                pos = float(loc)
                if not tick.get_visible() or not (low - 1e-9 <= pos <= high + 1e-9):
                    continue
                for label in (tick.label1, tick.label2):
                    if not label.get_visible():
                        continue
                    rendered = label.get_text().strip()
                    if not rendered or not _NUMERIC_TICK.match(rendered):
                        continue
                    seen_locs[round(pos, 9)] = (pos, rendered)
            ordered = [seen_locs[key] for key in sorted(seen_locs)]
            for (first_pos, first_text), (second_pos, second_text) in pairwise(ordered):
                if first_text == second_text:
                    complaints.append(
                        f"{panel_prefix(fig, ax)}the {name} axis prints {quoted(first_text)!r} at "
                        f"two distinct ticks ({first_pos:g} and {second_pos:g}) — give the tick "
                        "formatter another decimal place, or use fewer ticks"
                    )
                    break
    return complaints
