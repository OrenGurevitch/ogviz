"""Tests for raincloud_panel, nested Band ribbons, estimation_panel, group_brackets,
callout_arrow, inline highlighted headers, venue presets, and SVG accessibility metadata."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.colors import same_color

from ogviz import (
    SERIES,
    VENUES,
    Band,
    Raincloud,
    Series,
    assert_clean,
    band_panel,
    bar_panel,
    callout_arrow,
    estimation_panel,
    finish,
    group_brackets,
    raincloud_panel,
    render_svg,
    save,
    settle,
    settle_header,
    titled,
    venue,
    venue_style,
)

pytestmark = pytest.mark.usefixtures("pinned_font")


@pytest.mark.parametrize("orientation", ["horizontal", "vertical"])
def test_raincloud_panel_draws_clean_clouds_intervals_and_points(orientation: str) -> None:
    rng = np.random.default_rng(42)
    groups = [
        Raincloud("Control", rng.normal(10.0, 1.5, 45), SERIES[0]),
        Raincloud("Treated", rng.normal(12.4, 1.8, 45), SERIES[1]),
        Raincloud("Combined", rng.normal(14.1, 1.2, 45), SERIES[2]),
    ]
    fig, ax = plt.subplots(figsize=(8.0, 5.2))
    raincloud_panel(ax, groups, orientation=orientation)
    if orientation == "horizontal":
        ax.set_xlabel("Response score")
        ax.set_ylabel("Arm")
    else:
        ax.set_ylabel("Response score")
        ax.set_xlabel("Arm")
    fig.subplots_adjust(left=0.20, bottom=0.18, right=0.96, top=0.92)
    assert_clean(fig)
    plt.close(fig)


def test_band_panel_draws_nested_inner_uncertainty_ribbon() -> None:
    x = np.linspace(0.0, 10.0, 50)
    y = np.sin(x / 3.0)
    band = Band(
        "Model A",
        x,
        y,
        y - 0.4,
        y + 0.4,
        SERIES[0],
        inner=(y - 0.15, y + 0.15),
    )
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    band_panel(ax, [band])
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Signal")
    fig.subplots_adjust(left=0.16, bottom=0.18, right=0.95, top=0.90)
    # Outer + inner fill_between collections both present.
    assert len(ax.collections) == 2
    assert_clean(fig)
    plt.close(fig)


@pytest.mark.parametrize("paired", [False, True])
def test_estimation_panel_renders_raw_and_bootstrap_effect_cleanly(paired: bool) -> None:
    rng = np.random.default_rng(7)
    ctrl = rng.normal(50.0, 6.0, 32)
    trt = ctrl + rng.normal(7.5, 3.0, 32) if paired else rng.normal(57.5, 6.0, 32)
    fig, (ax_raw, ax_eff) = plt.subplots(
        1, 2, figsize=(9.5, 4.8), gridspec_kw={"width_ratios": [1.3, 1.0]}
    )
    res = estimation_panel(
        ax_raw,
        ax_eff,
        ctrl,
        trt,
        paired=paired,
        ylabel="Score (units)",
        seed=7,
    )
    assert res.ci_low < res.difference < res.ci_high
    assert res.difference > 3.0
    fig.subplots_adjust(left=0.12, right=0.96, bottom=0.22, top=0.90, wspace=0.45)
    settle(fig)
    assert_clean(fig)
    plt.close(fig)


def test_group_brackets_draws_white_background_brackets_clear_of_two_line_ticks() -> None:
    fig, ax = plt.subplots(figsize=(8.0, 5.2))
    positions = [0.0, 1.0, 2.5, 3.5]
    bar_panel(
        ax,
        [Series("Score", [0.82, 0.77, 0.69, 0.64], SERIES[0])],
        ["Model\nAlpha", "Model\nBeta", "Base\nOne", "Base\nTwo"],
        positions=positions,
    )
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("Accuracy")
    ax.set_xlabel("Method", labelpad=38)
    fig.subplots_adjust(left=0.14, bottom=0.30, right=0.96, top=0.92)
    spans = group_brackets(
        ax,
        ["ours", "ours", "base", "base"],
        positions,
        names={"ours": "Proposed", "base": "Baselines"},
    )
    assert [name for name, _l, _r in spans] == ["ours", "base"]
    assert_clean(fig)
    plt.close(fig)


def test_callout_arrow_places_curved_annotation_cleanly() -> None:
    fig, ax = plt.subplots(figsize=(7.0, 4.5))
    x = np.linspace(0.0, 10.0, 40)
    y = np.exp(-((x - 4.0) ** 2) / 3.0)
    ax.plot(x, y, color=SERIES[0], lw=2.2)
    ax.set_ylim(0.0, 1.35)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Amplitude")
    note = callout_arrow(ax, (4.0, 1.0), (6.5, 1.12), "Peak response")
    assert note.get_text() == "Peak response"
    fig.subplots_adjust(left=0.15, bottom=0.18, right=0.96, top=0.92)
    settle(fig)
    assert_clean(fig)
    plt.close(fig)


@pytest.mark.parametrize("align", ["center", "left"])
def test_inline_highlighted_header_passes_gate_and_reanchors(align: str) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    ax.plot([0.0, 1.0], [0.2, 0.8], color=SERIES[0])
    ax.plot([0.0, 1.0], [0.7, 0.3], color=SERIES[1])
    ax.set_xlabel("Step")
    ax.set_ylabel("Score")
    finish(
        fig,
        "Model performance across steps",
        subtitle="Comparing <Proposed> against <Baseline> (n = 40)",
        highlights={"Proposed": SERIES[0], "Baseline": SERIES[1]},
        align=align,  # type: ignore[arg-type]
    )
    settle_header(fig)
    styled = {t.get_text(): t for t in fig.texts}
    assert same_color(styled["Proposed"].get_color(), SERIES[0])
    assert same_color(styled["Baseline"].get_color(), SERIES[1])
    assert styled["Proposed"].get_fontweight() == "bold"
    assert_clean(fig)
    plt.close(fig)


def test_venue_presets_gate_print_legibility_and_svg_accessibility(tmp_path) -> None:
    assert "nature_double" in VENUES
    v = venue("word")
    assert v.width_in == 6.5 and v.min_pt == 9.0

    # A 14-inch figure with 12 pt text shrinks to 5.6 pt at 6.5 in -> refused for 'word' (9 pt).
    big, ax_big = plt.subplots(figsize=(14.0, 6.0))
    ax_big.plot([0.0, 1.0], [0.0, 1.0])
    ax_big.set_xlabel("X")
    ax_big.set_ylabel("Y")
    ax_big.text(0.5, 0.5, "small note", fontsize=12.0)
    with pytest.raises(AssertionError, match="type_too_small"):
        save(big, tmp_path, "too_small", venue="word", formats=("svg",))
    plt.close(big)

    # Authored at 1:1 with venue_style('word') passes cleanly and embeds SVG <title> + <desc>.
    with venue_style("word") as chosen:
        fig, ax = plt.subplots(figsize=chosen.figsize())
        ax.plot([0.0, 1.0], [0.0, 1.0])
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Signal (mV)")
        titled(
            fig, "Grounded title", subtitle="measured at 1:1 width", size=14.0, subtitle_size=11.0
        )
        fig.subplots_adjust(left=0.18, bottom=0.18, top=0.80, right=0.95)
        svg = render_svg(fig, venue="word")
        assert "<title>Grounded title</title>" in svg
        assert "<desc>" in svg and "Signal (mV) vs Time (s)" in svg
        plt.close(fig)


def test_extended_journal_presets_and_venue_hairline_gate(tmp_path) -> None:
    expected = (
        "cell_single",
        "cell_double",
        "science_2col",
        "science_3col",
        "pnas_single",
        "pnas_double",
        "elife",
        "plos_single",
        "plos_double",
        "nih_r01",
        "biorxiv",
    )
    for name in expected:
        v = venue(name)
        assert v.width_in > 0 and v.min_pt >= 5.0 and v.min_stroke_pt >= 0.25

    with venue_style("cell_single") as chosen:
        fig, ax = plt.subplots(figsize=chosen.figsize())
        ax.plot([0.0, 1.0], [0.0, 1.0], lw=0.12)
        ax.set_xlabel("X")
        ax.set_ylabel("Y")
        fig.subplots_adjust(left=0.22, bottom=0.24, top=0.92, right=0.95)
        with pytest.raises(AssertionError, match="hairline_stroke"):
            save(fig, tmp_path, "hairline", venue="cell_single", formats=("svg",))
        plt.close(fig)
