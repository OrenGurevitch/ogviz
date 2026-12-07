"""2-D structural slices with quantitative heatmaps, smooth ROI contours and error overlays.

Built for tomographic, microscopy and spatial-map figures where a grayscale structural underlay
carries a quantitative field, statistical map or binary segmentation mask on top. Five details
separate a publication slice plate from a raw `imshow` call:

  robust windowing         background air dominates raw percentiles, so grayscale contrast is
                           measured on positive finite pixels instead of the whole array;
  honest voxel overlays    the structural underlay interpolates smoothly (`bilinear`) while the
                           quantitative or statistical overlay stays `nearest`, so each colour
                           block represents one measured voxel rather than smoothed fiction;
  staircase-free contours  binary ROI masks are lightly smoothed and cubically upsampled before
                           contouring at 0.5, tracing smooth boundaries instead of voxel steps;
  CVD-safe error overlays  binary segmentation comparisons map true positive, false positive and
                           false negative into Okabe-Ito yellow, vermillion and sky blue;
  dark imaging plates      grayscale slices sit on `DARK_CANVAS` (`#111317`) with light ink and
                           haloed corner orientation markers, passing every `ogviz` QC rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import matplotlib.patheffects as patheffects
import numpy as np
from matplotlib.colors import Normalize, to_rgb
from scipy.ndimage import gaussian_filter, zoom

from ogviz.layout.ticks import typeset
from ogviz.require import require
from ogviz.tags import mark
from ogviz.theme import (
    DARK_CANVAS,
    DARK_INK,
    DARK_MUTED_INK,
    INK,
    MUTED_INK,
    ORIENT_ACCENT,
    is_dark_color,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from matplotlib.axes import Axes
    from matplotlib.colors import Colormap
    from matplotlib.contour import QuadContourSet
    from matplotlib.image import AxesImage
    from numpy.typing import ArrayLike, NDArray

# Okabe-Ito segmentation error palette: yellow and vermillion separate by lightness under
# deuteranopia, sky blue separates by hue, and all three read cleanly over grayscale anatomy.
SEG_FOUND = "#F0E442"  # true positive (or reference alone)
SEG_FALSE_ALARM = "#D55E00"  # false positive (predicted outside reference)
SEG_MISSED = "#56B4E9"  # false negative (reference missed by prediction)


@dataclass(frozen=True)
class Contour:
    """One binary or continuous ROI outline drawn over a 2-D slice.

    `smooth_sigma` (in source pixels) and `upsample` remove the voxel staircase on binary masks
    while keeping straight edges centred on the half-voxel boundary. Set `smooth_sigma=0.0` and
    `upsample=1` to trace raw pixel edges instead. Pass `halo` (for example `"#FFFFFF"` on a dark
    contour line) so the outline stays legible across every stop of an underlying heatmap.
    """

    mask: NDArray[np.float64]
    color: str
    linewidth: float = 1.4
    linestyle: str = "-"
    level: float = 0.5
    smooth_sigma: float = 0.6
    upsample: int = 4
    halo: str | None = None
    halo_width: float | None = None
    label: str | None = None

    def __post_init__(self) -> None:
        arr = np.asarray(self.mask, dtype=np.float64)
        require(arr.ndim == 2, f"Contour mask must be 2-D, got shape {arr.shape}")
        require(self.linewidth > 0.0, f"Contour linewidth must be positive, got {self.linewidth}")
        require(
            self.smooth_sigma >= 0.0,
            f"Contour smooth_sigma must be non-negative, got {self.smooth_sigma}",
        )
        require(self.upsample >= 1, f"Contour upsample must be at least 1, got {self.upsample}")
        object.__setattr__(self, "mask", arr)


def intensity_window(
    data: ArrayLike,
    *,
    low: float = 2.0,
    high: float = 98.5,
    positive_only: bool = True,
) -> tuple[float, float]:
    """Robust `(vmin, vmax)` grayscale window from percentiles of valid pixels.

    `positive_only=True` skips zero-valued air background so tissue contrast is not crushed by
    large empty borders around the imaged object.
    """
    require(
        0.0 <= low < high <= 100.0,
        f"percentiles must satisfy 0 <= low < high <= 100, got ({low}, {high})",
    )
    arr = np.asarray(data, dtype=np.float64)
    valid = np.isfinite(arr) & (arr > 0.0) if positive_only else np.isfinite(arr)
    sample = arr[valid]
    if sample.size < 2:
        finite = arr[np.isfinite(arr)]
        if finite.size == 0:
            return (0.0, 1.0)
        lo_val = float(finite.min())
        hi_val = float(finite.max())
        return (lo_val, max(hi_val, lo_val + 1e-6))
    lo_val, hi_val = (float(v) for v in np.percentile(sample, [low, high]))
    return (lo_val, max(hi_val, lo_val + 1e-6))


def crop_bounds(
    mask: ArrayLike,
    *,
    pad: int = 12,
    square: bool = False,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Tight `(xlim, ylim)` pixel bounds around non-zero pixels of a 2-D mask.

    Returned bounds include the half-pixel outer edges (`-0.5` / `+0.5`) so the cropped frame aligns
    with `imshow(..., origin="lower")`. Pass `square=True` to expand the shorter side around the
    mask centroid while keeping the crop inside the image array.
    """
    arr = np.asarray(mask)
    require(arr.ndim == 2, f"crop_bounds needs a 2-D mask, got shape {arr.shape}")
    require(pad >= 0, f"pad must be non-negative, got {pad}")
    rows, cols = np.nonzero(np.nan_to_num(arr, nan=0.0) > 0)
    height, width = arr.shape
    if rows.size == 0:
        return (-0.5, width - 0.5), (-0.5, height - 0.5)
    x0 = max(0, int(cols.min()) - pad)
    x1 = min(width - 1, int(cols.max()) + pad)
    y0 = max(0, int(rows.min()) - pad)
    y1 = min(height - 1, int(rows.max()) + pad)
    if square:
        cx = 0.5 * (x0 + x1)
        cy = 0.5 * (y0 + y1)
        half = 0.5 * max(x1 - x0, y1 - y0)
        x0 = max(0, round(cx - half))
        x1 = min(width - 1, round(cx + half))
        y0 = max(0, round(cy - half))
        y1 = min(height - 1, round(cy + half))
    return (x0 - 0.5, x1 + 0.5), (y0 - 0.5, y1 + 0.5)


def segmentation_overlay(
    reference: ArrayLike,
    prediction: ArrayLike | None = None,
    *,
    found: str = SEG_FOUND,
    false_alarm: str = SEG_FALSE_ALARM,
    missed: str = SEG_MISSED,
    alpha: float = 0.85,
) -> NDArray[np.float64]:
    """Build an `(H, W, 4)` RGBA overlay for binary segmentation display or error comparison.

    When `prediction` is `None`, all `reference` pixels are painted in `found` (useful for a
    reference column beside model columns). When `prediction` is supplied, pixels are partitioned
    into true positives (`found`), false positives (`false_alarm`) and false negatives (`missed`),
    with background left completely transparent so the grayscale underlay stays intact.
    """
    require(0.0 <= alpha <= 1.0, f"alpha must lie in [0, 1], got {alpha}")
    ref = np.asarray(reference) > 0
    require(ref.ndim == 2, f"reference mask must be 2-D, got shape {ref.shape}")
    rgba = np.zeros((*ref.shape, 4), dtype=np.float64)
    if prediction is None:
        rgba[ref] = (*to_rgb(found), alpha)
        return rgba
    pred = np.asarray(prediction) > 0
    require(
        pred.shape == ref.shape,
        f"prediction shape {pred.shape} does not match reference shape {ref.shape}",
    )
    tp = pred & ref
    fp = pred & ~ref
    fn = ref & ~pred
    for mask_layer, colour in ((tp, found), (fp, false_alarm), (fn, missed)):
        rgba[mask_layer] = (*to_rgb(colour), alpha)
    return rgba


def draw_contour(
    ax: Axes,
    contour: Contour,
    *,
    origin: Literal["lower", "upper"] = "lower",
    zorder: float = 4.0,
) -> QuadContourSet | None:
    """Draw one smooth ROI `Contour` aligned to `imshow`'s pixel coordinates."""
    field = np.nan_to_num(contour.mask, nan=0.0)
    if not (field.min() < contour.level < field.max()):
        return None
    if contour.smooth_sigma > 0.0:
        field = gaussian_filter(field, sigma=contour.smooth_sigma, mode="nearest")
    if contour.upsample > 1:
        field = np.asarray(zoom(field, contour.upsample, order=3, grid_mode=True, mode="nearest"))
    rows, cols = contour.mask.shape
    extent = (
        (-0.5, cols - 0.5, -0.5, rows - 0.5)
        if origin == "lower"
        else (-0.5, cols - 0.5, rows - 0.5, -0.5)
    )
    drawn = ax.contour(
        field,
        levels=[contour.level],
        colors=[contour.color],
        linewidths=contour.linewidth,
        linestyles=contour.linestyle,
        extent=extent,
        origin=origin,
        zorder=zorder,
    )
    if contour.halo is not None:
        outer = contour.halo_width if contour.halo_width is not None else contour.linewidth + 2.2
        drawn.set_path_effects(
            [
                patheffects.Stroke(linewidth=outer, foreground=contour.halo),
                patheffects.Normal(),
            ]
        )
    mark(drawn, "backdrop")
    return drawn


def _draw_scale_bar(
    ax: Axes,
    length_px: float,
    text: str,
    *,
    ink: str,
    backdrop: str,
    fontsize: float,
) -> None:
    """Draw a minimal physical scale bar in the lower-right corner of an image panel."""
    require(length_px > 0.0, f"scale bar length must be positive, got {length_px}")
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    x_span = abs(x1 - x0)
    y_span = abs(y1 - y0)
    x_dir = 1.0 if x1 >= x0 else -1.0
    y_dir = 1.0 if y1 >= y0 else -1.0
    pad_x = 0.05 * x_span
    pad_y = 0.06 * y_span
    bar_right = x1 - x_dir * pad_x
    bar_left = bar_right - x_dir * length_px
    bar_y = y0 + y_dir * pad_y
    halo = [patheffects.withStroke(linewidth=2.6, foreground=backdrop)]
    bar = ax.plot(
        [bar_left, bar_right],
        [bar_y, bar_y],
        color=ink,
        linewidth=2.4,
        solid_capstyle="butt",
        zorder=6,
        path_effects=halo,
    )[0]
    mark(bar, "backdrop")
    lbl = ax.text(
        0.5 * (bar_left + bar_right),
        bar_y + y_dir * 0.025 * y_span,
        typeset(text),
        color=ink,
        fontsize=fontsize,
        fontweight="bold",
        ha="center",
        va="bottom",
        zorder=6,
        path_effects=halo,
    )
    mark(lbl, "anchored")


def slice_panel(
    ax: Axes,
    underlay: ArrayLike,
    *,
    overlay: ArrayLike | None = None,
    overlay_mask: ArrayLike | None = None,
    rgba_overlay: ArrayLike | None = None,
    window: tuple[float, float] | None = None,
    cmap: str | Colormap = "RdBu_r",
    vmin: float | None = None,
    vmax: float | None = None,
    norm: Normalize | None = None,
    alpha: float = 0.84,
    aspect: float = 1.0,
    origin: Literal["lower", "upper"] = "lower",
    underlay_interpolation: str = "bilinear",
    overlay_interpolation: str = "nearest",
    contours: Sequence[Contour] = (),
    xlim: tuple[float, float] | None = None,
    ylim: tuple[float, float] | None = None,
    title: str = "",
    label: str = "",
    coord_label: str = "",
    orient: tuple[str, str] | None = None,
    scale_bar: tuple[float, str] | None = None,
    dark: bool | None = None,
    title_size: float = 12.5,
    label_size: float = 10.0,
) -> AxesImage:
    """Render a 2-D grayscale slice with optional quantitative heatmap, error map and contours.

    Returns the continuous `overlay` image when one is drawn (ready for `color_scale`), or the
    underlay image otherwise.

    `label` sits cleanly below the frame (zero occlusion of anatomy). `coord_label` places a
    compact dark-backed caption at the bottom inside the frame for tight multi-row contact sheets.
    `orient` places quiet left/right orientation markers (for example `("L", "R")` or `("P", "A")`)
    in the upper corners with a halo matching the plate background.
    """
    base = np.asarray(underlay, dtype=np.float64)
    require(base.ndim == 2, f"underlay must be 2-D, got shape {base.shape}")
    require(0.0 <= alpha <= 1.0, f"alpha must lie in [0, 1], got {alpha}")
    require(aspect > 0.0, f"aspect must be positive, got {aspect}")
    require(
        origin in ("lower", "upper"),
        f"origin must be 'lower' or 'upper', got {origin!r}",
    )

    figure = ax.get_figure(root=True)
    on_dark = (
        is_dark_color(figure.get_facecolor()) if dark is None and figure is not None else bool(dark)
    )
    frame_bg = DARK_CANVAS if on_dark else "#000000"
    title_ink = DARK_INK if on_dark else INK
    muted_ink = DARK_MUTED_INK if on_dark else MUTED_INK

    ax.set_facecolor(frame_bg)
    lo, hi = intensity_window(base) if window is None else window
    im_base = ax.imshow(
        base,
        cmap="gray",
        vmin=lo,
        vmax=hi,
        origin=origin,
        aspect=aspect,
        interpolation=underlay_interpolation,
        zorder=1,
    )
    mark(im_base, "backdrop")

    mappable: AxesImage = im_base
    if overlay is not None:
        ov = np.asarray(overlay, dtype=np.float64)
        require(
            ov.shape == base.shape,
            f"overlay shape {ov.shape} does not match underlay shape {base.shape}",
        )
        if overlay_mask is not None:
            mask_arr = np.asarray(overlay_mask) > 0
            require(
                mask_arr.shape == base.shape,
                f"overlay_mask shape {mask_arr.shape} does not match underlay shape {base.shape}",
            )
            ov = np.where(mask_arr, ov, np.nan)
        masked_ov = np.ma.masked_invalid(ov)
        if norm is not None:
            mappable = ax.imshow(
                masked_ov,
                cmap=cmap,
                norm=norm,
                alpha=alpha,
                origin=origin,
                aspect=aspect,
                interpolation=overlay_interpolation,
                zorder=2,
            )
        else:
            mappable = ax.imshow(
                masked_ov,
                cmap=cmap,
                vmin=vmin,
                vmax=vmax,
                alpha=alpha,
                origin=origin,
                aspect=aspect,
                interpolation=overlay_interpolation,
                zorder=2,
            )
        mark(mappable, "backdrop")

    if rgba_overlay is not None:
        rgba = np.asarray(rgba_overlay, dtype=np.float64)
        require(
            rgba.ndim == 3 and rgba.shape[:2] == base.shape and rgba.shape[2] == 4,
            f"rgba_overlay must have shape (*underlay.shape, 4), got {rgba.shape}",
        )
        im_rgba = ax.imshow(
            rgba,
            origin=origin,
            aspect=aspect,
            interpolation="nearest",
            zorder=3,
        )
        mark(im_rgba, "backdrop")

    for contour in contours:
        require(
            contour.mask.shape == base.shape,
            f"contour shape {contour.mask.shape} does not match underlay shape {base.shape}",
        )
        draw_contour(ax, contour, origin=origin, zorder=4.0)

    if xlim is not None:
        ax.set_xlim(xlim[0], xlim[1])
    if ylim is not None:
        ax.set_ylim(ylim[0], ylim[1])
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

    if title:
        ax.set_title(
            typeset(title),
            color=title_ink,
            fontsize=title_size,
            fontweight="bold",
            pad=6.0,
        )

    if orient is not None:
        left_tag, right_tag = orient
        halo = [patheffects.withStroke(linewidth=2.6, foreground=frame_bg)]
        for x_pos, ha, tag in ((0.03, "left", left_tag), (0.97, "right", right_tag)):
            if not tag:
                continue
            txt = ax.text(
                x_pos,
                0.96,
                tag,
                transform=ax.transAxes,
                color=ORIENT_ACCENT,
                fontsize=max(label_size, 9.5),
                fontweight="bold",
                va="top",
                ha=ha,
                zorder=6,
                path_effects=halo,
            )
            mark(txt, "anchored")

    if coord_label:
        badge = ax.text(
            0.50,
            0.03,
            typeset(coord_label),
            transform=ax.transAxes,
            color=DARK_INK,
            fontsize=label_size,
            va="bottom",
            ha="center",
            zorder=6,
            bbox={"facecolor": frame_bg, "alpha": 0.78, "edgecolor": "none", "pad": 2.0},
        )
        mark(badge, "anchored")

    if label:
        sub = ax.text(
            0.50,
            -0.025,
            typeset(label),
            transform=ax.transAxes,
            color=muted_ink,
            fontsize=label_size,
            va="top",
            ha="center",
            zorder=6,
        )
        mark(sub, "anchored")

    if scale_bar is not None:
        bar_px, bar_label = scale_bar
        _draw_scale_bar(
            ax,
            bar_px,
            bar_label,
            ink=DARK_INK,
            backdrop=frame_bg,
            fontsize=max(label_size - 0.8, 8.5),
        )

    return mappable
