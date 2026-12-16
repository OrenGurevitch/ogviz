"""Raincloud (half-eye + raw rain + nested interval) distribution panel.

Separates the density slab, the summary interval (nested inner/outer quantiles with median dot),
and the individual raw observations into three non-overlapping horizontal or vertical lanes so the
underlying distribution shape and raw sample points never hide behind one another.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from scipy.stats import gaussian_kde

from ogviz.layout.frame import baseline, hairline_grid
from ogviz.layout.ticks import groups_its_ticks
from ogviz.marks import Z_IQR, Z_MEDIAN_DOT, Z_POINTS, Z_VIOLIN
from ogviz.orientation import (
    category_limits,
    category_tick_labels,
    category_ticks,
    is_vertical,
    stamp_orientation,
)
from ogviz.require import require
from ogviz.tags import mark
from ogviz.theme import INK, page_color

if TYPE_CHECKING:
    from collections.abc import Sequence

    from matplotlib.axes import Axes
    from numpy.typing import ArrayLike, NDArray

    from ogviz.orientation import Orientation


@dataclass(frozen=True)
class Raincloud:
    """One group for `raincloud_panel`: its name, finite observations, and colour."""

    label: str
    values: NDArray[np.float64]
    color: str
    edge: str | None = None
    position: float | None = None

    def __init__(
        self,
        label: str,
        values: ArrayLike,
        color: str,
        *,
        edge: str | None = None,
        position: float | None = None,
    ) -> None:
        arr = np.asarray(values, dtype=float).ravel()
        finite = arr[np.isfinite(arr)]
        require(finite.size >= 2, f"Raincloud {label!r} needs at least two finite values")
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "values", finite)
        object.__setattr__(self, "color", color)
        object.__setattr__(self, "edge", edge)
        object.__setattr__(self, "position", position)


def _half_density(
    values: NDArray[np.float64], points: int = 200
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Unit-height KDE over `[min, max]` of `values`, falling back to a flat bar if degenerate."""
    low, high = float(values.min()), float(values.max())
    if high - low <= 1e-12:
        grid = np.array([low - 1e-3, low, low + 1e-3], dtype=float)
        return grid, np.array([0.0, 1.0, 0.0], dtype=float)
    grid = np.linspace(low, high, points)
    density = gaussian_kde(values)(grid)
    peak = float(density.max())
    return grid, (density / peak if peak > 0.0 else np.zeros_like(density))


@groups_its_ticks
def raincloud_panel(
    ax: Axes,
    groups: Sequence[Raincloud],
    *,
    orientation: Orientation = "horizontal",
    cloud_width: float = 0.36,
    rain_width: float = 0.22,
    rain_offset: float = 0.12,
    cloud_alpha: float = 0.32,
    point_size: float = 20.0,
    point_alpha: float = 0.55,
    inner_quantiles: tuple[float, float] = (0.25, 0.75),
    outer_quantiles: tuple[float, float] = (0.025, 0.975),
    seed: int = 0,
    grid: bool = True,
) -> None:
    """Draw half-density clouds, nested interval bars, and raw jittered points for each group."""
    require(len(groups) > 0, "raincloud_panel needs at least one Raincloud group")
    require(
        0.0
        <= outer_quantiles[0]
        <= inner_quantiles[0]
        <= inner_quantiles[1]
        <= outer_quantiles[1]
        <= 1.0,
        "quantiles must satisfy outer_low <= inner_low <= inner_high <= outer_high in [0, 1]",
    )
    stamp_orientation(ax, orientation)
    mark(ax, "category_axis")
    upright = is_vertical(orientation)
    rng = np.random.default_rng(seed)

    positions = [
        float(index) if group.position is None else float(group.position)
        for index, group in enumerate(groups)
    ]

    for pos, group in zip(positions, groups, strict=True):
        edge = group.edge or group.color
        grid_v, density = _half_density(group.values)
        slab_base = pos + 0.05
        slab_top = slab_base + density * cloud_width

        if upright:
            ax.fill_betweenx(
                grid_v,
                slab_base,
                slab_top,
                facecolor=group.color,
                alpha=cloud_alpha,
                edgecolor="none",
                zorder=Z_VIOLIN,
            )
            ax.plot(slab_top, grid_v, color=edge, linewidth=1.3, zorder=Z_VIOLIN + 0.1)
        else:
            ax.fill_between(
                grid_v,
                slab_base,
                slab_top,
                facecolor=group.color,
                alpha=cloud_alpha,
                edgecolor="none",
                zorder=Z_VIOLIN,
            )
            ax.plot(grid_v, slab_top, color=edge, linewidth=1.3, zorder=Z_VIOLIN + 0.1)

        out_lo, in_lo, med, in_hi, out_hi = np.quantile(
            group.values,
            [outer_quantiles[0], inner_quantiles[0], 0.5, inner_quantiles[1], outer_quantiles[1]],
        )
        if upright:
            ax.plot([pos, pos], [out_lo, out_hi], color=INK, linewidth=1.6, zorder=Z_IQR)
            ax.plot(
                [pos, pos],
                [in_lo, in_hi],
                color=INK,
                linewidth=4.8,
                solid_capstyle="round",
                zorder=Z_IQR + 0.1,
            )
            ax.plot(
                [pos],
                [med],
                marker="o",
                markersize=6.0,
                markerfacecolor=page_color(),
                markeredgecolor=INK,
                markeredgewidth=1.5,
                zorder=Z_MEDIAN_DOT,
            )
        else:
            ax.plot([out_lo, out_hi], [pos, pos], color=INK, linewidth=1.6, zorder=Z_IQR)
            ax.plot(
                [in_lo, in_hi],
                [pos, pos],
                color=INK,
                linewidth=4.8,
                solid_capstyle="round",
                zorder=Z_IQR + 0.1,
            )
            ax.plot(
                [med],
                [pos],
                marker="o",
                markersize=6.0,
                markerfacecolor=page_color(),
                markeredgecolor=INK,
                markeredgewidth=1.5,
                zorder=Z_MEDIAN_DOT,
            )

        jitter = rng.uniform(
            pos - rain_offset - rain_width, pos - rain_offset, size=group.values.size
        )
        if upright:
            ax.scatter(
                jitter,
                group.values,
                s=point_size,
                color=group.color,
                alpha=point_alpha,
                edgecolors="none",
                zorder=Z_POINTS,
            )
        else:
            ax.scatter(
                group.values,
                jitter,
                s=point_size,
                color=group.color,
                alpha=point_alpha,
                edgecolors="none",
                zorder=Z_POINTS,
            )

    category_ticks(ax, orientation)(positions)
    category_tick_labels(ax, orientation)([group.label for group in groups])
    category_limits(ax, orientation)(
        min(positions) - rain_offset - rain_width - 0.12,
        max(positions) + 0.05 + cloud_width + 0.12,
    )
    if grid:
        hairline_grid(ax, axis="y" if upright else "x")
    baseline(ax, axis="x" if upright else "y")
