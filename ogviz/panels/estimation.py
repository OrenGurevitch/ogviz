"""Two-panel estimation plot (Gardner-Altman / DABEST style): raw data beside bootstrap effect size.

Shifts emphasis from binary p-value stars to effect magnitude and uncertainty: the left panel shows
all raw observations (unpaired jittered clouds or paired slopes) with mean +/- SD bars, and the
right panel displays the bootstrap sampling distribution of the mean difference with its 95% CI
and zero-effect reference rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from scipy.stats import gaussian_kde

from ogviz.layout.frame import baseline, hairline_grid
from ogviz.layout.ticks import format_value, grouped_ticks
from ogviz.marks import Z_IQR, Z_MEDIAN_DOT, Z_POINTS, Z_VIOLIN
from ogviz.orientation import stamp_orientation
from ogviz.panels.reference import reference_line
from ogviz.require import require
from ogviz.tags import mark
from ogviz.theme import INK, MUTED_INK, SERIES, page_color

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from numpy.typing import ArrayLike, NDArray


@dataclass(frozen=True)
class EstimateResult:
    """Summary returned by `estimation_panel` so captions and prose report the exact same CI."""

    difference: float
    ci_low: float
    ci_high: float
    bootstrap: NDArray[np.float64]


def _bootstrap_mean_diff(
    control: NDArray[np.float64],
    treatment: NDArray[np.float64],
    *,
    paired: bool,
    n_boot: int,
    ci: float,
    seed: int,
) -> EstimateResult:
    rng = np.random.default_rng(seed)
    if paired:
        deltas = treatment - control
        observed = float(deltas.mean())
        idx = rng.integers(0, deltas.size, size=(n_boot, deltas.size))
        boot = deltas[idx].mean(axis=1)
    else:
        observed = float(treatment.mean() - control.mean())
        idx_c = rng.integers(0, control.size, size=(n_boot, control.size))
        idx_t = rng.integers(0, treatment.size, size=(n_boot, treatment.size))
        boot = treatment[idx_t].mean(axis=1) - control[idx_c].mean(axis=1)
    alpha = (1.0 - ci) / 2.0
    low, high = np.quantile(boot, [alpha, 1.0 - alpha])
    return EstimateResult(
        difference=observed,
        ci_low=float(low),
        ci_high=float(high),
        bootstrap=boot,
    )


def estimation_panel(
    ax_raw: Axes,
    ax_effect: Axes,
    control: ArrayLike,
    treatment: ArrayLike,
    *,
    labels: tuple[str, str] = ("Control", "Treatment"),
    colors: tuple[str, str] = (SERIES[0], SERIES[1]),
    paired: bool = False,
    n_boot: int = 2000,
    ci: float = 0.95,
    seed: int = 0,
    ylabel: str = "",
    effect_label: str = "Mean difference",
    category_label: str = "Group",
    point_size: float = 28.0,
) -> EstimateResult:
    """Draw raw observations on `ax_raw` and the bootstrap difference on `ax_effect`."""
    ctrl = np.asarray(control, dtype=float).ravel()
    trt = np.asarray(treatment, dtype=float).ravel()
    if paired:
        require(
            ctrl.size == trt.size,
            f"paired estimation needs equal lengths ({ctrl.size} vs {trt.size})",
        )
        valid = np.isfinite(ctrl) & np.isfinite(trt)
        ctrl, trt = ctrl[valid], trt[valid]
    else:
        ctrl = ctrl[np.isfinite(ctrl)]
        trt = trt[np.isfinite(trt)]
    require(
        ctrl.size >= 2 and trt.size >= 2,
        "estimation_panel needs at least 2 finite values per group",
    )
    require(0.0 < ci < 1.0, f"ci must be in (0, 1), got {ci}")
    require(n_boot >= 100, f"n_boot must be at least 100, got {n_boot}")

    result = _bootstrap_mean_diff(ctrl, trt, paired=paired, n_boot=n_boot, ci=ci, seed=seed)
    rng = np.random.default_rng(seed)

    # Left panel: raw observations + offset mean +/- SD summaries.
    stamp_orientation(ax_raw, "vertical")
    mark(ax_raw, "category_axis")
    if paired:
        for c_val, t_val in zip(ctrl, trt, strict=True):
            ax_raw.plot(
                [0.0, 1.0], [c_val, t_val], color=MUTED_INK, alpha=0.25, linewidth=1.0, zorder=1
            )
        ax_raw.scatter(
            np.zeros_like(ctrl),
            ctrl,
            s=point_size,
            color=colors[0],
            alpha=0.75,
            edgecolors="none",
            zorder=Z_POINTS,
        )
        ax_raw.scatter(
            np.ones_like(trt),
            trt,
            s=point_size,
            color=colors[1],
            alpha=0.75,
            edgecolors="none",
            zorder=Z_POINTS,
        )
    else:
        for pos, vals, col in ((0.0, ctrl, colors[0]), (1.0, trt, colors[1])):
            xs = pos + rng.uniform(-0.14, 0.14, size=vals.size)
            ax_raw.scatter(
                xs, vals, s=point_size, color=col, alpha=0.65, edgecolors="none", zorder=Z_POINTS
            )

    for pos, vals, offset in ((0.0, ctrl, -0.24), (1.0, trt, 0.24)):
        mean = float(vals.mean())
        sd = float(vals.std(ddof=1))
        x_bar = pos + offset
        ax_raw.plot([x_bar, x_bar], [mean - sd, mean + sd], color=INK, linewidth=2.0, zorder=Z_IQR)
        ax_raw.plot(
            [x_bar],
            [mean],
            marker="o",
            markersize=6.5,
            markerfacecolor=INK,
            markeredgecolor=page_color(),
            markeredgewidth=1.0,
            zorder=Z_MEDIAN_DOT,
        )

    ax_raw.set_xticks([0.0, 1.0])
    ax_raw.set_xticklabels(list(labels))
    ax_raw.set_xlim(-0.45, 1.45)
    if ylabel:
        ax_raw.set_ylabel(ylabel)
    if category_label:
        ax_raw.set_xlabel(category_label)
    hairline_grid(ax_raw, axis="y")
    baseline(ax_raw, axis="x")
    grouped_ticks(ax_raw, "y")

    # Right panel: bootstrap half-density + point estimate + CI + zero line.
    stamp_orientation(ax_effect, "vertical")
    mark(ax_effect, "category_axis")
    boot = result.bootstrap
    lo_b, hi_b = float(boot.min()), float(boot.max())
    if hi_b - lo_b > 1e-12:
        grid_y = np.linspace(lo_b, hi_b, 200)
        dens = gaussian_kde(boot)(grid_y)
        dens = dens / float(dens.max()) * 0.42
        ax_effect.fill_betweenx(
            grid_y, 0.0, dens, facecolor=colors[1], alpha=0.35, edgecolor="none", zorder=Z_VIOLIN
        )
        ax_effect.plot(dens, grid_y, color=colors[1], linewidth=1.3, zorder=Z_VIOLIN + 0.1)

    ax_effect.plot(
        [0.0, 0.0],
        [result.ci_low, result.ci_high],
        color=INK,
        linewidth=2.4,
        solid_capstyle="round",
        zorder=Z_IQR,
    )
    ax_effect.plot(
        [0.0],
        [result.difference],
        marker="o",
        markersize=7.5,
        markerfacecolor=INK,
        markeredgecolor=page_color(),
        markeredgewidth=1.2,
        zorder=Z_MEDIAN_DOT,
    )

    span_lo = min(0.0, lo_b, result.ci_low)
    span_hi = max(0.0, hi_b, result.ci_high)
    pad = (span_hi - span_lo or 1.0) * 0.14
    ax_effect.set_ylim(span_lo - pad, span_hi + pad)
    ax_effect.set_xlim(-0.22, 0.62)
    ax_effect.set_xticks([0.0])
    diff_str = format_value(result.difference, signed=True)
    ax_effect.set_xticklabels([f"{labels[1]} \u2212 {labels[0]}\n({diff_str})"])
    ax_effect.set_xlabel("Contrast")
    ax_effect.set_ylabel(effect_label)
    reference_line(ax_effect, 0.0, "", orientation="vertical")
    hairline_grid(ax_effect, axis="y")
    baseline(ax_effect, axis="x")
    grouped_ticks(ax_effect, "y")
    return result
