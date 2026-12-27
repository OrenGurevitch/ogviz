"""Perceptual and accessibility QC checks: colormaps, APCA contrast, greyscale, and JSON CLI."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from ogviz.color import apca_contrast, luminance
from ogviz.qc.__main__ import main as qc_main
from ogviz.qc.color import (
    low_text_contrast,
    non_perceptual_colormap,
    series_confusable_in_greyscale,
)
from ogviz.theme import DARK_CANVAS, DARK_INK, INK, MUTED_INK, WARM_CANVAS, dark_style

pytestmark = pytest.mark.usefixtures("pinned_font")


def test_apca_contrast_and_luminance_behave_psychophysically() -> None:
    assert apca_contrast(INK, WARM_CANVAS) > 95.0
    assert apca_contrast(MUTED_INK, WARM_CANVAS) > 75.0
    assert apca_contrast(DARK_INK, DARK_CANVAS) < -90.0
    assert abs(apca_contrast("#F0E442", "#FFFFFF")) < 25.0
    assert luminance("#FFFFFF") == pytest.approx(1.0)
    assert luminance("#000000") == pytest.approx(0.0)


def test_non_perceptual_colormap_flags_rainbow_and_passes_uniform_maps() -> None:
    data = np.linspace(0.0, 1.0, 16).reshape(4, 4)

    bad, ax_bad = plt.subplots(figsize=(5.0, 4.0))
    ax_bad.imshow(data, cmap="jet")
    complaints = non_perceptual_colormap(bad)
    assert complaints and "'jet'" in complaints[0], complaints
    plt.close(bad)

    good, ax_good = plt.subplots(figsize=(5.0, 4.0))
    ax_good.imshow(data, cmap="viridis")
    ax_good.scatter([0, 1], [0, 1], color="#2E7CE0")  # fixed colour: no scalar array
    assert non_perceptual_colormap(good) == []
    plt.close(good)


def test_low_text_contrast_flags_faint_labels_and_passes_house_palettes() -> None:
    bad, ax_bad = plt.subplots(figsize=(5.0, 4.0))
    ax_bad.plot([0.0, 1.0], [0.0, 1.0])
    ax_bad.text(0.5, 0.5, "invisible yellow", color="#F0E442")
    bad.canvas.draw()
    found = low_text_contrast(bad)
    assert any("invisible yellow" in msg for msg in found), found
    plt.close(bad)

    good, ax_good = plt.subplots(figsize=(5.0, 4.0))
    ax_good.plot([0.0, 1.0], [0.0, 1.0])
    ax_good.text(0.5, 0.5, "readable ink", color=MUTED_INK)
    good.canvas.draw()
    assert low_text_contrast(good) == []
    plt.close(good)

    with dark_style():
        dark_fig, ax_dark = plt.subplots(figsize=(5.0, 4.0))
        ax_dark.plot([0.0, 1.0], [0.0, 1.0])
        ax_dark.text(0.5, 0.5, "light ink on dark", color=DARK_INK)
        dark_fig.canvas.draw()
        assert low_text_contrast(dark_fig) == []
        plt.close(dark_fig)


def test_series_confusable_in_greyscale_flags_isoluminant_solid_lines() -> None:
    # Red and blue tuned to nearly identical Rec.709 luminance (~0.21) with identical style.
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [0.2, 0.8], color="#C83E3B", label="Series A")
    ax.plot([0.0, 1.0], [0.8, 0.2], color="#2E7CE0", label="Series B")
    ax.legend()
    fig.canvas.draw()
    assert abs(luminance("#C83E3B") - luminance("#2E7CE0")) < 0.08, "premise: isoluminant"
    found = series_confusable_in_greyscale(fig)
    assert found and "greyscale" in found[0], found
    plt.close(fig)

    # Distinct linestyle separates them in greyscale.
    fig2, ax2 = plt.subplots(figsize=(6.0, 4.0))
    ax2.plot([0.0, 1.0], [0.2, 0.8], color="#C83E3B", ls="-", label="Series A")
    ax2.plot([0.0, 1.0], [0.8, 0.2], color="#2E7CE0", ls="--", label="Series B")
    ax2.legend()
    fig2.canvas.draw()
    assert series_confusable_in_greyscale(fig2) == []
    plt.close(fig2)


def test_cli_json_flag_emits_structured_report(tmp_path, capsys) -> None:
    script = tmp_path / "make_fig.py"
    script.write_text(
        "import matplotlib.pyplot as plt\n"
        "import numpy as np\n"
        "fig, ax = plt.subplots(figsize=(5, 4))\n"
        "ax.imshow(np.eye(4), cmap='jet')\n"
    )
    status = qc_main([str(script), "--json"])
    assert status == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["total_complaints"] >= 1
    assert "non_perceptual_colormap" in payload["figures"][0]["checks"]


def test_shared_colorbar_scale_mismatch_catches_norm_and_cmap_drift() -> None:
    from ogviz import assert_clean
    from ogviz.qc import CHECKS, shared_colorbar_scale_mismatch

    assert shared_colorbar_scale_mismatch in CHECKS

    # Two sibling panels under one colorbar with mismatched vmin/vmax are refused.
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.0, 4.0))
    im1 = ax1.imshow(np.linspace(0.0, 1.0, 16).reshape(4, 4), cmap="viridis", vmin=0.0, vmax=1.0)
    im2 = ax2.imshow(np.linspace(0.0, 3.0, 16).reshape(4, 4), cmap="viridis", vmin=0.0, vmax=3.0)
    fig.colorbar(im1, ax=[ax1, ax2])
    hits = shared_colorbar_scale_mismatch(fig)
    assert hits and "[0, 3]" in hits[0] and "[0, 1]" in hits[0], hits
    with pytest.raises(AssertionError, match="shared_colorbar_scale_mismatch"):
        assert_clean(fig)

    im2.set_clim(0.0, 1.0)
    assert shared_colorbar_scale_mismatch(fig) == []
    plt.close(fig)

    # Grayscale anatomical underlays with distinct windows under a coloured overlay stay quiet.
    fig_mri, (m1, m2) = plt.subplots(1, 2, figsize=(8.0, 4.0))
    m1.imshow(np.linspace(0.0, 100.0, 16).reshape(4, 4), cmap="gray", vmin=0.0, vmax=100.0)
    ov1 = m1.imshow(
        np.linspace(-40.0, 40.0, 16).reshape(4, 4), cmap="RdBu_r", vmin=-40.0, vmax=40.0
    )
    m2.imshow(np.linspace(0.0, 500.0, 16).reshape(4, 4), cmap="gray", vmin=0.0, vmax=500.0)
    ov2 = m2.imshow(
        np.linspace(-40.0, 40.0, 16).reshape(4, 4), cmap="RdBu_r", vmin=-40.0, vmax=40.0
    )
    fig_mri.colorbar(ov1, ax=[m1, m2])
    assert shared_colorbar_scale_mismatch(fig_mri) == []
    ov2.set_clim(-10.0, 10.0)
    assert shared_colorbar_scale_mismatch(fig_mri), "mismatched quantitative overlay must be caught"
    plt.close(fig_mri)

    # A second panel using a different non-grayscale colormap under one sole colorbar is caught.
    fig_cm, (c1, c2) = plt.subplots(1, 2, figsize=(8.0, 4.0))
    i1 = c1.imshow(np.eye(4), cmap="viridis", vmin=0.0, vmax=1.0)
    c2.imshow(np.eye(4), cmap="plasma", vmin=0.0, vmax=1.0)
    fig_cm.colorbar(i1, ax=[c1, c2])
    hits_cm = shared_colorbar_scale_mismatch(fig_cm)
    assert hits_cm and "'plasma'" in hits_cm[0] and "'viridis'" in hits_cm[0], hits_cm
    plt.close(fig_cm)

    # Dedicated colorbars per panel allow independent scales.
    fig_sep, (s1, s2) = plt.subplots(1, 2, figsize=(8.0, 4.0))
    a1 = s1.imshow(np.eye(4), cmap="viridis", vmin=0.0, vmax=1.0)
    a2 = s2.imshow(np.eye(4) * 5.0, cmap="viridis", vmin=0.0, vmax=5.0)
    fig_sep.colorbar(a1, ax=s1)
    fig_sep.colorbar(a2, ax=s2)
    assert shared_colorbar_scale_mismatch(fig_sep) == []
    plt.close(fig_sep)
