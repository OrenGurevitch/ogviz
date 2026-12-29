"""Regression gates for significance stars: overhang, spacing, and proportional sizing."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from ogviz import (
    Series,
    bar_panel,
    bracket_stack,
    spaced_stars,
    stars,
    use_house_style,
)
from ogviz.qc.significance import (
    star_overhangs_bracket,
    undersized_stars,
    unspaced_stars,
)

pytestmark = pytest.mark.usefixtures("pinned_font")


def test_star_overhangs_bracket_catches_narrow_span_and_clears_wide_span() -> None:
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.set_xlim(-0.5, 5.5)
    ax.set_ylim(0.0, 1.3)
    # 0.25 data units on a 6-unit axis is ~15 pt wide; spaced '***' at 20 pt is > 40 pt wide.
    bracket_stack(ax, [(0.0, 0.25, 0.0001)], start=0.9, span=1.0)
    fig.canvas.draw()
    found = star_overhangs_bracket(fig)
    assert found and "wide on a" in found[0], found
    plt.close(fig)

    fig2, ax2 = plt.subplots(figsize=(6.0, 4.0))
    ax2.set_xlim(-0.5, 2.5)
    ax2.set_ylim(0.0, 1.3)
    bracket_stack(ax2, [(0.0, 1.0, 0.0001)], start=0.9, span=1.0)
    fig2.canvas.draw()
    assert star_overhangs_bracket(fig2) == []
    plt.close(fig2)


def test_unspaced_stars_catches_raw_asterisks_and_accepts_spaced_stars() -> None:
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.set_xlim(-0.5, 2.5)
    ax.set_ylim(0.0, 1.3)
    bracket_stack(ax, [(0.0, 1.0, 0.0001)], start=0.9, span=1.0, label_for=stars)
    fig.canvas.draw()
    found = unspaced_stars(fig)
    assert found and "unspaced asterisks" in found[0], found
    plt.close(fig)

    fig2, ax2 = plt.subplots(figsize=(6.0, 4.0))
    ax2.set_xlim(-0.5, 2.5)
    ax2.set_ylim(0.0, 1.3)
    bracket_stack(ax2, [(0.0, 1.0, 0.0001)], start=0.9, span=1.0, label_for=spaced_stars)
    fig2.canvas.draw()
    assert unspaced_stars(fig2) == []
    plt.close(fig2)


def test_undersized_stars_catches_shrunk_stars_and_allows_scaled_figures_and_ns() -> None:
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    bar_panel(ax, [Series("s", [0.4, 0.7], "#2E7CE0")], ["A", "B"])
    ax.set_ylim(0.0, 1.2)
    bracket_stack(ax, [(0.0, 1.0, 0.0001)], start=0.9, span=1.0, fontsize=11.0)
    fig.canvas.draw()
    found = undersized_stars(fig)
    assert found and "11 pt" in found[0], found
    plt.close(fig)

    # Native STAR_SIZE and "n.s." word labels pass cleanly.
    fig2, ax2 = plt.subplots(figsize=(6.5, 4.5))
    bar_panel(ax2, [Series("s", [0.4, 0.7], "#2E7CE0")], ["A", "B"])
    ax2.set_ylim(0.0, 1.35)
    bracket_stack(ax2, [(0.0, 1.0, 0.4), (0.0, 1.0, 0.0001)], start=0.85, span=1.0)
    fig2.canvas.draw()
    assert undersized_stars(fig2) == []
    plt.close(fig2)

    # Uniformly scaled paper figures keep proportional stars and pass.
    use_house_style(scale="paper")
    fig3, ax3 = plt.subplots(figsize=(5.5, 3.5))
    ax3.set_xlim(-0.5, 2.5)
    ax3.set_ylim(0.0, 1.3)
    bracket_stack(ax3, [(0.0, 1.0, 0.0001)], start=0.9, span=1.0, fontsize=10.0)
    fig3.canvas.draw()
    assert undersized_stars(fig3) == []
    plt.close(fig3)


def test_undersized_stars_catches_unspaced_stars_too() -> None:
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    bar_panel(ax, [Series("s", [0.4, 0.7], "#2E7CE0")], ["A", "B"])
    ax.set_ylim(0.0, 1.2)
    bracket_stack(ax, [(0.0, 1.0, 0.0001)], start=0.9, span=1.0, fontsize=10.0, spaced=False)
    fig.canvas.draw()
    found = undersized_stars(fig)
    assert found and "10 pt" in found[0], found
    plt.close(fig)


def test_significance_gaps_catches_star_closer_to_upper_bracket_than_own() -> None:
    from ogviz.qc.significance import significance_gaps

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    ax.set_xlim(-0.5, 3.5)
    ax.set_ylim(0.0, 128.0)
    for (x0, x1), y_bar, text in (((1, 3), 101.0, "**"), ((0, 3), 108.5, "***")):
        ax.plot([x0, x0, x1, x1], [y_bar - 2.0, y_bar, y_bar, y_bar - 2.0], color="#333333", lw=1.2)
        ax.text((x0 + x1) / 2, y_bar + 1.8, text, ha="center", va="bottom", fontsize=11.0)
    fig.canvas.draw()
    found = significance_gaps(fig)
    assert any("closer to the bracket above" in msg for msg in found), found
    plt.close(fig)

    # `bracket_stack` anchors by glyph ink so every star sits far closer to its own line.
    fig2, ax2 = plt.subplots(figsize=(6.0, 5.0))
    ax2.set_xlim(-0.5, 3.5)
    ax2.set_ylim(0.0, 128.0)
    bracket_stack(ax2, [(1, 3, 0.004), (0, 3, 0.0004)], start=101.0, span=100.0)
    fig2.canvas.draw()
    assert significance_gaps(fig2) == []
    plt.close(fig2)
