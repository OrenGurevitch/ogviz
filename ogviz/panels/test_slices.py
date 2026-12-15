"""Tests for 2-D structural slice panels, smooth contours, segmentation overlays and dark plates."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.colors import TwoSlopeNorm

import ogviz as og

pytestmark = pytest.mark.usefixtures("pinned_font")


def _toy_slice(size: int = 64) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    yy, xx = np.mgrid[0:size, 0:size]
    cy, cx = size / 2.0, size / 2.0
    r2 = ((xx - cx) / (0.36 * size)) ** 2 + ((yy - cy) / (0.42 * size)) ** 2
    mask = r2 <= 1.0
    underlay = np.where(mask, 0.55 + 0.25 * np.exp(-2.5 * r2), 0.0)
    overlay = np.where(mask, 40.0 * (yy - cy) / (0.4 * size), np.nan)
    roi = ((xx - cx) ** 2 + (yy - (cy + 8.0)) ** 2) <= (0.12 * size) ** 2
    return underlay, overlay, roi


def test_intensity_window_ignores_zero_background_and_validates_bounds() -> None:
    arr = np.zeros((40, 40), dtype=float)
    arr[10:30, 10:30] = np.linspace(100.0, 200.0, 400).reshape(20, 20)
    lo, hi = og.intensity_window(arr, low=5.0, high=95.0)
    assert 100.0 <= lo < hi <= 200.0
    with pytest.raises(AssertionError, match="percentiles"):
        og.intensity_window(arr, low=90.0, high=10.0)


def test_crop_bounds_pads_and_squares_inside_frame() -> None:
    mask = np.zeros((80, 100), dtype=bool)
    mask[30:40, 40:60] = True
    xlim, ylim = og.crop_bounds(mask, pad=5, square=False)
    assert xlim == (34.5, 64.5)
    assert ylim == (24.5, 44.5)

    s_xlim, s_ylim = og.crop_bounds(mask, pad=5, square=True)
    assert abs((s_xlim[1] - s_xlim[0]) - (s_ylim[1] - s_ylim[0])) <= 1.0


def test_segmentation_overlay_partitions_tp_fp_fn_and_keeps_background_transparent() -> None:
    ref = np.zeros((10, 10), dtype=bool)
    pred = np.zeros((10, 10), dtype=bool)
    ref[2:6, 2:6] = True
    pred[4:8, 2:6] = True

    rgba = og.segmentation_overlay(ref, pred, alpha=0.8)
    assert rgba.shape == (10, 10, 4)
    # Background transparent
    assert rgba[0, 0, 3] == 0.0
    # TP, FP, FN opaque at alpha=0.8 and distinct RGB
    tp_rgb = rgba[4, 3, :3]
    fn_rgb = rgba[2, 3, :3]
    fp_rgb = rgba[7, 3, :3]
    assert rgba[4, 3, 3] == pytest.approx(0.8)
    assert not np.allclose(tp_rgb, fn_rgb)
    assert not np.allclose(tp_rgb, fp_rgb)
    assert not np.allclose(fp_rgb, fn_rgb)

    # Reference-only mode paints reference in found colour
    ref_only = og.segmentation_overlay(ref, alpha=0.75)
    assert np.allclose(ref_only[2, 3, :3], tp_rgb)
    assert ref_only[7, 3, 3] == 0.0


def test_slice_panel_and_horizontal_color_scale_pass_full_gate_on_dark_plate(tmp_path) -> None:
    underlay, overlay, roi = _toy_slice(80)
    with og.dark_style():
        fig = plt.figure(figsize=(10.5, 4.8), facecolor=og.DARK_CANVAS)
        grid = fig.add_gridspec(1, 3, left=0.04, right=0.96, top=0.78, bottom=0.26, wspace=0.08)
        im = None
        for idx, ttl in enumerate(("Structural underlay", "Baseline map", "Proposed map")):
            ax = fig.add_subplot(grid[0, idx])
            im = og.slice_panel(
                ax,
                underlay,
                overlay=None if idx == 0 else overlay,
                overlay_mask=underlay > 0,
                cmap="RdBu_r",
                vmin=-45.0,
                vmax=45.0,
                contours=[
                    og.Contour(roi, "#F4C430", linewidth=1.4, halo=og.DARK_CANVAS),
                ],
                title=ttl,
                label="z = -2 mm" if idx == 0 else "ROI mean: +18.4",
                orient=("L", "R") if idx == 0 else None,
                scale_bar=(16.0, "20 mm") if idx == 0 else None,
            )
        assert im is not None
        cax = fig.add_axes((0.30, 0.11, 0.40, 0.032))
        cb = og.color_scale(
            None,
            im,
            cax=cax,
            orientation="horizontal",
            label="Quantitative field shift (ppb)",
            ticks=[-40, -20, 0, 20, 40],
            value_format="{:+.0f}",
        )
        og.titled(
            fig,
            "Synthetic dark-plate slice comparison",
            subtitle="Grayscale structural underlay with masked diverging quantitative overlay",
            size=17.0,
            subtitle_size=11.5,
        )
        # Verify true Unicode minus and unsigned zero on horizontal colorbar
        fig.canvas.draw()
        tick_texts = [t.get_text() for t in cb.ax.get_xticklabels()]
        assert tick_texts == ["\u221240", "\u221220", "0", "+20", "+40"]
        assert og.audit(fig) == []
        paths = og.save(fig, tmp_path, "dark_slices", formats=("png",))
        assert paths[0].exists()


def test_slice_panel_with_norm_and_segmentation_overlay_passes_gate(tmp_path) -> None:
    underlay, overlay, roi = _toy_slice(64)
    pred = np.roll(roi, shift=2, axis=1)
    rgba = og.segmentation_overlay(roi, pred)

    with og.dark_style():
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 4.4), facecolor=og.DARK_CANVAS)
        fig.subplots_adjust(left=0.05, right=0.84, top=0.80, bottom=0.14, wspace=0.10)
        im = og.slice_panel(
            ax1,
            underlay,
            overlay=overlay,
            overlay_mask=underlay > 0,
            norm=TwoSlopeNorm(vmin=-45.0, vcenter=0.0, vmax=45.0),
            title="Diverging norm",
            coord_label="Mid-plane slice",
        )
        og.slice_panel(
            ax2,
            underlay,
            rgba_overlay=rgba,
            title="Segmentation error map",
            label="Dice 0.84",
        )
        cax = fig.add_axes((0.86, 0.18, 0.022, 0.58))
        og.color_scale(None, im, cax=cax, label="Shift", ticks=[-40, 0, 40], value_format="{:+.0f}")
        og.titled(fig, "Norm and segmentation overlay", size=16.0)
        assert og.audit(fig) == []
        og.save(fig, tmp_path, "seg_and_norm", formats=("png",))


def test_slice_validation_rejects_mismatched_shapes() -> None:
    underlay, overlay, _roi = _toy_slice(32)
    fig, ax = plt.subplots()
    with pytest.raises(AssertionError, match="overlay shape"):
        og.slice_panel(ax, underlay, overlay=overlay[:16, :16])
    with pytest.raises(AssertionError, match="2-D"):
        og.Contour(np.zeros((4, 4, 4)), "#FFFFFF")
    plt.close(fig)
