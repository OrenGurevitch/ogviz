"""The title band, and fitting the panels under it.

`titled` returns where the header ends, so a caller sizes its panels from a measured header rather
than a guessed `rect` top. The title-to-subtitle gap is derived from the type size and the figure
height in points: a fixed figure-fraction gap collides with the title on a short figure and floats
away from it on a tall one.
"""

from __future__ import annotations

import re
import warnings
from typing import TYPE_CHECKING, Literal

from ogviz import units
from ogviz.layout.render import attach_canvas, render_now
from ogviz.layout.titles import axes_titles
from ogviz.require import require
from ogviz.tags import mark, marked
from ogviz.theme import (
    DARK_INK,
    DARK_MUTED_INK,
    INK,
    MUTED_INK,
    SUBTITLE_SIZE,
    TITLE_SIZE,
    is_dark_color,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from matplotlib.axes import Axes
    from matplotlib.figure import Figure
    from matplotlib.text import Text

TITLE_CLEARANCE = 1.35  # an axes title needs its own height plus the pad under it
_HIGHLIGHT_TOKEN = re.compile(r"<([^<>]+)>")


def panel_left_edge(fig: Figure) -> float:
    """Where the leftmost panel starts, in figure coordinates.

    The anchor a left-aligned header hangs from. A `fig.suptitle` sits in FIGURE coordinates and a
    panel in AXES coordinates, and the two do not line up — a title at x=0.05 beside an axes that
    begins at 0.11 reads as a mistake, which is why a caller doing this by hand ends up reading
    `ax.get_position().x0` after a draw.
    """
    boxes = [ax.get_position().x0 for ax in fig.axes if ax.get_visible()]
    return float(min(boxes)) if boxes else float(fig.subplotpars.left)


def settle_header(fig: Figure) -> list[str]:
    """Re-anchor every left-aligned header line to the panels as they NOW are.

    A left-aligned header is measured against the panels, and `tight_layout` moves the panels after
    the header is written — so the alignment the caller asked for is stale by the time the figure is
    saved. Multi-span highlighted lines share a y coordinate and shift together as one row.
    """
    left = panel_left_edge(fig)
    moved: list[str] = []
    rows: dict[float, list[Text]] = {}
    for text in fig.texts:
        if marked(text, "header_left"):
            _x, y = text.get_position()
            rows.setdefault(round(float(y), 6), []).append(text)
    for row_texts in rows.values():
        row_left = min(float(t.get_position()[0]) for t in row_texts)
        delta = left - row_left
        if abs(delta) < 1e-9:
            continue
        for text in row_texts:
            x, y = text.get_position()
            text.set_position((float(x) + delta, float(y)))
        joined = "".join(t.get_text() for t in row_texts)
        moved.append(f"re-anchored the header line {joined[:40]!r} to the panels")
    return moved


def _parse_rich_spans(
    text: str,
    highlights: Mapping[str, str],
    *,
    base_color: str,
    base_weight: str,
) -> list[tuple[str, str, str]]:
    """Split `text` into `(segment, color, weight)` tuples for `<token>` keys in `highlights`."""
    spans: list[tuple[str, str, str]] = []
    cursor = 0
    for match in _HIGHLIGHT_TOKEN.finditer(text):
        token = match.group(1)
        if token not in highlights:
            continue
        if match.start() > cursor:
            spans.append((text[cursor : match.start()], base_color, base_weight))
        spans.append((token, highlights[token], "bold"))
        cursor = match.end()
    if cursor < len(text):
        spans.append((text[cursor:], base_color, base_weight))
    return spans


def _draw_rich_line(
    fig: Figure,
    text: str,
    highlights: Mapping[str, str],
    *,
    x: float,
    y: float,
    align: Literal["center", "left"],
    va: str,
    fontsize: float,
    family: str,
    base_color: str,
    base_weight: str,
) -> list[Text]:
    """Place one rich-styled line as measured `fig.text` spans so QC inspects every word."""
    spans = _parse_rich_spans(text, highlights, base_color=base_color, base_weight=base_weight)
    attach_canvas(fig)
    render_now(fig)
    renderer = fig.canvas.get_renderer()  # type: ignore[attr-defined]
    fig_width_px = float(fig.get_figwidth()) * float(fig.dpi)
    # Measure each span's advance width using the exact font properties; trailing/leading spaces
    # are measured via an enclosed probe so matplotlib does not trim edge whitespace.
    widths_frac: list[float] = []
    artists: list[Text] = []
    probe_x = fig.text(0.0, 0.0, "|", fontsize=fontsize, family=family, fontweight=base_weight)
    pipe_px = float(probe_x.get_window_extent(renderer).width)
    probe_x.remove()
    for segment, _color, weight in spans:
        probe = fig.text(
            0.0, 0.0, f"|{segment}|", fontsize=fontsize, family=family, fontweight=weight
        )
        seg_px = max(0.0, float(probe.get_window_extent(renderer).width) - 2.0 * pipe_px)
        probe.remove()
        widths_frac.append(seg_px / fig_width_px if fig_width_px > 0 else 0.0)

    total = sum(widths_frac)
    cursor_x = x if align == "left" else x - total / 2.0
    span_group = object()
    for (segment, color, weight), width in zip(spans, widths_frac, strict=True):
        artist = fig.text(
            cursor_x,
            y,
            segment,
            ha="left",
            va=va,
            fontsize=fontsize,
            family=family,
            fontweight=weight,
            color=color,
        )
        mark(artist, "rich_span", span_group)
        artists.append(artist)
        cursor_x += width
    return artists


def _has_highlight_tokens(text: str, highlights: Mapping[str, str] | None) -> bool:
    if not highlights:
        return False
    return any(match.group(1) in highlights for match in _HIGHLIGHT_TOKEN.finditer(text))


def titled(
    fig: Figure,
    title: str,
    *,
    subtitle: str | None = None,
    highlights: Mapping[str, str] | None = None,
    title_y: float = 0.98,
    size: float = TITLE_SIZE,
    subtitle_size: float = SUBTITLE_SIZE,
    align: Literal["center", "left"] = "center",
) -> float:
    """Bold-sans title with a serif grey subtitle. PASS THE RETURN VALUE TO `fit_under_header`.

    Pass `highlights={"Method A": BLUE, "Method B": AMBER}` with angle-bracketed tokens in `title`
    or `subtitle` (e.g. `subtitle="Comparing <Method A> against <Method B>"`) to colour-code series
    names directly inside the header and eliminate a separate legend.
    """
    figure_points = units.inches_to_points(fig.get_figheight())
    horizontal = "left" if align == "left" else "center"
    x = panel_left_edge(fig) if align == "left" else 0.5
    dark = is_dark_color(fig.get_facecolor())
    title_ink = DARK_INK if dark else INK
    subtitle_ink = DARK_MUTED_INK if dark else MUTED_INK
    lines: list[Text] = []
    if _has_highlight_tokens(title, highlights):
        assert highlights is not None
        lines.extend(
            _draw_rich_line(
                fig,
                title,
                highlights,
                x=x,
                y=title_y,
                align=align,
                va="top",
                fontsize=size,
                family="sans-serif",
                base_color=title_ink,
                base_weight="bold",
            )
        )
    else:
        lines.append(
            fig.suptitle(
                title,
                fontsize=size,
                fontweight="bold",
                color=title_ink,
                x=x,
                y=title_y,
                ha=horizontal,
            )
        )
    header_bottom = title_y - size * 1.25 / figure_points
    if subtitle is not None:
        if _has_highlight_tokens(subtitle, highlights):
            assert highlights is not None
            lines.extend(
                _draw_rich_line(
                    fig,
                    subtitle,
                    highlights,
                    x=x,
                    y=header_bottom,
                    align=align,
                    va="top",
                    fontsize=subtitle_size,
                    family="serif",
                    base_color=subtitle_ink,
                    base_weight="normal",
                )
            )
        else:
            lines.append(
                fig.text(
                    x,
                    header_bottom,
                    subtitle,
                    ha=horizontal,
                    va="top",
                    fontsize=subtitle_size,
                    family="serif",
                    color=subtitle_ink,
                )
            )
        header_bottom -= subtitle_size * 1.35 / figure_points
    if align == "left":
        for line in lines:
            mark(line, "header_left")
    return header_bottom


def fit_under_header(
    fig: Figure,
    header_bottom: float,
    *,
    bottom: float = 0.0,
    gap: float = 0.014,
) -> bool:
    """Lay the panels out and PIN their top just under the header `titled` reported.

    `tight_layout(rect=...)` treats the rect as room it may use, not a top edge it must reach: with
    a legend anchored below the axes it leaves a band of empty page between the panels and the
    title — about an eighth of the figure's height, which reads as a mistake rather than as
    breathing room. Doing
    the layout and then pinning the top closes it.

    RETURNS WHETHER THE PANELS WERE ACTUALLY LAID OUT, and there are two ways for that to be False.
    matplotlib refuses, with a warning and no effect, when the axis decorations cannot fit the rect
    — a two-line x tick label is enough. And it silently skips every axes whose gridspec pins any
    parameter of its own, which is what `panel_row` and `panel_grid` both do, so on a figure built
    by either of them the layout never ran at all. That second case returned True for as long as
    this function existed: the warning matplotlib raises for it is worded differently from the one
    being matched, and nothing else was asked. It is detected from the gridspec now, before the
    call, and the pointless call is skipped rather than made — a consumer's build log carried that
    UserWarning on every figure.

    Either way the top pin still applies, and the checks still measure what was actually drawn.

    `gap` is the only free number left, and it is the space BETWEEN the subtitle and the panels
    rather than a guess at where the header ends; `titled` measures that and returns it.

    An axes title grows UPWARD out of its axes, so pinning the subplot top without reserving for it
    drives the titles into the subtitle — which is what pinning a 2x2 grid of named panels did on
    the first attempt. The reservation is measured from the drawn titles rather than assumed from a
    font size, because a title that wrapped to two lines needs twice the room and says so only once
    it has been laid out.
    """
    # ASKED STRUCTURALLY FIRST, because the answer is knowable without running anything and the
    # figures this package builds are the ones it applies to. `tight_layout` silently ignores every
    # axes whose gridspec set any of its own parameters — `locally_modified_subplot_params()` — and
    # BOTH `panel_row` (which pins left/right/top/bottom) and `panel_grid` (which sets hspace and
    # wspace) do exactly that. So on an ogviz-built figure the call moved nothing, warned about it
    # in words this function did not recognise, and returned True.
    attach_canvas(fig)
    pinned = _pinned_axes(fig)
    if pinned and len(pinned) == len(fig.axes):
        # Not calling it at all. It is a no-op here by construction, and the only thing it produced
        # was a UserWarning in every consumer's build log about a figure that is laid out on
        # purpose. The pinned margins stand; the top pin below still applies. Recorded under its
        # OWN tag: this wrote `layout_refused` with an empty reason, so "pinned" and "refused" were
        # one tag with two meanings, told apart by truthiness, and nothing ever read the reason.
        mark(fig, "layout_pinned", f"all {len(fig.axes)} axes pin their own layout")
        _pin_top(fig, header_bottom, gap)
        return False

    # PARTLY pinned is still not laid out: `tight_layout` skips the pinned axes and moves the rest,
    # and this returned True for that — the same wrong answer the branch above exists to stop,
    # surviving for a grid with one hand-added axes beside it.
    applied = not pinned
    with warnings.catch_warnings(record=True) as raised:
        warnings.simplefilter("always", UserWarning)
        fig.tight_layout(rect=(0.0, bottom, 1.0, header_bottom))
        refused = [one for one in raised if _is_a_refusal(str(one.message))]
        applied = applied and not refused
    # Everything else matplotlib said goes back out. Recording warnings SWALLOWS them, and this
    # consumed the whole batch to read one message — so any other complaint raised during the
    # layout, about a font, a deprecation, an axes it could not place, vanished silently. Only the
    # one being handled here is kept back. `glyphs_must_render` does the same, for the same reason.
    for other in raised:
        if other not in refused:
            warnings.warn_explicit(other.message, other.category, other.filename, other.lineno)
    # Recorded on the figure as well as returned, because the return value went unread for a week
    # and the whole point was that this should not pass unnoticed. A REASON rather than a flag, so
    # the gate can say which of the two happened; `marked()` still reads it as the boolean it was.
    if refused:
        mark(fig, "layout_refused", str(refused[0].message))
    if pinned:
        mark(fig, "layout_pinned", f"{len(pinned)} of {len(fig.axes)} axes pin their own layout")
    _pin_top(fig, header_bottom, gap)
    return applied


# matplotlib's whole refusal vocabulary, from `_tight_layout.py`. It was matched against ONE of
# these, spelled with a capital T, so the lowercase `tight_layout not applied: number of rows...`
# went unrecognised as well as the incompatible-axes one. Matched case-insensitively and by the
# stem, because the rest of each message is the specific complaint.
_REFUSALS = ("tight layout not applied", "tight_layout not applied", "not compatible with")


def _is_a_refusal(message: str) -> bool:
    lowered = message.lower()
    return any(phrase in lowered for phrase in _REFUSALS)


def _pinned_axes(fig: Figure) -> list[Axes]:
    """Axes `tight_layout` will not move, because their gridspec pins parameters of its own.

    Asked of the gridspec rather than inferred from a warning: matplotlib may reword a message at
    any release, and this one it will not, since `locally_modified_subplot_params` is the same
    condition `get_subplotspec_list` tests to decide what to skip.
    """
    pinned: list[Axes] = []
    for ax in fig.axes:
        spec = ax.get_subplotspec()
        if spec is None:
            pinned.append(ax)  # tight_layout skips these outright
            continue
        grid = spec.get_topmost_subplotspec().get_gridspec()
        # `getattr`, and not because the stubs put the method on `GridSpec` and not on
        # `GridSpecBase`. A NESTED gridspec really is a different class — `GridSpecFromSubplotSpec`
        # — which does not define it at all, so spelling this as a plain attribute is an
        # `AttributeError` on any figure built with `add_gridspec(...)[0].subgridspec(...)`.
        # Absent means "nothing pinned here", which is also what matplotlib assumes of it.
        locally_modified = getattr(grid, "locally_modified_subplot_params", None)
        if callable(locally_modified) and locally_modified():
            pinned.append(ax)
    return pinned


def _pin_top(fig: Figure, header_bottom: float, gap: float) -> None:
    """Put the panels' top just under the header, reserving for any axes titles above them."""
    render_now(fig)
    figure_px = fig.get_figheight() * fig.dpi
    titles_px = max(
        (float(text.get_window_extent().height) for ax in fig.axes for text in axes_titles(ax)),
        default=0.0,
    )
    reserved = titles_px / figure_px * TITLE_CLEARANCE
    fig.subplots_adjust(top=max(0.05, header_bottom - gap - reserved))


def room_below(fig: Figure, bottom: float, *, keep_panels: bool = True) -> float:
    """Make room under the axes for `bottom` (a figure fraction) WITHOUT shrinking the panels.

    Text added under an axis — a note row, a group bracket, a second strip — has to come from
    somewhere, and `subplots_adjust(bottom=...)` takes it from the plot. In a figure whose whole
    job is comparing bar heights, that silently shortens every bar.

    So this grows the CANVAS instead: the axes keep the height they have, and the figure gets taller
    by exactly the room the new margin needs. It is `fit_under_header`'s counterpart, and the same
    rule `panel_grid` encodes for a grid — take the room from the page, never from the cell.

    Returns the new figure height in inches. Pass `keep_panels=False` to take the room from the plot
    after all, which is right when the panels have height to spare and the page does not.

    The arithmetic is `height * (top - old_bottom) / (top - bottom)`, which is what a caller
    otherwise writes out by hand and re-derives every time another row appears.
    """
    require(
        0.0 <= bottom < 1.0,
        f"a bottom margin is a figure fraction, got {bottom}",
    )
    pars = fig.subplotpars
    top, old_bottom = float(pars.top), float(pars.bottom)
    require(
        bottom < top,
        f"a bottom margin of {bottom} leaves no room under a top of {top}",
    )
    height = float(fig.get_figheight())
    if keep_panels:
        panel_inches = height * (top - old_bottom)
        height = panel_inches / (top - bottom)
        fig.set_figheight(height)
    fig.subplots_adjust(bottom=bottom)
    return height
