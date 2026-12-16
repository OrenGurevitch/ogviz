"""Panel titles sized as a set, and refused when no size fits.

A title wider than its panel lands on the title beside it, and it does so at full size while a
thumbnail hides it. Two projects each wrote the same fix: measure the rendered titles and step the
type down until none is wider than the panel it names. Both also learned the two details below.

TITLES SHRINK TOGETHER. A grid is read across, and one title in 13.5 pt beside another in 15 reads
as a mistake. The fit finds the largest size at which EVERY title fits and sets them all to it.

RUNNING OUT OF ROOM RAISES. Returning at the smallest size would leave a title overrunning at a
size nobody chose, on a figure where nothing else may say so. The wording is the author's call, and
no size hides a title that is too long; a second line is what one project found put the whole set
back at its full size.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import matplotlib as mpl

from ogviz import units
from ogviz.layout.render import ensure_rendered
from ogviz.require import require
from ogviz.theme import DARK_INK, INK, is_dark_color

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from matplotlib.axes import Axes
    from matplotlib.figure import Figure
    from matplotlib.text import Text

STEP = 0.5  # points the set shrinks by on each attempt
PAD_PX = 2.0  # clear space a title keeps inside its panel's width


def axes_titles(ax: Axes) -> list[Text]:
    """The title artists of `ax` that hold text, whichever of the three positions carries it.

    matplotlib keeps a `loc="left"` or `loc="right"` title in a private attribute and exposes only
    its string through `get_title`, whose default asks for the CENTRE title alone. Code that read
    `ax.title` and `ax.get_title()` therefore never saw a left-aligned title: the header spacing
    reserved nothing for it, and every overlap and off-canvas check walked past it. A figure of
    left-aligned panel titles passed the gate with its subtitle printed across them.
    """
    return [
        text
        for text in (ax.title, getattr(ax, "_left_title", None), getattr(ax, "_right_title", None))
        if text is not None and text.get_text().strip()
    ]


def title_text(ax: Axes) -> str:
    """The panel's title as a reader sees it: the first of its centre, left and right titles."""
    found = axes_titles(ax)
    return found[0].get_text().strip() if found else ""


def fit_titles(
    fig: Figure,
    axes: Iterable[Axes] | None = None,
    *,
    largest: float | None = None,
    smallest: float = 10.0,
    pad_px: float = PAD_PX,
) -> float:
    """Set every panel title to the largest size at which none is wider than its panel.

    `largest` defaults to the biggest title now on the figure, so a call can only shrink what the
    author chose and never enlarge it. Returns the size used. Raises when `smallest` is not enough,
    naming the title and by how many pixels it still overruns.

    Draw after the layout is final: the panel's width is part of the measurement, and a panel whose
    aspect is fixed (`set_aspect("equal", adjustable="box")`) is only squared at draw time, so a fit
    run before the first draw measures the wider box and concludes a title fits that then overruns.
    """
    panels = list(fig.axes if axes is None else axes)
    titled = [(ax, text) for ax in panels for text in axes_titles(ax)]
    if not titled:
        return largest if largest is not None else smallest
    ensure_rendered(fig)
    renderer = fig.canvas.get_renderer()  # type: ignore[attr-defined]
    size = largest if largest is not None else max(float(text.get_fontsize()) for _, text in titled)
    require(
        size >= smallest, f"the titles are already at {size:g} pt, below the {smallest:g} pt floor"
    )
    while True:
        for _, text in titled:
            text.set_fontsize(size)
        over = max(
            text.get_window_extent(renderer).width - ax.get_window_extent(renderer).width
            for ax, text in titled
        )
        if over <= -pad_px:
            return size
        if size - STEP < smallest:
            worst = max(
                titled,
                key=lambda pair: (
                    pair[1].get_window_extent(renderer).width
                    - pair[0].get_window_extent(renderer).width
                ),
            )[1]
            raise AssertionError(
                f"{worst.get_text()!r} is still {over:.0f} px wider than its panel at {size:g} pt. "
                "Shorten the title or give it a second line; no size hides a title this long."
            )
        size -= STEP


def grid_headers(
    axes: Sequence[Sequence[Axes]],
    *,
    col_headers: Sequence[str] | None = None,
    row_headers: Sequence[str] | None = None,
    fontsize: float | None = None,
    col_pad: float = 10.0,
    row_pad: float = 12.0,
    color: str | None = None,
) -> tuple[list[Text], list[Text]]:
    """Place bold outer column and row headers around a 2-D grid of panels.

    Replaces repeated per-panel titles and y-axis labels on uniform grids. Each row header is
    measured against the outermost visible y-tick label and y-axis title of its leftmost panel so
    it never collides with them. Call after axis ticks, labels, and layout margins are set.
    """
    rows = [list(row) for row in axes]
    require(
        len(rows) > 0 and all(len(row) > 0 for row in rows),
        "grid_headers needs a non-empty 2-D axes grid",
    )
    ncols = len(rows[0])
    require(
        all(len(row) == ncols for row in rows),
        "grid_headers expects every row of axes to have the same number of columns",
    )
    if col_headers is not None:
        require(
            len(col_headers) == ncols,
            f"got {len(col_headers)} col_headers for a grid with {ncols} columns",
        )
    if row_headers is not None:
        require(
            len(row_headers) == len(rows),
            f"got {len(row_headers)} row_headers for a grid with {len(rows)} rows",
        )

    fig = rows[0][0].get_figure(root=True)
    assert fig is not None, "the axes must belong to a figure"
    on_dark = is_dark_color(fig.get_facecolor())  # type: ignore[union-attr]
    ink = color if color is not None else (DARK_INK if on_dark else INK)
    size = fontsize if fontsize is not None else float(mpl.rcParams["axes.labelsize"])

    col_texts: list[Text] = []
    if col_headers is not None:
        for ax, label in zip(rows[0], col_headers, strict=True):
            col_texts.append(
                ax.annotate(
                    label,
                    xy=(0.5, 1.0),
                    xycoords="axes fraction",
                    xytext=(0.0, col_pad),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=size,
                    fontweight="bold",
                    color=ink,
                )
            )

    row_texts: list[Text] = []
    if row_headers is not None:
        ensure_rendered(fig)
        renderer = fig.canvas.get_renderer()  # type: ignore[attr-defined]
        for row, label in zip(rows, row_headers, strict=True):
            ax = row[0]
            panel_left = ax.get_window_extent(renderer).x0
            reach = [panel_left]
            reach += [
                tick.label1.get_window_extent(renderer).x0
                for tick in ax.yaxis.get_major_ticks()
                if tick.label1.get_text() and tick.label1.get_visible()
            ]
            if ax.yaxis.label.get_text() and ax.yaxis.label.get_visible():
                reach.append(ax.yaxis.label.get_window_extent(renderer).x0)
            left_px = min(reach) - panel_left
            row_texts.append(
                ax.annotate(
                    label,
                    xy=(0.0, 0.5),
                    xycoords="axes fraction",
                    xytext=(units.to_points(left_px, fig=fig) - row_pad, 0.0),
                    textcoords="offset points",
                    ha="right",
                    va="center",
                    rotation=90,
                    fontsize=size,
                    fontweight="bold",
                    color=ink,
                )
            )

    return col_texts, row_texts
