"""Millimeter-accurate layout-free canvas for asymmetric multi-panel scientific figures.

Journal plates rarely fit a uniform row-by-column grid: a 2+3 magazine spread, a full-width top
banner over three columns, or a tall hero panel beside three stacked sidebar plots all need exact
panel placement without GridSpec workarounds or `tight_layout` shrinking one panel's font scale.

`FigureCanvas` works in physical millimeters with a top-left origin (`x` right, `y` down), pairs
directly with `venue_style()` presets (e.g. `nature_double` = 183 mm, `cell_double` = 174 mm),
and delegates saving and verification to `ogviz.save()` so every millimeter-placed panel still
passes the deterministic QC gate (`colliding_ink`, `text_off_canvas`, `type_too_small`,
`hairline_stroke`, `panel_letters_misaligned`, and colour checks) before touching disk.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import matplotlib.pyplot as plt

from ogviz.require import require
from ogviz.tags import mark
from ogviz.units import CM_PER_INCH

if TYPE_CHECKING:
    import os
    from collections.abc import Callable, Iterable, Mapping, Sequence
    from pathlib import Path

    from matplotlib.axes import Axes
    from matplotlib.figure import Figure

    from ogviz.theme.venues import Venue

MM_PER_INCH = CM_PER_INCH * 10.0  # 25.4
_BOUNDS_EPS_MM = 1e-6


def _resolve_gaps(gap: float | Sequence[float], count: int, label: str) -> list[float]:
    if count <= 1:
        return []
    if isinstance(gap, (int, float)):
        value = float(gap)
        require(value >= 0.0, f"{label} gap must be non-negative, got {value}")
        return [value] * (count - 1)
    gaps = [float(g) for g in gap]
    require(
        len(gaps) == count - 1,
        f"{label} with {count} panels needs {count - 1} gap(s), got {len(gaps)}",
    )
    require(all(g >= 0.0 for g in gaps), f"{label} gaps must be non-negative, got {gaps}")
    return gaps


def _partition(
    available: float,
    *,
    count: int | None,
    ratios: Sequence[float] | None,
    sizes: Sequence[float] | None,
    gap: float | Sequence[float],
    axis_name: str,
) -> tuple[list[float], list[float]]:
    """Return `(sizes_mm, gaps_mm)` for `row` or `column`."""
    chosen = sum(opt is not None for opt in (count, ratios, sizes))
    require(
        chosen == 1,
        f"{axis_name} takes exactly one of count, ratios, or explicit sizes",
    )
    if sizes is not None:
        explicit = [float(v) for v in sizes]
        require(len(explicit) >= 1, f"{axis_name} needs at least one panel")
        require(all(v > 0.0 for v in explicit), f"{axis_name} sizes must be positive: {explicit}")
        gaps = _resolve_gaps(gap, len(explicit), axis_name)
        return explicit, gaps
    if count is not None:
        require(count >= 1, f"{axis_name} count must be at least 1, got {count}")
        weights = [1.0] * count
    else:
        assert ratios is not None
        weights = [float(r) for r in ratios]
        require(len(weights) >= 1, f"{axis_name} ratios must be non-empty")
        require(all(r > 0.0 for r in weights), f"{axis_name} ratios must be positive: {weights}")
    gaps = _resolve_gaps(gap, len(weights), axis_name)
    usable = available - sum(gaps)
    require(
        usable > 0.0,
        f"{axis_name} gaps ({sum(gaps):.2f} mm) leave no room in {available:.2f} mm",
    )
    total_weight = sum(weights)
    computed = [usable * w / total_weight for w in weights]
    return computed, gaps


class FigureCanvas:
    """Physical millimeter canvas with top-left `(x, y, w, h)` placement for asymmetric plates.

    Coordinates are in millimeters measured from the top-left corner of the page (`x` right,
    `y` down). `row()` and `column()` split horizontal or vertical bands by equal counts,
    relative ratios, or explicit millimeter sizes, while `ax()` places any individual panel at
    arbitrary coordinates and `cax()` places an unregistered auxiliary axes (colourbar or inset).
    """

    def __init__(
        self,
        width_mm: float | None = None,
        height_mm: float | None = None,
        *,
        venue: str | Venue | None = None,
        aspect: float = 0.62,
        left: float = 14.0,
        right: float = 6.0,
        top: float = 10.0,
        bottom: float = 12.0,
        facecolor: str | None = None,
        dpi: float | None = None,
    ) -> None:
        from ogviz.theme.venues import venue as resolve_venue

        chosen_venue = resolve_venue(venue) if venue is not None else None
        if width_mm is None:
            require(
                chosen_venue is not None,
                "pass width_mm and height_mm, or pass venue= to derive the width from a preset",
            )
            assert chosen_venue is not None
            width_mm = round(chosen_venue.width_in * MM_PER_INCH, 2)
        if height_mm is None:
            require(aspect > 0.0, f"aspect must be positive, got {aspect}")
            height_mm = round(float(width_mm) * aspect, 2)

        self.width_mm = float(width_mm)
        self.height_mm = float(height_mm)
        require(self.width_mm > 0.0, f"width_mm must be positive, got {self.width_mm}")
        require(self.height_mm > 0.0, f"height_mm must be positive, got {self.height_mm}")

        self.left = float(left)
        self.right = float(right)
        self.top = float(top)
        self.bottom = float(bottom)
        require(
            self.left >= 0.0 and self.right >= 0.0 and self.top >= 0.0 and self.bottom >= 0.0,
            f"margins must be non-negative, got ({left}, {right}, {top}, {bottom})",
        )
        require(
            self.left + self.right < self.width_mm,
            f"left + right margins ({self.left + self.right:g} mm) exceed width "
            f"({self.width_mm:g} mm)",
        )
        require(
            self.top + self.bottom < self.height_mm,
            f"top + bottom margins ({self.top + self.bottom:g} mm) exceed height "
            f"({self.height_mm:g} mm)",
        )

        self.venue: Venue | None = chosen_venue
        self.panels: list[Axes] = []

        fig_kwargs: dict[str, Any] = {
            "figsize": (self.width_mm / MM_PER_INCH, self.height_mm / MM_PER_INCH),
        }
        if facecolor is not None:
            fig_kwargs["facecolor"] = facecolor
        elif chosen_venue is not None:
            fig_kwargs["facecolor"] = chosen_venue.canvas
        if dpi is not None:
            fig_kwargs["dpi"] = dpi

        self.fig: Figure = plt.figure(**fig_kwargs)
        mark(self.fig, "layout_pinned")

    @classmethod
    def for_venue(
        cls,
        spec: str | Venue,
        *,
        height_mm: float | None = None,
        aspect: float = 0.62,
        left: float = 14.0,
        right: float = 6.0,
        top: float = 10.0,
        bottom: float = 12.0,
        facecolor: str | None = None,
        dpi: float | None = None,
    ) -> FigureCanvas:
        """Create a 1:1 millimeter canvas sized to a named journal or presentation `Venue`."""
        return cls(
            width_mm=None,
            height_mm=height_mm,
            venue=spec,
            aspect=aspect,
            left=left,
            right=right,
            top=top,
            bottom=bottom,
            facecolor=facecolor,
            dpi=dpi,
        )

    @property
    def inner_width_mm(self) -> float:
        """Usable horizontal span between default `left` and `right` margins in millimeters."""
        return self.width_mm - self.left - self.right

    @property
    def inner_height_mm(self) -> float:
        """Usable vertical span between default `top` and `bottom` margins in millimeters."""
        return self.height_mm - self.top - self.bottom

    def ax(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        register: bool = True,
        **kwargs: Any,
    ) -> Axes:
        """Place an axes at top-left millimeter box `(x, y, w, h)`."""
        x_f, y_f, w_f, h_f = float(x), float(y), float(w), float(h)
        require(w_f > 0.0 and h_f > 0.0, f"panel size must be positive, got ({w_f}, {h_f}) mm")
        require(
            x_f >= -_BOUNDS_EPS_MM and y_f >= -_BOUNDS_EPS_MM,
            f"panel origin ({x_f:g}, {y_f:g}) mm falls outside the canvas",
        )
        require(
            x_f + w_f <= self.width_mm + _BOUNDS_EPS_MM,
            f"panel right edge ({x_f + w_f:.2f} mm) exceeds canvas width ({self.width_mm:.2f} mm)",
        )
        require(
            y_f + h_f <= self.height_mm + _BOUNDS_EPS_MM,
            f"panel bottom edge ({y_f + h_f:.2f} mm) exceeds canvas height "
            f"({self.height_mm:.2f} mm)",
        )
        left_frac = max(0.0, x_f) / self.width_mm
        bottom_frac = max(0.0, self.height_mm - (y_f + h_f)) / self.height_mm
        width_frac = w_f / self.width_mm
        height_frac = h_f / self.height_mm
        axes = self.fig.add_axes((left_frac, bottom_frac, width_frac, height_frac), **kwargs)
        if register:
            self.panels.append(axes)
        return axes

    def cax(self, x: float, y: float, w: float, h: float, **kwargs: Any) -> Axes:
        """Place an unregistered auxiliary axes (colourbar or inset) at `(x, y, w, h)` mm."""
        return self.ax(x, y, w, h, register=False, **kwargs)

    def rect_mm(self, ax: Axes) -> tuple[float, float, float, float]:
        """Return `(x, y, w, h)` in top-left millimeters for an axes on this canvas."""
        require(
            ax.get_figure(root=True) is self.fig,
            "rect_mm expects an axes belonging to this FigureCanvas",
        )
        box = ax.get_position()
        x = float(box.x0) * self.width_mm
        w = float(box.width) * self.width_mm
        h = float(box.height) * self.height_mm
        y = (1.0 - float(box.y1)) * self.height_mm
        return (x, y, w, h)

    def row(
        self,
        y: float,
        height: float,
        *,
        count: int | None = None,
        ratios: Sequence[float] | None = None,
        widths: Sequence[float] | None = None,
        gap: float | Sequence[float] = 12.0,
        left: float | None = None,
        right: float | None = None,
        register: bool = True,
        **kwargs: Any,
    ) -> list[Axes]:
        """Place a horizontal row of panels at top `y` mm and `height` mm.

        Pass one of `count=3` (equal widths), `ratios=(0.62, 0.38)` (asymmetric split across the
        available width), or `widths=(90.0, 55.0)` (explicit mm widths starting at `left`).
        """
        x_start = self.left if left is None else float(left)
        x_right = self.right if right is None else float(right)
        available = self.width_mm - x_start - x_right
        panel_widths, gaps = _partition(
            available,
            count=count,
            ratios=ratios,
            sizes=widths,
            gap=gap,
            axis_name="row",
        )
        cursor = x_start
        created: list[Axes] = []
        for idx, width in enumerate(panel_widths):
            created.append(self.ax(cursor, y, width, height, register=register, **kwargs))
            cursor += width + (gaps[idx] if idx < len(gaps) else 0.0)
        return created

    def column(
        self,
        x: float,
        width: float,
        *,
        top: float | None = None,
        bottom: float | None = None,
        height: float | None = None,
        count: int | None = None,
        ratios: Sequence[float] | None = None,
        heights: Sequence[float] | None = None,
        gap: float | Sequence[float] = 12.0,
        register: bool = True,
        **kwargs: Any,
    ) -> list[Axes]:
        """Place a vertical column of panels at left `x` mm and `width` mm.

        Spans `[top, top + height]` when `height` is given, or `[top, height_mm - bottom]`
        otherwise. Pass one of `count`, `ratios`, or explicit `heights` in millimeters.
        """
        y_start = self.top if top is None else float(top)
        if height is not None:
            require(
                bottom is None,
                "pass either height or bottom to column(), not both",
            )
            available = float(height)
        else:
            y_bottom = self.bottom if bottom is None else float(bottom)
            available = self.height_mm - y_start - y_bottom
        panel_heights, gaps = _partition(
            available,
            count=count,
            ratios=ratios,
            sizes=heights,
            gap=gap,
            axis_name="column",
        )
        cursor = y_start
        created: list[Axes] = []
        for idx, panel_h in enumerate(panel_heights):
            created.append(self.ax(x, cursor, width, panel_h, register=register, **kwargs))
            cursor += panel_h + (gaps[idx] if idx < len(gaps) else 0.0)
        return created

    def panel_letters(
        self,
        axes: Sequence[Axes] | None = None,
        *,
        size: float | None = None,
        letters: str | None = None,
        lowercase: bool | None = None,
    ) -> None:
        """Add column-aligned panel letters to `axes` (or every registered panel in order)."""
        from ogviz.panels.benchmark import LETTER_SIZE
        from ogviz.panels.benchmark import panel_letters as place_letters

        target = self.panels if axes is None else axes
        if size is None:
            chosen_size = (
                round(LETTER_SIZE * self.venue.scale, 1) if self.venue is not None else LETTER_SIZE
            )
        else:
            chosen_size = size
        chosen_lower = (
            self.venue.lowercase_panels if (lowercase is None and self.venue is not None) else False
        )
        if lowercase is not None:
            chosen_lower = lowercase
        place_letters(target, size=chosen_size, letters=letters, lowercase=chosen_lower)

    def save(
        self,
        directory: str | os.PathLike[str],
        name: str,
        *,
        dpi: int = 200,
        check_overlap: bool = True,
        formats: Sequence[str] = ("png", "svg"),
        close: bool = True,
        crop: bool = False,
        settled: Callable[[str], None] | None = None,
        by_format: bool = False,
        metadata: Mapping[str, Any] | None = None,
        skip: str | Iterable[str] | None = None,
        extra_checks: Iterable[Callable[..., list[str]]] = (),
        venue: str | Venue | None = None,
        accessible: bool = True,
    ) -> list[Path]:
        """Settle, gate, and write the canvas, preserving exact declared mm dimensions."""
        from ogviz.layout.write import save as save_figure

        return save_figure(
            self.fig,
            directory,
            name,
            dpi=dpi,
            check_overlap=check_overlap,
            formats=formats,
            close=close,
            crop=crop,
            settled=settled,
            by_format=by_format,
            metadata=metadata,
            skip=skip,
            extra_checks=extra_checks,
            venue=self.venue if venue is None else venue,
            accessible=accessible,
        )

    def render_svg(
        self,
        *,
        check_overlap: bool = True,
        close: bool = False,
        crop: bool = False,
        settled: Callable[[str], None] | None = None,
        metadata: Mapping[str, Any] | None = None,
        skip: str | Iterable[str] | None = None,
        extra_checks: Iterable[Callable[..., list[str]]] = (),
        venue: str | Venue | None = None,
        accessible: bool = True,
    ) -> str:
        """Settle, gate, and render the canvas into a UTF-8 SVG string at declared mm size."""
        from ogviz.layout.write import render_svg as render_figure_svg

        return render_figure_svg(
            self.fig,
            check_overlap=check_overlap,
            close=close,
            crop=crop,
            settled=settled,
            metadata=metadata,
            skip=skip,
            extra_checks=extra_checks,
            venue=self.venue if venue is None else venue,
            accessible=accessible,
        )

    def close(self) -> None:
        """Close the underlying Matplotlib figure."""
        plt.close(self.fig)
