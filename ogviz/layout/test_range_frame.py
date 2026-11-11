"""The value spine ends where the scale ends: `bound_value_spines`, which `save` runs."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np

from ogviz import Series, bar_panel, bound_value_spines, group_violins, settle


def _violins(orientation: str = "vertical"):
    rng = np.random.default_rng(5)
    groups = [
        (0.0, rng.normal(3.0, 0.7, 40), "#E8A838", "#B97C10"),
        (1.0, rng.normal(3.8, 0.7, 40), "#7C9A6E", "#4A6136"),
    ]
    fig, ax = plt.subplots(figsize=(7.0, 7.0))
    group_violins(ax, groups, comparisons=[(0.0, 1.0, 0.01)], orientation=orientation)  # type: ignore[arg-type]
    fig.canvas.draw()
    return fig, ax, max(float(values.max()) for _x, values, _f, _e in groups)


def test_the_spine_stops_below_the_bracket_room_and_reaches_the_data() -> None:
    fig, ax, reach = _violins()
    low, high = ax.get_ylim()
    assert ax.spines["left"].get_bounds() is None, "the premise: nothing has bounded it yet"
    assert bound_value_spines(fig), "a panel holding bracket headroom should have been trimmed"
    start, end = ax.spines["left"].get_bounds()
    assert start == low, "the low end stays joined to the category axis"
    assert reach - 1e-9 <= end < high, f"ends at {end}; data reaches {reach}, the axis {high}"
    assert end >= max(tick for tick in ax.get_yticks() if tick <= high)


def test_a_horizontal_panel_bounds_its_bottom_spine() -> None:
    fig, ax, reach = _violins("horizontal")
    bound_value_spines(fig)
    assert ax.spines["left"].get_bounds() is None, "the category spine is left whole"
    _start, end = ax.spines["bottom"].get_bounds()
    assert reach - 1e-9 <= end < ax.get_xlim()[1]


def test_a_second_pass_moves_nothing_and_a_callers_bounds_stand() -> None:
    fig, _ax, _reach = _violins()
    settle(fig)
    assert settle(fig) == []

    fig, ax, _reach = _violins()
    ax.spines["left"].set_bounds(0.0, 1.0)
    assert bound_value_spines(fig) == []
    assert ax.spines["left"].get_bounds() == (0.0, 1.0)


def test_a_panel_this_package_did_not_draw_and_a_full_axis_are_left_alone() -> None:
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    ax.set_ylim(0, 5)
    assert bound_value_spines(fig) == []

    fig, ax = plt.subplots(figsize=(7.0, 5.0))
    bar_panel(ax, [Series("s", [0.2, 0.9, 1.0], "#7C9A6E")], ["a", "b", "c"], show_values=False)
    ax.set_ylim(0.0, 1.0)
    fig.canvas.draw()
    assert bound_value_spines(fig) == [], "the bars reach the top of the axis; nothing to trim"
