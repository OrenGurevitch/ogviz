"""Continuous traces with shaded uncertainty ribbons and optional protocol phase bands.

`line_panel` is built for a handful of discrete measurements with markers. Timecourses and
continuous profiles need a different mark: dense traces with pointwise confidence or quantile
ribbons (`fill_between`), optional shaded epoch/phase windows with clean top-strip labels, and
z-order discipline so ribbons never bury axes spines or reference lines.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np

from ogviz.layout.frame import hairline_grid, legend_pill
from ogviz.layout.ticks import groups_its_ticks
from ogviz.panels.reference import reference_line
from ogviz.require import require
from ogviz.tags import mark
from ogviz.theme import INK, MUTED_INK, knockout_bbox, page_color

if TYPE_CHECKING:
    from collections.abc import Sequence

    from matplotlib.axes import Axes
    from matplotlib.text import Text
    from numpy.typing import ArrayLike, NDArray

BAND_LINE_WIDTH = 2.4
BAND_ALPHA = 0.20
INNER_BAND_ALPHA = 0.36
PHASE_FILL = "#EFEDE4"
PHASE_ALPHA = 0.65
PHASE_RULE_COLOR = "#BDBAA8"
Z_PHASE = 0.4  # beneath gridlines and spines
Z_RIBBON = 1.6  # above gridlines, beneath spines (2.5) so ribbons never bury the frame
Z_TRACE_MUTED = 3.0
Z_TRACE = 4.0


@dataclass(frozen=True)
class Band:
    """One continuous trace paired with its lower and upper uncertainty bounds.

    Pass `inner=(low_inner, high_inner)` to layer a tighter nested interval (such as 50% IQR
    inside a 95% outer band, `ggdist`-style lineribbon) using `inner_alpha`.
    """

    label: str
    x: NDArray[np.float64]
    y: NDArray[np.float64]
    low: NDArray[np.float64]
    high: NDArray[np.float64]
    color: str
    inner: tuple[NDArray[np.float64], NDArray[np.float64]] | None = None
    inner_alpha: float = INNER_BAND_ALPHA
    linestyle: str = "-"
    linewidth: float = BAND_LINE_WIDTH
    alpha: float = BAND_ALPHA
    muted: bool = False
    order: int = field(default=0, compare=False)

    def __init__(
        self,
        label: str,
        x: ArrayLike,
        y: ArrayLike,
        low: ArrayLike,
        high: ArrayLike,
        color: str,
        *,
        inner: tuple[ArrayLike, ArrayLike] | None = None,
        inner_alpha: float = INNER_BAND_ALPHA,
        linestyle: str = "-",
        linewidth: float = BAND_LINE_WIDTH,
        alpha: float = BAND_ALPHA,
        muted: bool = False,
        order: int = 0,
    ) -> None:
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "x", np.asarray(x, dtype=float))
        object.__setattr__(self, "y", np.asarray(y, dtype=float))
        object.__setattr__(self, "low", np.asarray(low, dtype=float))
        object.__setattr__(self, "high", np.asarray(high, dtype=float))
        object.__setattr__(self, "color", color)
        object.__setattr__(
            self,
            "inner",
            None
            if inner is None
            else (np.asarray(inner[0], dtype=float), np.asarray(inner[1], dtype=float)),
        )
        object.__setattr__(self, "inner_alpha", float(inner_alpha))
        object.__setattr__(self, "linestyle", linestyle)
        object.__setattr__(self, "linewidth", float(linewidth))
        object.__setattr__(self, "alpha", float(alpha))
        object.__setattr__(self, "muted", bool(muted))
        object.__setattr__(self, "order", int(order))


@dataclass(frozen=True)
class Phase:
    """One protocol epoch or time window shaded behind the traces."""

    start: float
    end: float
    label: str = ""
    color: str = PHASE_FILL
    alpha: float = PHASE_ALPHA
    border: bool = True


def _blend_over_page(color: str, alpha: float) -> str:
    """Premultiplied hex colour of `color` drawn at `alpha` over the active page colour."""
    from matplotlib.colors import to_hex, to_rgb

    fg = np.asarray(to_rgb(color), dtype=float)
    bg = np.asarray(to_rgb(page_color()), dtype=float)
    blended = np.clip(fg * alpha + bg * (1.0 - alpha), 0.0, 1.0)
    return to_hex((float(blended[0]), float(blended[1]), float(blended[2])))


def _validate_band(band: Band) -> None:
    require(band.x.ndim == 1 and band.x.size > 0, f"{band.label}: x must be a non-empty 1-D array")
    for name in ("y", "low", "high"):
        arr = getattr(band, name)
        require(
            arr.shape == band.x.shape,
            f"{band.label}: {name} has shape {arr.shape} and x has shape {band.x.shape}",
        )
    require(
        bool(np.all(np.isfinite(band.x))),
        f"{band.label}: x must contain only finite coordinates",
    )
    valid = np.isfinite(band.low) & np.isfinite(band.high)
    require(
        bool(np.all(band.low[valid] <= band.high[valid] + 1e-12)),
        f"{band.label}: lower band bound exceeds upper bound",
    )
    require(0.0 <= band.alpha <= 1.0, f"{band.label}: alpha must be in [0, 1], got {band.alpha}")
    if band.inner is not None:
        inner_low, inner_high = band.inner
        for name, arr in (("inner[0]", inner_low), ("inner[1]", inner_high)):
            require(
                arr.shape == band.x.shape,
                f"{band.label}: {name} has shape {arr.shape} and x has shape {band.x.shape}",
            )
        valid_inner = np.isfinite(inner_low) & np.isfinite(inner_high)
        require(
            bool(np.all(inner_low[valid_inner] <= inner_high[valid_inner] + 1e-12)),
            f"{band.label}: inner lower bound exceeds inner upper bound",
        )
        require(
            0.0 <= band.inner_alpha <= 1.0,
            f"{band.label}: inner_alpha must be in [0, 1], got {band.inner_alpha}",
        )


@groups_its_ticks
def band_panel(
    ax: Axes,
    series: Sequence[Band],
    *,
    phases: Sequence[Phase] = (),
    reference: tuple[float, str] | None = None,
    legend: bool = True,
    legend_loc: str = "upper right",
    legend_below: bool = False,
    grid: bool = True,
    headroom: float = 0.14,
    bottom_pad: float = 0.08,
    phase_fontsize: float = 11.5,
) -> None:
    """Draw continuous traces with uncertainty ribbons and optional shaded phase windows.

    Ribbons are drawn below the axes spines (`zorder=1.6`) so they never trigger `buried_baselines`
    when touching the left edge, and phase shading is tagged as `"backdrop"` so labels placed in
    the upper phase strip pass `text_over_data` and `colliding_ink` cleanly.

    Pass `legend=False` and follow with `label_band_ends(ax, series)` to name traces directly at
    their right endpoints instead of using a legend box.
    """
    require(series, "band_panel needs at least one Band series")
    for band in series:
        _validate_band(band)
    for phase in phases:
        require(
            phase.end >= phase.start,
            f"phase {phase.label!r} ends ({phase.end:g}) before it starts ({phase.start:g})",
        )

    xs = np.concatenate([band.x for band in series])
    vals = np.concatenate(
        [arr[np.isfinite(arr)] for band in series for arr in (band.y, band.low, band.high)]
    )
    require(vals.size > 0, "band_panel series contain no finite values")
    x_min, x_max = float(xs.min()), float(xs.max())
    y_min, y_max = float(vals.min()), float(vals.max())
    if reference is not None:
        y_min = min(y_min, float(reference[0]))
        y_max = max(y_max, float(reference[0]))
    y_span = y_max - y_min or max(abs(y_max) * 0.1, 0.1)

    has_phase_labels = any(phase.label.strip() for phase in phases)
    top_pad = max(headroom, 0.22) if has_phase_labels else headroom
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min - bottom_pad * y_span, y_max + top_pad * y_span)

    if grid:
        hairline_grid(ax, axis="y")

    drawn_borders: set[float] = set()
    for phase in phases:
        span = ax.axvspan(
            phase.start,
            phase.end,
            facecolor=phase.color,
            alpha=phase.alpha,
            edgecolor="none",
            zorder=Z_PHASE,
        )
        mark(span, "backdrop")
        if phase.border:
            for edge in (phase.start, phase.end):
                key = round(float(edge), 9)
                if x_min < edge < x_max and key not in drawn_borders:
                    drawn_borders.add(key)
                    rule = ax.axvline(
                        edge,
                        color=PHASE_RULE_COLOR,
                        linewidth=1.0,
                        linestyle="--",
                        zorder=Z_PHASE + 0.1,
                    )
                    mark(rule, "backdrop")

    for band in sorted(series, key=lambda item: (not item.muted, item.order)):
        z_line = Z_TRACE_MUTED if band.muted else Z_TRACE
        valid = np.isfinite(band.y) & np.isfinite(band.low) & np.isfinite(band.high)
        if np.any(valid):
            ax.fill_between(
                band.x,
                band.low,
                band.high,
                where=valid.tolist(),
                color=band.color,
                alpha=band.alpha,
                linewidth=0.0,
                zorder=Z_RIBBON,
            )
        if band.inner is not None:
            inner_low, inner_high = band.inner
            valid_inner = np.isfinite(band.y) & np.isfinite(inner_low) & np.isfinite(inner_high)
            if np.any(valid_inner):
                ax.fill_between(
                    band.x,
                    inner_low,
                    inner_high,
                    where=valid_inner.tolist(),
                    color=band.color,
                    alpha=band.inner_alpha,
                    linewidth=0.0,
                    zorder=Z_RIBBON + 0.1,
                )
        ax.plot(
            band.x,
            band.y,
            color=band.color,
            linewidth=band.linewidth,
            linestyle=band.linestyle,
            label=band.label,
            solid_capstyle="round",
            solid_joinstyle="round",
            zorder=z_line,
        )

    if reference is not None:
        ref_value, ref_label = reference
        reference_line(ax, ref_value, ref_label)

    if has_phase_labels:
        _, y_top = ax.get_ylim()
        label_y = y_top - 0.035 * (y_top - (y_min - bottom_pad * y_span))
        for phase in phases:
            if not phase.label.strip():
                continue
            mid = 0.5 * (max(phase.start, x_min) + min(phase.end, x_max))
            ax.text(
                mid,
                label_y,
                phase.label,
                ha="center",
                va="top",
                fontsize=phase_fontsize,
                fontweight="bold",
                color=MUTED_INK,
                bbox=knockout_bbox(facecolor=_blend_over_page(phase.color, phase.alpha)),
                zorder=Z_TRACE + 1.0,
            )

    ax.spines["left"].set(linewidth=1.6, color=INK, zorder=2.5)
    ax.spines["bottom"].set(linewidth=1.6, color=INK, zorder=2.5)

    if legend:
        if legend_below:
            legend_pill(
                ax,
                loc="upper center",
                bbox_to_anchor=(0.5, -0.18),
                ncol=len(series),
                columnspacing=2.0,
            )
        else:
            legend_pill(ax, loc=legend_loc)


def label_band_ends(
    ax: Axes,
    series: Sequence[Band],
    *,
    fontsize: float | None = None,
) -> list[Text]:
    """Name each trace at its right-hand endpoint in its own colour, in place of a legend."""
    from ogviz.layout.stacking import place_end_labels

    require(series, "label_band_ends needs at least one Band series")
    ends: list[float] = []
    for band in series:
        finite = band.y[np.isfinite(band.y)]
        require(finite.size > 0, f"{band.label}: no finite y values to label")
        ends.append(float(finite[-1]))
    x_low, x_high = ax.get_xlim()
    x_gap = (x_high - x_low) * 0.018
    return place_end_labels(
        ax,
        [band.label for band in series],
        ends,
        x=x_high + x_gap,
        colors=[MUTED_INK if band.muted else band.color for band in series],
        fontsize=fontsize,
    )
