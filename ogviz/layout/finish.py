"""The header, the layout under it and the note below, in the one order that works."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from ogviz.layout.caption import caption
from ogviz.layout.header import fit_under_header, titled
from ogviz.theme import SUBTITLE_SIZE, TITLE_SIZE

if TYPE_CHECKING:
    from collections.abc import Mapping

    from matplotlib.figure import Figure


def finish(
    fig: Figure,
    title: str,
    *,
    subtitle: str | None = None,
    highlights: Mapping[str, str] | None = None,
    note: str | None = None,
    size: float = TITLE_SIZE,
    subtitle_size: float = SUBTITLE_SIZE,
    align: Literal["center", "left"] = "center",
) -> list[str]:
    """Title the figure, fit the panels under the title, then put `note` below them.

    Three calls whose order cannot be guessed from their names and fails silently when wrong:
    `titled` returns where the header ends, `fit_under_header` needs that number or the panels grow
    into the title, and `caption` must come last because it reserves its row by moving the axes the
    layout has just placed. Two projects wrote this same wrapper, under this same name, for that
    reason. Call it once, after everything is plotted and before `save`.

    Pass `highlights={"Series A": color_a, ...}` with `<Series A>` tokens in `title` or `subtitle`
    to colour-code series names inline in the header instead of drawing a separate legend.

    The three calls stay public for a figure that needs something between them. RETURNS WHAT IT
    COULD NOT DO, empty when all of it worked: a layout the figure refused, or a note that could
    not be given its row. The gate reports the consequence of either; this says the cause first.
    """
    header_bottom = titled(
        fig,
        title,
        subtitle=subtitle,
        highlights=highlights,
        size=size,
        subtitle_size=subtitle_size,
        align=align,
    )
    undone: list[str] = []
    if not fit_under_header(fig, header_bottom):
        undone.append("the panels could not be laid out under the header")
    if note is not None:
        undone += caption(fig, note)
    return undone
