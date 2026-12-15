"""`layout/axis.py`: what the value axis shows, and where its label belongs.

Named for the module rather than for the defect, so the "modules with no test file" predictor
counts it — it was `test_axis_labels.py`, which covers the same ground and matched nothing.

Whether an axis label is centred on the marks it names, or on the box that contains them.

The defect this module exists for was found by a reader looking at a figure, not by a check — and
the first attempt to verify it asked whether the label was centred on the SPINE, which for a padded
panel spans the whole axes box and so passed tautologically. Every test here measures against the
reach of the MARKS, which is the reference `settle_axis_labels` records two wrong answers for.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from ogviz.layout.axis import settle_axis_labels
from ogviz.qc.arrangement import value_label_off_its_marks

pytestmark = pytest.mark.usefixtures("pinned_font")


def _padded(headroom: float = 3.0):
    """A panel with room reserved above its data, which is what a bracket stack needs."""
    fig, ax = plt.subplots(figsize=(5.0, 6.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    ax.set_ylim(0.0, headroom)
    ax.set_yticks([0.0, 0.5, 1.0])  # `ticks_over_data` leaves none in the headroom
    ax.set_ylabel("concentration (ppm)")
    fig.canvas.draw()
    return fig, ax


def _offset(ax) -> float:
    """Label centre minus the centre of the marks, in display pixels."""
    from ogviz.layout.axis import drawn_value_extent

    extent = drawn_value_extent(ax)
    assert extent is not None, "the panel draws nothing to centre on"
    ends = [ax.transData.transform((0.0, value))[1] for value in extent]
    label = ax.yaxis.label.get_window_extent()
    return (label.y0 + label.y1) / 2 - (min(ends) + max(ends)) / 2


def test_a_label_on_a_padded_panel_starts_off_its_ticks() -> None:
    """The premise. Without it every test below could pass on a panel that was never wrong."""
    fig, ax = _padded()
    assert _offset(ax) > 20.0, f"only {_offset(ax):.1f} px off — this panel is not padded enough"
    plt.close(fig)


def test_centring_on_the_spine_is_the_check_that_passes_tautologically() -> None:
    """Why the first verification of this was wrong, kept so it cannot be made again.

    The spine spans the whole axes box, so its middle IS the box's middle — which is exactly where
    matplotlib already put the label. Asking that question can only ever answer yes.
    """
    fig, ax = _padded()
    spine = ax.spines["left"].get_window_extent()
    label = ax.yaxis.label.get_window_extent()
    assert (label.y0 + label.y1) / 2 == pytest.approx((spine.y0 + spine.y1) / 2, abs=1.0)
    assert _offset(ax) > 20.0, "and yet it is nowhere near the marks"
    plt.close(fig)


def test_settling_puts_it_on_the_ticks() -> None:
    fig, ax = _padded()
    moved = settle_axis_labels(fig)
    assert moved and "centred" in moved[0], moved
    fig.canvas.draw()
    assert abs(_offset(ax)) < 2.0, _offset(ax)
    plt.close(fig)


def test_the_horizontal_placement_is_still_matplotlib_s_to_decide() -> None:
    """Only the along-axis coordinate is set, so the label keeps following its own tick widths.

    `set_label_coords` would freeze both and stop that; this writes the label's position directly,
    which matplotlib recomputes the perpendicular half of on every draw.
    """
    fig, ax = _padded()
    settle_axis_labels(fig)
    fig.canvas.draw()
    before = ax.yaxis.label.get_window_extent().x0
    ax.set_yticklabels(["a much wider tick label"] * len(ax.get_yticks()))
    fig.canvas.draw()
    assert ax.yaxis.label.get_window_extent().x0 < before, (
        "the label did not move left for wider ticks — automatic placement was frozen"
    )
    plt.close(fig)


def test_it_survives_a_later_draw() -> None:
    """matplotlib passes the along-axis coordinate through untouched; this proves it does."""
    fig, ax = _padded()
    settle_axis_labels(fig)
    for _ in range(3):
        fig.canvas.draw()
    assert abs(_offset(ax)) < 2.0, _offset(ax)
    plt.close(fig)


def test_an_x_label_is_settled_the_same_way() -> None:
    """The mirror. `XAxis` preserves x and recomputes y, so the same seam works both ways."""
    fig, ax = plt.subplots(figsize=(7.0, 4.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    ax.set_xlim(0.0, 4.0)
    ax.set_xticks([0.0, 0.5, 1.0])
    ax.set_xlabel("time (s)")
    fig.canvas.draw()

    def off() -> float:
        boxes = [t.get_window_extent() for t in ax.get_xticklabels() if t.get_text().strip()]
        block = (min(b.x0 for b in boxes) + max(b.x1 for b in boxes)) / 2
        label = ax.xaxis.label.get_window_extent()
        return (label.x0 + label.x1) / 2 - block

    assert abs(off()) > 20.0, "the premise: this x-label starts off its ticks"
    settle_axis_labels(fig)
    fig.canvas.draw()
    assert abs(off()) < 2.0, off()
    plt.close(fig)


def test_a_panel_that_fills_its_box_is_left_alone() -> None:
    """Nothing to fix, so nothing is moved — and no churn in the saved file."""
    fig, ax = plt.subplots(figsize=(5.0, 4.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    ax.set_ylabel("y")
    fig.canvas.draw()
    assert settle_axis_labels(fig) == []
    plt.close(fig)


def test_the_gate_reports_it_and_goes_quiet_once_repaired() -> None:
    fig, _ax = _padded()
    assert any("marks it names" in one for one in value_label_off_its_marks(fig))
    settle_axis_labels(fig)
    fig.canvas.draw()
    assert value_label_off_its_marks(fig) == []
    plt.close(fig)


def test_repair_closes_it() -> None:
    """So `--fix` needs no decision from a caller."""
    from ogviz.qc.repair import repair

    fig, _ax = _padded()
    assert any("centred" in one for one in repair(fig))
    fig.canvas.draw()
    assert value_label_off_its_marks(fig) == []
    plt.close(fig)


def test_a_real_violin_panel_is_settled_by_save() -> None:
    """End to end, on the panel type whose bracket headroom causes this in the first place."""
    import tempfile
    from pathlib import Path

    from ogviz import group_violins, save, value_ticks

    rng = np.random.default_rng(0)
    fig, ax = plt.subplots(figsize=(6.0, 7.0))
    group_violins(
        ax,
        [
            (0.0, rng.normal(10.0, 1.0, 40), "#E8A838", "#B97C10"),
            (1.0, rng.normal(12.0, 1.0, 40), "#7C9A6E", "#4A6136"),
        ],
        comparisons=[(0.0, 1.0, 0.001)],
    )
    value_ticks(ax, count=4)
    ax.set_ylabel("concentration (ppm)")
    ax.set_xlabel("Group")
    fig.canvas.draw()
    assert abs(_offset(ax)) > 8.0, "the premise: a bracket stack pushes the label off its ticks"

    with tempfile.TemporaryDirectory() as directory:
        save(fig, Path(directory), "violins", close=False)
    assert abs(_offset(ax)) < 2.0, _offset(ax)
    plt.close(fig)


def test_the_extent_of_a_quiver_or_hexbin_is_where_it_was_drawn() -> None:
    """Neither is a scatter and neither carries its shape in data units, so both were misread.

    A quiver's paths are arrow GLYPHS in a pixel-scaled frame, anchored at data offsets; a hexbin's
    one path is a hexagon about the origin, repeated at every cell centre. Reading the path
    vertices put both near zero whatever the data said — the scatter trap `point_offsets` exists
    for, in two shapes it does not recognise.
    """
    from ogviz.layout.axis import drawn_value_extent

    _fig, ax = plt.subplots()
    grid_x, grid_y = np.meshgrid([0.0, 1.0], [10.0, 11.0])
    ax.quiver(grid_x, grid_y, np.ones_like(grid_x), np.ones_like(grid_y))
    _fig.canvas.draw()
    low, high = drawn_value_extent(ax) or (np.nan, np.nan)
    assert low == pytest.approx(10.0) and high == pytest.approx(11.0)

    _fig, ax = plt.subplots()
    rng = np.random.default_rng(0)
    ax.hexbin(rng.uniform(100.0, 110.0, 200), rng.uniform(100.0, 110.0, 200), gridsize=5)
    _fig.canvas.draw()
    low, high = drawn_value_extent(ax) or (np.nan, np.nan)
    assert 95.0 < low < 100.5 and 109.5 < high < 115.0, (low, high)


def test_a_span_in_axes_units_does_not_reach_anywhere_on_the_value_axis() -> None:
    """`axvspan` runs 0 to 1 in AXES FRACTION on y, and those numbers were read as data.

    So a panel whose line sits between 5 and 6 was said to reach down to 0, and `axvline` did the
    same. Only the coordinate that is in data units says anything about where the marks reach.
    """
    from ogviz.layout.axis import drawn_value_extent

    _fig, ax = plt.subplots()
    ax.plot([0.0, 1.0], [5.0, 6.0])
    ax.axvspan(0.2, 0.4, color="#DDD")
    ax.axvline(0.7)
    assert drawn_value_extent(ax) == pytest.approx((5.0, 6.0))
    assert drawn_value_extent(ax, orientation="horizontal") == pytest.approx((0.0, 1.0))


def test_a_horizontal_panel_keeps_the_value_ticks_its_data_reaches() -> None:
    """The trim must measure the VALUE axis, whichever way the panel runs.

    It measured y on a horizontal panel, which is the category axis: two groups at 0 and 1 gave a
    reach near 1, and a value axis whose data ran to 5 kept the ticks 0, 1 and 2.
    """
    import numpy as np

    from ogviz import group_violins

    rng = np.random.default_rng(3)
    groups = [
        (0.0, rng.normal(3.0, 0.8, 40), "#E8A838", "#B97C10"),
        (1.0, rng.normal(3.6, 0.8, 40), "#7C9A6E", "#4A6136"),
    ]
    reach = max(float(values.max()) for _x, values, _f, _e in groups)
    fig, ax = plt.subplots(figsize=(9.0, 6.0))
    group_violins(ax, groups, comparisons=[(0.0, 1.0, 0.01)], orientation="horizontal")
    fig.canvas.draw()
    ticks = [float(tick) for tick in ax.get_xticks()]
    assert max(ticks) >= reach - 1.0, f"the data reaches {reach:.2f} and the ticks stop at {ticks}"
    assert sum(tick <= reach for tick in ticks) >= 3, ticks


def test_bar_panel_label_centres_on_visible_tick_scale_not_tallest_bar() -> None:
    """Bars reaching 44% on a 0-60% axis must centre the y-label at 30%, not pull it down to 22%."""
    from ogviz import Series, bar_panel

    fig, ax = plt.subplots(figsize=(4.5, 4.5))
    bar_panel(ax, [Series("Prevalence", [44.0, 29.0], ["#6E8EA8", "#D47A53"])], ["A", "B"])
    ax.set_ylim(0.0, 62.0)
    ax.set_yticks([0.0, 20.0, 40.0, 60.0])
    ax.set_ylabel("Pooled Long COVID prevalence (%)")
    settle_axis_labels(fig)
    fig.canvas.draw()

    label = ax.yaxis.label.get_window_extent()
    label_mid = (label.y0 + label.y1) / 2.0
    scale_mid = ax.transData.transform((0.0, 30.0))[1]
    assert abs(label_mid - scale_mid) < 2.0, f"label_mid={label_mid:.1f} vs 30%={scale_mid:.1f}"
    plt.close(fig)


def test_shared_zero_scatter_and_upper_line_panel_stay_centred_on_ticks() -> None:
    """Near-zero scatters on 0-2 and upper lines on 0-10 stay centred on their tick scale."""
    fig, (ax_low, ax_high) = plt.subplots(1, 2, figsize=(8.0, 4.0))
    ax_low.scatter([0.0, 1.0], [-0.25, 0.25])
    ax_low.set_ylim(-0.5, 2.5)
    ax_low.set_yticks([0.0, 1.0, 2.0])
    ax_low.set_ylabel("Shift (mm)")

    ax_high.plot([0.0, 5.0], [4.4, 9.6])
    ax_high.set_ylim(0.0, 11.2)
    ax_high.set_yticks([0.0, 2.0, 4.0, 6.0, 8.0, 10.0])
    ax_high.set_ylabel("Residual SD (ppb)")

    settle_axis_labels(fig)
    fig.canvas.draw()

    low_lbl = ax_low.yaxis.label.get_window_extent()
    low_mid = (low_lbl.y0 + low_lbl.y1) / 2.0
    low_target = ax_low.transData.transform((0.0, (-0.25 + 2.0) / 2.0))[1]
    assert abs(low_mid - low_target) < 2.0, (low_mid, low_target)

    high_lbl = ax_high.yaxis.label.get_window_extent()
    high_mid = (high_lbl.y0 + high_lbl.y1) / 2.0
    high_target = ax_high.transData.transform((0.0, 5.0))[1]
    assert abs(high_mid - high_target) < 2.0, (high_mid, high_target)
    plt.close(fig)


def test_ticks_over_data_drops_negative_ticks_on_non_negative_data() -> None:
    """Bottom padding for a printed-mean lane must not add impossible negative ticks."""
    from ogviz import group_violins

    rng = np.random.default_rng(11)
    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    group_violins(
        ax,
        [
            (0.0, rng.uniform(5.0, 480.0, 30), "#2E7CE0", "#1C56A8"),
            (1.0, rng.uniform(10.0, 520.0, 30), "#EFA607", "#A87000"),
        ],
        bottom_pad=0.35,
    )
    low, high = ax.get_ylim()
    assert low < 0.0, "premise: bottom_pad opens room below zero for the printed-mean row"
    shown = [float(t) for t in ax.get_yticks() if low <= float(t) <= high]
    assert all(t >= 0.0 for t in shown), f"negative ticks printed on non-negative data: {shown}"
    plt.close(fig)
