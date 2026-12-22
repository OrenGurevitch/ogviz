import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from ogviz import Series, assert_clean, bar_panel
from ogviz.layout import LARGE_AXIS_TEXT, TEMPLATE_AXIS_TEXT, style_axis_text
from ogviz.marks import violin
from ogviz.qc import ADVISORY_CHECKS, CHECKS, category_axis_untitled, value_axis_untitled

pytestmark = pytest.mark.usefixtures("pinned_font")


def _bars(ax, **kwargs):
    bar_panel(ax, [Series("s", np.array([1.0, 2.0]), "#2E7CE0")], ["a", "b"], **kwargs)


def test_the_category_title_is_bold_and_the_ticks_take_the_scale() -> None:
    _fig, ax = plt.subplots()
    _bars(ax)
    style_axis_text(ax, "Method", text=LARGE_AXIS_TEXT)
    assert ax.xaxis.label.get_text() == "Method"
    assert ax.xaxis.label.get_fontweight() == "bold"
    assert ax.xaxis.label.get_fontsize() == LARGE_AXIS_TEXT.category_title
    assert ax.get_xticklabels()[0].get_fontsize() == LARGE_AXIS_TEXT.category_tick
    assert ax.get_yticklabels()[0].get_fontsize() == LARGE_AXIS_TEXT.value_tick


def test_a_horizontal_panel_titles_its_y_axis_because_the_names_are_there() -> None:
    _fig, ax = plt.subplots()
    _bars(ax, orientation="horizontal")
    style_axis_text(ax, "Method")
    assert ax.yaxis.label.get_text() == "Method"
    assert ax.xaxis.label.get_text() == ""
    assert ax.get_yticklabels()[0].get_fontsize() == TEMPLATE_AXIS_TEXT.category_tick


def test_a_bar_panel_without_a_title_is_reported_and_with_one_is_not() -> None:
    fig, ax = plt.subplots()
    _bars(ax)
    fig.canvas.draw()
    assert len(category_axis_untitled(fig)) == 1, "the premise: an untitled panel is reported"
    style_axis_text(ax, "Method")
    assert category_axis_untitled(fig) == []


def test_a_grid_is_asked_for_one_title_per_column_on_its_bottom_row() -> None:
    fig, axes = plt.subplots(2, 1)
    for ax in axes:
        _bars(ax)
    fig.canvas.draw()
    found = category_axis_untitled(fig)
    assert len(found) == 1, "only the bottom panel, which is where the title goes"
    style_axis_text(axes[1], "Method")
    assert category_axis_untitled(fig) == []


def test_a_panel_nothing_stamped_is_never_asked_for_a_category_title() -> None:
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    fig.canvas.draw()
    assert category_axis_untitled(fig) == []


def test_the_gate_refuses_to_write_a_bar_panel_whose_names_have_no_title() -> None:
    """Gating, not advice: `assert_clean` raises, and a one-word title is enough to pass."""
    fig, ax = plt.subplots()
    _bars(ax)
    with pytest.raises(AssertionError, match="category names and no title"):
        assert_clean(fig)
    style_axis_text(ax, "Method")
    assert_clean(fig)


def test_low_level_violin_mark_tags_its_category_axis_and_orientation() -> None:
    """Custom violin wrappers built from `ogviz.marks.violin` must not bypass the gate."""
    rng = np.random.default_rng(7)
    values = rng.normal(0.0, 1.0, 30)

    fig, ax = plt.subplots()
    violin(ax, values, 0.0, "#2E7CE0")
    violin(ax, values + 1.0, 1.0, "#6E8CA0")
    ax.set_xticks([0.0, 1.0])
    ax.set_xticklabels(["Baseline", "Treated"])
    fig.canvas.draw()
    found = category_axis_untitled(fig)
    assert len(found) == 1 and "the x axis carries category names" in found[0]
    ax.set_xlabel("Condition")
    assert category_axis_untitled(fig) == []
    plt.close(fig)

    fig_h, ax_h = plt.subplots()
    violin(ax_h, values, 0.0, "#2E7CE0", orientation="horizontal")
    violin(ax_h, values + 1.0, 1.0, "#6E8CA0", orientation="horizontal")
    ax_h.set_yticks([0.0, 1.0])
    ax_h.set_yticklabels(["Baseline", "Treated"])
    fig_h.canvas.draw()
    found_h = category_axis_untitled(fig_h)
    assert len(found_h) == 1 and "the y axis carries category names" in found_h[0]
    ax_h.set_ylabel("Condition")
    assert category_axis_untitled(fig_h) == []
    plt.close(fig_h)


def test_plain_matplotlib_bar_barh_and_categorical_plots_are_caught() -> None:
    """Untagged plain-matplotlib panels with category tick names cannot bypass the gate."""
    fig_v, ax_v = plt.subplots()
    ax_v.bar(["Method A", "Method B", "Method C"], [0.4, 0.7, 0.9])
    fig_v.canvas.draw()
    found_v = category_axis_untitled(fig_v)
    assert len(found_v) == 1 and "the x axis" in found_v[0]
    ax_v.set_xlabel("Method")
    assert category_axis_untitled(fig_v) == []
    plt.close(fig_v)

    fig_h, ax_h = plt.subplots()
    ax_h.barh(["Region 1", "Region 2"], [1.2, 2.4])
    fig_h.canvas.draw()
    found_h = category_axis_untitled(fig_h)
    assert len(found_h) == 1 and "the y axis" in found_h[0]
    ax_h.set_ylabel("Region")
    assert category_axis_untitled(fig_h) == []
    plt.close(fig_h)

    fig_dot, ax_dot = plt.subplots()
    ax_dot.errorbar([0, 1, 2], [0.4, 0.6, 0.5], yerr=[0.05, 0.05, 0.05], fmt="o")
    ax_dot.set_xticks([0, 1, 2])
    ax_dot.set_xticklabels(["Control", "Dose 1", "Dose 2"])
    fig_dot.canvas.draw()
    found_dot = category_axis_untitled(fig_dot)
    assert len(found_dot) == 1 and "the x axis" in found_dot[0]
    ax_dot.set_xlabel("Arm")
    assert category_axis_untitled(fig_dot) == []
    plt.close(fig_dot)


def test_non_category_panels_and_figure_level_suplabels_are_not_false_positives() -> None:
    """Histograms, log scales, 2-D matrices, images, and `supxlabel` grids stay quiet."""
    fig_hist, ax_hist = plt.subplots()
    ax_hist.hist(np.random.default_rng(0).normal(size=100), bins=10)
    fig_hist.canvas.draw()
    assert category_axis_untitled(fig_hist) == []
    plt.close(fig_hist)

    fig_log, ax_log = plt.subplots()
    ax_log.plot([1.0, 10.0, 100.0, 1000.0], [1.0, 4.0, 9.0, 16.0])
    ax_log.set_xscale("log")
    fig_log.canvas.draw()
    assert category_axis_untitled(fig_log) == []
    plt.close(fig_log)

    fig_mat, ax_mat = plt.subplots()
    ax_mat.set_xlim(-0.5, 1.5)
    ax_mat.set_ylim(-0.5, 1.5)
    ax_mat.set_xticks([0, 1])
    ax_mat.set_xticklabels(["Col A", "Col B"])
    ax_mat.set_yticks([0, 1])
    ax_mat.set_yticklabels(["Row 1", "Row 2"])
    fig_mat.canvas.draw()
    assert category_axis_untitled(fig_mat) == []
    plt.close(fig_mat)

    fig_img, ax_img = plt.subplots()
    ax_img.imshow(np.zeros((8, 8)))
    fig_img.canvas.draw()
    assert category_axis_untitled(fig_img) == []
    plt.close(fig_img)

    fig_sup, axes_sup = plt.subplots(1, 2)
    for ax in axes_sup:
        _bars(ax)
    fig_sup.supxlabel("Method")
    fig_sup.canvas.draw()
    assert category_axis_untitled(fig_sup) == []
    plt.close(fig_sup)


def test_value_axis_untitled_is_advisory_promotable_and_avoids_double_reporting() -> None:
    """`value_axis_untitled` flags numeric axes without duplicating `category_axis_untitled`."""
    assert value_axis_untitled in ADVISORY_CHECKS
    assert value_axis_untitled not in CHECKS

    fig, ax = plt.subplots()
    ax.plot([0.0, 1.0, 2.0], [10.0, 20.0, 30.0])
    fig.canvas.draw()
    found = value_axis_untitled(fig)
    assert len(found) == 2
    assert any("the x axis" in msg for msg in found)
    assert any("the y axis" in msg for msg in found)

    with pytest.raises(AssertionError, match="numeric ticks and no title"):
        assert_clean(fig, extra_checks=[value_axis_untitled])

    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Signal (mV)")
    fig.tight_layout()
    assert value_axis_untitled(fig) == []
    assert_clean(fig, extra_checks=[value_axis_untitled])
    plt.close(fig)

    # On a bar panel, only the untitled numeric y-axis is reported; x belongs to category check.
    fig_bar, ax_bar = plt.subplots()
    _bars(ax_bar)
    fig_bar.canvas.draw()
    bar_found = value_axis_untitled(fig_bar)
    assert len(bar_found) == 1 and "the y axis" in bar_found[0]
    plt.close(fig_bar)

    # A left-column y-label excuses its right-hand row neighbour; tickless images stay quiet.
    fig_row, (left, right) = plt.subplots(1, 2)
    left.plot([0, 1], [0, 1])
    right.plot([0, 1], [0, 2])
    left.set_xlabel("X")
    right.set_xlabel("X")
    left.set_ylabel("Response")
    fig_row.canvas.draw()
    assert value_axis_untitled(fig_row) == []
    plt.close(fig_row)

    fig_slice, ax_slice = plt.subplots()
    ax_slice.imshow(np.zeros((8, 8)))
    ax_slice.set_xticks([])
    ax_slice.set_yticks([])
    fig_slice.canvas.draw()
    assert value_axis_untitled(fig_slice) == []
    plt.close(fig_slice)
