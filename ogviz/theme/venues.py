"""Exact physical column-width and print-legibility presets for common scientific venues.

Authoring a figure at its target placement width avoids the silent shrink surprise where a wide
plate scaled down into a manuscript column turns 10 pt labels into 4 pt text. Each `Venue` pairs
the venue's column width (inches) with a matched `ogviz` typography scale, minimum printed point
floor, canvas colour, and panel-letter case convention.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

import matplotlib as mpl

from ogviz.require import require
from ogviz.theme import PAPER_WHITE, SVG_SALT, WARM_CANVAS, use_house_style

if TYPE_CHECKING:
    from collections.abc import Iterator


@dataclass(frozen=True)
class Venue:
    """Physical width and typography contract for a target publication venue."""

    name: str
    width_in: float
    scale: float
    min_pt: float
    lowercase_panels: bool = False
    canvas: str = PAPER_WHITE

    def figsize(self, aspect: float = 0.62) -> tuple[float, float]:
        """`(width_in, height_in)` at `aspect = height / width`."""
        require(aspect > 0.0, f"aspect ratio must be positive, got {aspect}")
        return (self.width_in, round(self.width_in * aspect, 2))


VENUES: dict[str, Venue] = {
    "nature_single": Venue(
        "nature_single", width_in=3.504, scale=0.45, min_pt=5.0, lowercase_panels=True
    ),
    "nature_double": Venue(
        "nature_double", width_in=7.205, scale=0.50, min_pt=5.0, lowercase_panels=True
    ),
    "science_single": Venue(
        "science_single", width_in=2.244, scale=0.42, min_pt=5.0, lowercase_panels=False
    ),
    "science_double": Venue(
        "science_double", width_in=7.244, scale=0.50, min_pt=5.0, lowercase_panels=False
    ),
    "neurips": Venue("neurips", width_in=5.5, scale=0.48, min_pt=6.0, lowercase_panels=False),
    "icml_single": Venue(
        "icml_single", width_in=3.25, scale=0.45, min_pt=6.0, lowercase_panels=False
    ),
    "icml_double": Venue(
        "icml_double", width_in=6.75, scale=0.50, min_pt=6.0, lowercase_panels=False
    ),
    "ieee_single": Venue(
        "ieee_single", width_in=3.5, scale=0.45, min_pt=6.0, lowercase_panels=False
    ),
    "ieee_double": Venue(
        "ieee_double", width_in=7.16, scale=0.50, min_pt=6.0, lowercase_panels=False
    ),
    "word": Venue("word", width_in=6.5, scale=0.62, min_pt=9.0, lowercase_panels=False),
    "slide": Venue(
        "slide",
        width_in=12.8,
        scale=0.80,
        min_pt=12.0,
        lowercase_panels=False,
        canvas=WARM_CANVAS,
    ),
}


def venue(spec: str | Venue) -> Venue:
    """Resolve a venue name (e.g. `'nature_double'`, `'neurips'`, `'word'`) to its `Venue`."""
    if isinstance(spec, Venue):
        return spec
    require(
        spec in VENUES,
        f"unknown venue {spec!r}; choose one of {', '.join(sorted(VENUES))}",
    )
    return VENUES[spec]


def use_venue_style(
    spec: str | Venue,
    *,
    aspect: float = 0.62,
    svg_salt: str = SVG_SALT,
) -> Venue:
    """Apply house style scaled for 1:1 authoring at `spec`'s exact column width."""
    chosen = venue(spec)
    use_house_style(chosen.canvas, svg_salt=svg_salt, scale=chosen.scale)
    mpl.rcParams["figure.figsize"] = list(chosen.figsize(aspect))
    return chosen


@contextmanager
def venue_style(
    spec: str | Venue,
    *,
    aspect: float = 0.62,
    svg_salt: str = SVG_SALT,
) -> Iterator[Venue]:
    """Scope `use_venue_style()` to a `with` block, restoring prior rcParams on exit."""
    with mpl.rc_context():
        yield use_venue_style(spec, aspect=aspect, svg_salt=svg_salt)
