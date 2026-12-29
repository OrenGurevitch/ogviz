"""Checks with a memory: what the layout intended, against what landed."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

pytestmark = pytest.mark.usefixtures("pinned_font")


def test_a_crowded_header_is_reported_and_a_comfortable_one_is_not() -> None:
    """The one pair no overlap rule catches: they are placed by two mechanisms, not one.

    The crowded case is SEARCHED for rather than pinned to a subplot top. The band this fires in
    is only a few pixels wide — above it the figure is comfortable, below it the two touch and
    `text_overlaps` owns the complaint — and where a given top lands in that band depends on text
    layout, which moved between the two matplotlib versions CI runs. Measuring the case is the
    difference between a test that holds on both and one that passes here and fails there.
    """
    from ogviz.qc.arrangement import CROWDED_HEADER_PX, header_crowds_the_panels

    def figure_with(top: float):
        fig, ax = plt.subplots(figsize=(8.0, 5.0))
        ax.plot([0.0, 1.0], [0.0, 1.0])
        ax.set_title("a panel")
        fig.suptitle("A title", y=0.99)
        fig.subplots_adjust(top=top)
        fig.canvas.draw()
        return fig, ax

    def gap(fig, ax) -> float:
        lowest = min(text.get_window_extent().y0 for text in fig.texts)
        return lowest - ax.title.get_window_extent().y1

    roomy, roomy_ax = figure_with(0.72)
    assert gap(roomy, roomy_ax) > CROWDED_HEADER_PX, "the premise: this one really is comfortable"
    assert header_crowds_the_panels(roomy) == []
    plt.close(roomy)

    for step in range(80):
        fig, ax = figure_with(0.74 + step * 0.0025)
        found = gap(fig, ax)
        if 0.0 <= found < CROWDED_HEADER_PX:
            notes = header_crowds_the_panels(fig)
            assert notes and "reads as deliberate" in notes[0], (found, notes)
            plt.close(fig)
            return
        plt.close(fig)
    raise AssertionError("no subplot top put the header in the crowded band; the search is wrong")


def test_it_stays_silent_where_it_cannot_judge_rather_than_inventing_a_complaint() -> None:
    """Panel text ABOVE the header's bottom is a table's top row, or a real overlap.

    Measured naively, two gallery figures come back hundreds of pixels negative and neither is
    crowding anything. `text_overlaps` owns the touching case; this one speaks only about a gap it
    can actually judge.
    """
    from ogviz.qc.arrangement import header_crowds_the_panels

    fig, ax = plt.subplots(figsize=(8.0, 5.0))
    ax.set_axis_off()
    # Text filling the axes to its very top, the shape a table panel has.
    for row in range(6):
        ax.text(0.5, 1.0 - row * 0.16, f"row {row}", ha="center", transform=ax.transAxes)
    fig.suptitle("A title", y=0.1)  # deliberately BELOW every cell in the panel
    fig.canvas.draw()
    assert header_crowds_the_panels(fig) == []
    plt.close(fig)


def test_no_gallery_figure_is_reported_as_crowded() -> None:
    """The floor is a regression guard set below everything that ships, not a target.

    The number it was borrowed from would have complained about two correct figures here.
    """
    from ogviz.qc.arrangement import CROWDED_HEADER_PX

    assert CROWDED_HEADER_PX < 17.6, (
        "the tightest shipped gallery figure clears by 17.6 px; a floor at or above that "
        "reports a figure that is correct"
    )


def test_an_axis_run_far_past_the_data_is_reported() -> None:
    """Ticks and gridlines for values nothing reaches, and the marks squashed into what is left."""
    from ogviz.qc.arrangement import unused_value_headroom

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    ax.bar([0, 1, 2], [0.34, 0.48, 0.65])
    ax.set_ylim(0.0, 1.5)
    found = unused_value_headroom(fig)
    assert found and "empty above everything drawn" in found[0], found
    assert "1.5" in found[0] and "0.65" in found[0], "it names both ends of the gap"
    plt.close(fig)


def test_a_fitted_axis_says_nothing() -> None:
    """The premise for the test above, and the thing a threshold has to get right."""
    from ogviz.qc.arrangement import unused_value_headroom

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    ax.bar([0, 1, 2], [0.34, 0.48, 0.65])
    ax.set_ylim(0.0, 0.72)
    assert unused_value_headroom(fig) == []
    plt.close(fig)


def test_headroom_a_bracket_occupies_is_headroom_in_use() -> None:
    """The whole point of the distinction: reserved space is not wasted space.

    `ticks_in_the_headroom` covers the case where the room is spoken for. This must not report the
    same panel a second time, in different words, for having the room at all.
    """
    from ogviz.qc.arrangement import unused_value_headroom
    from ogviz.tags import mark

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    ax.bar([0, 1, 2], [0.34, 0.48, 0.65])
    ax.set_ylim(0.0, 1.5)
    assert unused_value_headroom(fig), "the premise: empty, this panel is reported"

    bracket = ax.plot([0, 2], [1.35, 1.35], color="#333")[0]
    mark(bracket, "bracket")
    assert unused_value_headroom(fig) == [], "a bracket in the room is the room being used"
    plt.close(fig)


def test_in_panel_text_counts_as_using_the_room() -> None:
    """A printed mean or an annotation occupies the axis as surely as a mark does."""
    from ogviz.qc.arrangement import unused_value_headroom

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    ax.bar([0, 1, 2], [0.34, 0.48, 0.65])
    ax.set_ylim(0.0, 1.5)
    assert unused_value_headroom(fig), "the premise"
    ax.text(1.0, 1.35, "n = 40", ha="center")
    assert unused_value_headroom(fig) == []
    plt.close(fig)


def test_an_empty_bottom_is_not_reported() -> None:
    """A floor at zero is a deliberate and often required choice for bars.

    Empty space below the data has an innocent explanation that empty space above it does not, so
    only the top is judged.
    """
    from ogviz.qc.arrangement import unused_value_headroom

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    ax.bar([0, 1, 2], [1.30, 1.42, 1.48])  # every bar starts at zero; the lower axis is empty
    ax.set_ylim(0.0, 1.5)
    assert unused_value_headroom(fig) == []
    plt.close(fig)


def test_no_gallery_figure_is_reported_as_over_tall() -> None:
    """The floor is set clear of the worst correct figure, not fitted to the broken one."""
    from ogviz.qc.arrangement import EMPTY_HEADROOM

    assert EMPTY_HEADROOM > 0.277, (
        "the airiest shipped panel leaves 27.7% of its axis empty above everything drawn; "
        "a floor at or below that refuses a figure that is correct"
    )


def test_a_shared_scale_is_not_reported_as_unused_headroom() -> None:
    """The room belongs to the tallest panel in the group, not to the one being measured.

    A short panel beside a tall one is empty at the top BY CONSTRUCTION, and tightening it is the
    one action that stops the grid being comparable. This is a GATE check, so getting it wrong
    refuses a correct figure — the same distinction `dead_space` was taught to make.
    """
    import numpy as np

    from ogviz import Series, bar_panel
    from ogviz.panels.grid import share_value_limits
    from ogviz.qc.arrangement import unused_value_headroom

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 5.0))
    bar_panel(
        axes[0],
        [Series("a", np.array([0.9, 0.5, 0.4]), "#7C9A6E", np.array([0.30, 0.05, 0.05]))],
        list("abc"),
    )
    bar_panel(
        axes[1],
        [Series("b", np.array([0.3, 0.2, 0.25]), "#E8A838", np.array([0.03, 0.03, 0.03]))],
        list("abc"),
    )
    fig.canvas.draw()
    assert unused_value_headroom(fig) == [], "the premise: neither panel is over-tall on its own"

    share_value_limits(axes, label_edge=False)
    fig.canvas.draw()
    empty = (axes[1].get_ylim()[1] - 0.35) / axes[1].get_ylim()[1]
    assert empty > 0.40, f"the premise: the short panel is now {empty:.0%} empty and would fire"
    assert unused_value_headroom(fig) == []
    plt.close(fig)


def test_headroom_is_judged_on_the_value_axis_of_a_horizontal_panel() -> None:
    """`unused_value_headroom` read y unconditionally, so on a horizontal panel it measured the
    CATEGORY axis and could never fire. Probed on 2026-09-01: bars to 0.5 on an axis run to 3.0,
    no complaint."""
    import numpy as np

    from ogviz import Series, bar_panel
    from ogviz.qc.arrangement import unused_value_headroom

    fig, ax = plt.subplots(figsize=(7.0, 4.0))
    bar_panel(
        ax,
        [Series("s", np.array([0.4, 0.5]), "#7C9A6E")],
        ["A", "B"],
        orientation="horizontal",
        show_values=False,
    )
    ax.set_xlim(0.0, 3.0)
    fig.canvas.draw()
    assert unused_value_headroom(fig), "the value axis runs six times past the bars"
    plt.close(fig)


def test_a_missing_value_in_a_scatter_is_not_reported_as_nan_percent_empty() -> None:
    """One NaN in a scatter made the whole extent NaN, and the gate reported "nan% ... is empty".

    `scatter` keeps a NaN point in its offsets and simply does not draw it; `.min()` and `.max()`
    over those offsets propagate it. A fitted axis was then refused with a percentage nobody could
    act on, and an over-tall one named "nan" as the height the marks reach.
    """
    import numpy as np

    from ogviz.layout.axis import drawn_value_extent
    from ogviz.qc.arrangement import unused_value_headroom

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    ax.scatter([0.0, 1.0, 2.0], [0.34, np.nan, 0.65])
    assert np.isnan(np.asarray(ax.collections[0].get_offsets(), dtype=float)).any(), "premise"
    assert drawn_value_extent(ax) == pytest.approx((0.34, 0.65))

    ax.set_ylim(0.0, 0.72)
    assert unused_value_headroom(fig) == []
    ax.set_ylim(0.0, 1.5)
    found = unused_value_headroom(fig)
    assert found and "nan" not in found[0] and "0.65" in found[0], found
    plt.close(fig)


def test_a_plain_sharey_grid_is_a_shared_scale_too() -> None:
    """`plt.subplots(sharey=True)` puts panels on one scale as surely as `share_value_limits` does.

    Only the `shared_scale` tag was read, which is this package's own mark, so a grid built with
    matplotlib's sharing — the ordinary way, and the one any figure this package did not draw uses
    — had its short panel told to tighten a limit it cannot tighten without un-sharing the grid.
    The over-tall case must still fire: a group whose TALLEST panel leaves the room empty is
    reported, because nothing in the group uses it.
    """
    from ogviz.qc.arrangement import unused_value_headroom

    fig, axes = plt.subplots(1, 2, sharey=True, figsize=(9.0, 5.0))
    axes[0].bar([0, 1], [1.0, 10.0])
    axes[1].bar([0, 1], [1.0, 2.0])
    fig.canvas.draw()
    top = axes[1].get_ylim()[1]
    assert (top - 2.0) / top > 0.5, "the premise: the short panel is over half empty on its own"
    assert unused_value_headroom(fig) == []

    axes[0].set_ylim(0.0, 30.0)
    found = unused_value_headroom(fig)
    assert len(found) == 2 and all("nothing reaches past 10" in line for line in found), found
    plt.close(fig)


def test_headroom_on_a_log_axis_is_measured_as_the_reader_sees_it() -> None:
    """On a log axis the empty share is a share of the PANEL, not of the numbers.

    Data to 1000 on an axis run to 2000 is half the value range and under a tenth of the panel's
    height — one factor of two out of about three and a half decades. Measured in data units the
    fitted panel was refused as mostly empty; in pixels it is fitted, which is what it looks like.
    """
    from ogviz.qc.arrangement import EMPTY_HEADROOM, unused_value_headroom

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    ax.semilogy([0, 1, 2, 3], [1.0, 10.0, 100.0, 1000.0])
    ax.set_ylim(0.8, 2000.0)
    fig.canvas.draw()
    data_share = (2000.0 - 1000.0) / (2000.0 - 0.8)
    assert data_share > EMPTY_HEADROOM, "premise: in data units it fires"
    assert unused_value_headroom(fig) == []

    ax.set_ylim(0.8, 1e6)  # three empty decades above the data: really over-tall
    found = unused_value_headroom(fig)
    assert found and found[0].startswith("49%"), found
    plt.close(fig)


def test_label_intrudes_neighbor_catches_tight_wspace_and_ignores_twinx() -> None:
    from ogviz.qc.arrangement import label_intrudes_neighbor

    fig, (left, right) = plt.subplots(1, 2, figsize=(7.0, 3.6))
    left.plot([0.0, 1.0], [0.0, 1.0])
    right.plot([0.0, 1.0], [0.0, 1000.0])
    right.set_ylabel("Measurement (units)")
    fig.subplots_adjust(wspace=0.05)
    assert label_intrudes_neighbor(fig), "premise: tight wspace lets right y-label enter left panel"

    fig.subplots_adjust(wspace=0.55)
    assert label_intrudes_neighbor(fig) == []
    plt.close(fig)

    # Overlapping twin axes share screen space on purpose and must not trigger intrusion.
    fig2, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    ax.set_ylabel("Left metric")
    twin = ax.twinx()
    twin.plot([0.0, 1.0], [0.0, 10.0])
    twin.set_ylabel("Right metric")
    assert label_intrudes_neighbor(fig2) == []
    plt.close(fig2)


def test_pinned_scale_excuses_intentional_headroom_and_endpoint_ticks() -> None:
    import numpy as np

    from ogviz import Series, bar_panel, group_violins, mark
    from ogviz.qc.arrangement import ticks_in_the_headroom, unused_value_headroom

    fig, ax = plt.subplots(figsize=(6.0, 4.5))
    bar_panel(
        ax,
        [Series("Effect", [-1.2, 0.2], "#2E7CE0")],
        ["A", "B"],
        orientation="horizontal",
        show_values=False,
    )
    ax.set_xlim(-1.5, 1.5)
    assert unused_value_headroom(fig), "premise: symmetric limit looks empty on the positive side"
    mark(ax, "pinned_scale")
    assert unused_value_headroom(fig) == []
    plt.close(fig)

    rng = np.random.default_rng(7)
    fig2, ax2 = plt.subplots(figsize=(6.0, 5.0))
    group_violins(
        ax2,
        [
            (0.0, rng.uniform(10.0, 45.0, 20), "#2E7CE0", "#1C56A8"),
            (1.0, rng.uniform(15.0, 55.0, 20), "#EFA607", "#A87000"),
        ],
        comparisons=[(0.0, 1.0, 0.001)],
    )
    ax2.set_ylim(0.0, 100.0)
    ax2.set_yticks([0.0, 20.0, 40.0, 60.0, 80.0, 100.0])
    assert ticks_in_the_headroom(fig2), "premise: instrument ticks climb above data"
    mark(ax2, "pinned_scale")
    assert ticks_in_the_headroom(fig2) == []
    plt.close(fig2)


def test_invisible_axes_are_ignored_by_full_audit() -> None:
    from ogviz.qc import audit

    fig, (good, hidden) = plt.subplots(1, 2, figsize=(8.0, 4.2))
    good.plot([0.0, 1.0], [0.0, 1.0])
    good.set_xlabel("Time (s)")
    good.set_ylabel("Value")
    fig.subplots_adjust(left=0.12, right=0.96, top=0.92, bottom=0.18)

    # Fill the hidden slot with multiple deliberate QC violations.
    hidden.plot([0.0, 1.0], [0.0, 5.0])
    hidden.set_ylim(0.0, 1.0)  # clipped line
    hidden.text(0.5, 0.5, "on data")  # text over data
    hidden.set_visible(False)

    assert audit(fig) == []
    plt.close(fig)


def test_colliding_ink_catches_legend_and_furniture_collisions() -> None:
    from ogviz.qc.ink import colliding_ink

    # 1. Axes legend sitting directly on a data line.
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [0.5, 0.5], lw=3.0, label="Measured series")
    ax.set_ylim(0.0, 1.0)
    ax.legend(loc="center")
    hits = colliding_ink(fig)
    assert any("Legend" in h for h in hits), hits
    plt.close(fig)

    # 2. Axes legend placed directly over the x-axis label.
    fig2, ax2 = plt.subplots(figsize=(6.0, 4.0))
    ax2.plot([0.0, 1.0], [0.2, 0.8], label="Model A")
    ax2.set_xlabel("Model")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.02))
    hits2 = colliding_ink(fig2)
    assert any("Legend" in h and "Model" in h for h in hits2), hits2
    plt.close(fig2)

    # 3. Figure-level legend colliding with a panel title.
    fig3, ax3 = plt.subplots(figsize=(6.0, 4.0))
    ax3.plot([0.0, 1.0], [0.2, 0.8], label="Cohort A")
    ax3.set_title("Panel Heading", pad=6)
    fig3.subplots_adjust(top=0.84)
    fig3.legend(loc="center", bbox_to_anchor=(0.5, 0.87))
    hits3 = colliding_ink(fig3)
    assert any("Legend" in h and "Panel Heading" in h for h in hits3), hits3
    plt.close(fig3)

    # 4. Figure-level subtitle colliding with panel title.
    fig4, ax4 = plt.subplots(figsize=(6.0, 4.0))
    ax4.plot([0.0, 1.0], [0.2, 0.8])
    ax4.set_title("Panel Title")
    fig4.subplots_adjust(top=0.88)
    fig4.text(0.5, 0.90, "Overlapping figure subtitle", ha="center", va="center", fontsize=16)
    hits4 = colliding_ink(fig4)
    assert any("Panel Title" in h for h in hits4), hits4
    plt.close(fig4)


def test_panel_letters_align_columns_and_gate_catches_row_or_column_drift() -> None:
    from ogviz import assert_clean, panel_letters
    from ogviz.qc import CHECKS, panel_letters_misaligned

    assert panel_letters_misaligned in CHECKS

    # Heterogeneous y-tick widths down a column (0..1 vs 100,000..200,000) still align.
    fig, axes = plt.subplots(2, 2, figsize=(10.0, 7.0))
    axes[0, 0].plot([0.0, 1.0], [0.0, 1.0])
    axes[0, 1].plot([0.0, 1.0], [0.0, 1.0])
    axes[1, 0].plot([0.0, 1.0], [100_000.0, 200_000.0])
    axes[1, 1].plot([0.0, 1.0], [0.0, 10.0])
    fig.subplots_adjust(left=0.16, right=0.96, top=0.90, bottom=0.10, wspace=0.35, hspace=0.35)
    panel_letters(list(axes.flat), lowercase=True)
    assert panel_letters_misaligned(fig) == []
    plt.close(fig)

    # Descender letter 'g' beside 'f' shares the typographic baseline.
    fig_desc, axes_desc = plt.subplots(1, 2, figsize=(8.0, 4.0))
    for ax in axes_desc:
        ax.plot([0.0, 1.0], [0.0, 1.0])
    fig_desc.subplots_adjust(left=0.12, right=0.96, top=0.86, bottom=0.16, wspace=0.3)
    panel_letters(list(axes_desc), letters="fg")
    assert panel_letters_misaligned(fig_desc) == []
    plt.close(fig_desc)

    # Hand-placed letters drifting vertically in a row are refused by the gate.
    fig_row, (left, right) = plt.subplots(1, 2, figsize=(8.0, 4.0))
    for ax in (left, right):
        ax.plot([0.0, 1.0], [0.0, 1.0])
    fig_row.subplots_adjust(left=0.12, right=0.96, top=0.80, bottom=0.16, wspace=0.3)
    left.text(-0.10, 1.03, "a", transform=left.transAxes, fontweight="bold", fontsize=14)
    right.text(-0.10, 1.16, "b", transform=right.transAxes, fontweight="bold", fontsize=14)
    hits_row = panel_letters_misaligned(fig_row)
    assert hits_row and "same row drift vertically" in hits_row[0], hits_row
    with pytest.raises(AssertionError, match="panel_letters_misaligned"):
        assert_clean(fig_row)
    plt.close(fig_row)

    # Hand-placed letters drifting horizontally down a column are refused by the gate.
    fig_col, (top, bot) = plt.subplots(2, 1, figsize=(6.0, 7.0))
    for ax in (top, bot):
        ax.plot([0.0, 1.0], [0.0, 1.0])
    fig_col.subplots_adjust(left=0.22, right=0.95, top=0.90, bottom=0.10, hspace=0.35)
    top.text(-0.04, 1.04, "A", transform=top.transAxes, fontweight="bold", fontsize=14)
    bot.text(-0.22, 1.04, "B", transform=bot.transAxes, fontweight="bold", fontsize=14)
    hits_col = panel_letters_misaligned(fig_col)
    assert hits_col and "same column drift horizontally" in hits_col[0], hits_col
    with pytest.raises(AssertionError, match="panel_letters_misaligned"):
        assert_clean(fig_col)
    plt.close(fig_col)
