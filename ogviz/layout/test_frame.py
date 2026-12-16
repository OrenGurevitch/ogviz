"""The furniture: rules, baselines, the legend pill, the colour scale.

None of it carries a value of its own, and all of it decides how hard the marks have to work.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from ogviz.layout.frame import (
    baseline,
    color_scale,
    hairline_grid,
    is_color_scale,
    label_rows,
    legend_pill,
    pill_frame,
    zero_baseline,
)
from ogviz.theme import PANEL_FILL

pytestmark = pytest.mark.usefixtures("pinned_font")


def test_a_hairline_grid_sits_under_the_marks() -> None:
    """A rule drawn over the data competes with it."""
    fig, ax = plt.subplots()
    (line,) = ax.plot([0.0, 1.0], [0.0, 1.0])
    hairline_grid(ax, axis="y")
    drawn = [one for one in ax.get_ygridlines() if one.get_visible()]
    assert drawn
    assert all(one.get_zorder() < line.get_zorder() for one in drawn)
    plt.close(fig)


def test_the_grid_goes_on_the_axis_it_was_asked_for() -> None:
    fig, ax = plt.subplots()
    hairline_grid(ax, axis="x")
    assert any(one.get_visible() for one in ax.get_xgridlines())
    assert not any(one.get_visible() for one in ax.get_ygridlines())
    plt.close(fig)


def test_a_baseline_is_heavier_than_the_grid_it_stands_among() -> None:
    """The axis is a boundary the marks stand on, not another rule."""
    fig, ax = plt.subplots()
    hairline_grid(ax, axis="y")
    baseline(ax)
    rule = next(one for one in ax.get_ygridlines() if one.get_visible())
    assert ax.spines["bottom"].get_linewidth() > rule.get_linewidth()
    plt.close(fig)


def test_zero_baseline_draws_at_zero_on_the_value_axis() -> None:
    """Named for what it checks. The old name promised "only when zero is in view", a condition the
    function never had and the test never exercised."""
    fig, ax = plt.subplots()
    ax.set_ylim(-1.0, 1.0)
    zero_baseline(ax)
    at_zero = [one for one in ax.lines if list(one.get_ydata()) == [0.0, 0.0]]
    assert at_zero, "a signed panel needs the line its bars are measured from"
    plt.close(fig)

    fig, ax = plt.subplots()
    ax.set_xlim(-1.0, 1.0)
    zero_baseline(ax, axis="y")
    across = [one for one in ax.lines if list(one.get_xdata()) == [0.0, 0.0]]
    assert across, "on a horizontal panel the rule runs up at x = 0"
    assert not ax.spines["left"].get_visible(), "and replaces the spine it stands in for"
    plt.close(fig)


def test_the_pill_replaces_the_boxed_frame() -> None:
    """matplotlib's default is a square outlined box, which reads as a second panel."""
    fig, ax = plt.subplots()
    ax.plot([0.0, 1.0], [0.0, 1.0], label="one")
    pill = pill_frame(ax.legend())
    frame = pill.get_frame()
    assert frame.get_edgecolor()[3] == 0.0, "no outline"
    assert frame.get_facecolor()[:3] == plt.matplotlib.colors.to_rgb(PANEL_FILL)
    plt.close(fig)


def test_legend_pill_works_on_an_axes_and_on_a_figure() -> None:
    """A grid normally wants ONE legend, and that one belongs to the figure."""
    for on_figure in (False, True):
        fig, ax = plt.subplots()
        ax.plot([0.0, 1.0], [0.0, 1.0], label="one")
        legend = legend_pill(fig if on_figure else ax)
        assert legend.get_frame().get_edgecolor()[3] == 0.0
        assert (legend in fig.legends) is on_figure
        plt.close(fig)


def test_a_colour_scale_is_recognisable_as_furniture() -> None:
    """`is_color_scale` is how the checks tell a key from a panel, and it must not guess."""
    fig, ax = plt.subplots()
    image = ax.imshow([[0.0, 1.0], [1.0, 0.0]])
    bar = color_scale(ax, image, label="effect")
    assert is_color_scale(bar.ax)
    assert not is_color_scale(ax), "the panel it describes is not itself a key"
    plt.close(fig)


def test_a_colour_scale_carries_no_tick_marks() -> None:
    """matplotlib's default slab has them; a thin strip with numbers alone does not."""
    fig, ax = plt.subplots()
    image = ax.imshow([[0.0, 1.0], [1.0, 0.0]])
    bar = color_scale(ax, image, label="effect", ticks=[0.0, 0.5, 1.0])
    fig.canvas.draw()
    lengths = {tick.tick1line.get_markersize() for tick in bar.ax.yaxis.get_major_ticks()}
    assert lengths <= {0.0}, f"tick marks are drawn at {lengths}"
    plt.close(fig)


def test_label_rows_says_what_is_missing_rather_than_dividing_by_zero() -> None:
    """A row given ONE label is placed at the midpoint of the positions, and there were none."""
    _fig, ax = plt.subplots()
    with pytest.raises(AssertionError, match="at least one position"):
        label_rows(ax, [], [["a group spanning them all"]])


def test_the_baseline_rules_take_a_weight_and_colour_and_default_to_the_house_ones() -> None:
    """A project re-implemented `baseline` to set its rule's weight. The defaults are the house
    values, so every existing call draws the same rule."""
    import matplotlib.colors as mcolors

    from ogviz.layout.frame import baseline, zero_baseline
    from ogviz.theme import MUTED_INK

    fig, (house, own, zero) = plt.subplots(1, 3)
    baseline(house)
    assert house.spines["bottom"].get_linewidth() == 1.2
    assert mcolors.same_color(house.spines["bottom"].get_edgecolor(), MUTED_INK)
    baseline(own, linewidth=2.0, color="#123456")
    assert own.spines["bottom"].get_linewidth() == 2.0
    assert mcolors.same_color(own.spines["bottom"].get_edgecolor(), "#123456")
    zero_baseline(zero, linewidth=0.8, color="#654321")
    rule = zero.lines[-1]
    assert rule.get_linewidth() == 0.8
    assert mcolors.same_color(rule.get_color(), "#654321")
    plt.close(fig)


def test_inline_key_preserves_existing_legend_and_shortens_dashes() -> None:
    from ogviz.layout.frame import INLINE_DASH, inline_key
    from ogviz.qc import audit

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    ax.plot([0.0, 1.0], [0.2, 0.8], color="#2E7CE0", ls="--", label="Model A")
    ax.plot([0.0, 1.0], [0.1, 0.5], color="#EFA607", ls="-", label="Model B")
    ax.set_xlabel("Budget")
    ax.set_ylabel("Score")
    corner = ax.legend(loc="lower right")
    key = inline_key(ax, [("Frozen", "--"), ("Fine-tuned", "-")])
    assert corner in ax.artists, "adding an inline key must not discard an existing corner legend"
    assert not key.get_frame_on()
    assert key.get_lines()[0].is_dashed()
    assert key.get_lines()[0]._unscaled_dash_pattern == INLINE_DASH
    fig.subplots_adjust(top=0.84, bottom=0.18, left=0.16)
    fig.canvas.draw()
    assert audit(fig) == []
    plt.close(fig)


def test_grouped_legend_renders_bold_headers_and_passes_audit() -> None:
    from matplotlib.lines import Line2D

    from ogviz.layout.frame import grouped_legend
    from ogviz.qc import audit

    fig, ax = plt.subplots(figsize=(8.0, 5.0))
    (h1,) = ax.plot([0.0, 1.0], [0.2, 0.5], color="#2E7CE0")
    (h2,) = ax.plot([0.0, 1.0], [0.3, 0.6], color="#EFA607")
    (h3,) = ax.plot([0.0, 1.0], [0.4, 0.8], color="#14A97C")
    ax.set_xlabel("Step")
    ax.set_ylabel("Accuracy")
    fig.subplots_adjust(bottom=0.30, left=0.15, top=0.92)
    leg = grouped_legend(
        fig,
        [
            ("Baselines:", [(h1, "Uniform"), (h2, "Random")]),
            ("Proposed:", [(h3, "Adaptive")]),
        ],
        loc="lower center",
        bbox_to_anchor=(0.5, 0.02),
    )
    texts = {t.get_text(): t for t in leg.get_texts() if t.get_text()}
    assert texts["Baselines:"].get_fontweight() == "bold"
    assert texts["Proposed:"].get_fontweight() == "bold"
    assert texts["Uniform"].get_fontweight() == "normal"
    # Verify handles map cleanly to Line2D or sentinel.
    assert isinstance(h1, Line2D)
    fig.canvas.draw()
    assert audit(fig) == []
    plt.close(fig)
