import itertools

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from ogviz.layout.ticks import MINUS, format_value, round_ticks, value_ticks


def test_exactly_the_requested_number_of_ticks():
    """A tick count that changes between panels of one figure reads as an error."""
    for low, high in [(-6.9, 1.2), (0.0, 1.0), (1150.0, 1400.0), (-1e-9, 3e-9)]:
        assert len(round_ticks(low, high, 4)) == 4


def test_ticks_are_round_and_evenly_stepped():
    ticks = round_ticks(-6.9, 1.2, 4)
    steps = {round(b - a, 9) for a, b in itertools.pairwise(ticks)}
    assert len(steps) == 1
    assert all(abs(t / next(iter(steps)) - round(t / next(iter(steps)))) < 1e-9 for t in ticks)


def test_ticks_stay_inside_the_axis():
    low, high = -6.9, 1.2
    assert all(low <= t <= high for t in round_ticks(low, high, 4))


def test_a_display_scale_converts_the_unit_without_touching_the_datum():
    """A quantity stored in ppm and written in ppb. Without this an axis labelled "ppb" carries
    -0.002 and a printed mean reads "-0.00" — right number, wrong figure."""
    assert format_value(-0.00250, scale=1e3, decimals=2) == f"{MINUS}2.50"
    # unscaled, the label carries nothing
    assert format_value(-0.00250, decimals=2) == f"{MINUS}0.00"


def test_thousands_separator_is_available_for_large_units():
    assert format_value(4200.4, decimals=0, thousands_separator=True) == "4,200"


def test_a_zero_tick_never_prints_as_minus_zero():
    """Float sign at an exact zero. A rounded-away small negative KEEPS its sign, though —
    turning -0.00141 into "0" would hide it."""
    assert format_value(-0.0, decimals=0) == "0"
    assert format_value(-0.00250, decimals=2) == f"{MINUS}0.00"


def test_value_ticks_labels_the_axis_in_display_units():
    _fig, ax = plt.subplots()
    ax.set_ylim(-0.0069, 0.0012)
    positions = value_ticks(ax, count=4, scale=1e3)
    labels = [t.get_text() for t in ax.get_yticklabels()]
    assert labels == [f"{MINUS}6", f"{MINUS}4", f"{MINUS}2", "0"]
    assert positions[0] == pytest.approx(-0.006)


def value_ticks_labels(ax):
    return ax.get_xticklabels()


def test_value_ticks_follows_the_orientation():
    _fig, ax = plt.subplots()
    ax.set_xlim(0.0, 10.0)
    value_ticks(ax, count=3, orientation="horizontal")
    labels = [t.get_text() for t in value_ticks_labels(ax)]
    assert labels == ["3", "6", "9"], "the largest round step that fits wins"


def test_a_thousand_and_up_is_grouped_by_default() -> None:
    """The house rule: from 1000 a number is grouped, because an ungrouped 1200000 is counted."""
    from ogviz.layout.ticks import MINUS, format_value

    assert format_value(1000.0) == "1,000"
    assert format_value(1200000.0) == "1,200,000"
    # Grouped AND typeset: the sign is the typographic minus, not a hyphen.
    assert format_value(-45678.0) == f"{MINUS}45,678"


def test_below_a_thousand_the_grouping_rule_changes_nothing() -> None:
    from ogviz.layout.ticks import format_value

    assert format_value(999.0) == "999"
    assert format_value(0.55) == "0.55"


def test_a_trailing_zero_nobody_measured_is_dropped() -> None:
    """`auto_decimals` aims at three significant figures, so 0.55 asks for three decimals.

    The third is a zero the value does not carry, and "0.550" claims a precision to the thousandth
    that was never measured.
    """
    from ogviz.layout.ticks import format_value

    assert format_value(0.55) == "0.55"
    assert format_value(1.0) == "1"
    assert format_value(0.0887) == "0.0887", "a digit that IS measured stays"


def test_a_stated_decimal_count_is_a_stated_precision_and_is_kept() -> None:
    """A row states its count once for the whole row, and the padding is what makes it a row.

    Stripping per value would leave "1" beside "2.5" and the two would read as two different
    measurements — which is the thing a shared format exists to prevent.
    """
    from ogviz.layout.ticks import format_value

    assert [format_value(value, decimals=2) for value in (1.0, 2.5, 0.55)] == [
        "1.00",
        "2.50",
        "0.55",
    ]


def test_grouping_can_be_turned_off_for_a_number_that_is_not_a_quantity() -> None:
    """A year, an identifier, a part number: grouping those is wrong and the caller knows which."""
    from ogviz.layout.ticks import format_value

    assert format_value(2026.0, decimals=0, thousands_separator=False) == "2026"


def test_a_reach_below_what_was_drawn_is_reported() -> None:
    """`data_high` was REQUIRED before it gained a default, so callers written against that
    signature still pass it and silently keep the behaviour the default was added to replace.

    A deprecation on the argument would be wrong — `align_ticks` passes it to trim against a whole
    grid's marks — so the defect itself is what is checked: a value below the drawn extent, which
    is what passing the data maximum produces.
    """
    import warnings

    import numpy as np

    from ogviz.layout import ticks_over_data
    from ogviz.layout.axis import drawn_value_extent
    from ogviz.panels import group_violins

    _fig, ax = plt.subplots(figsize=(7.0, 8.0))
    group_violins(ax, [(0.0, np.random.default_rng(0).normal(size=80), "#E8A838", "#B97C10")])
    reach = drawn_value_extent(ax)[1]

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        ticks_over_data(ax, reach - 0.6)
    assert caught and "reach" in str(caught[0].message)

    with warnings.catch_warnings(record=True) as quiet:
        warnings.simplefilter("always")
        ticks_over_data(ax, reach)  # what `align_ticks` legitimately passes
    assert not quiet, "a reach measured across panels must not be warned about"


def test_a_signed_value_keeps_the_typographic_minus() -> None:
    """The reason `signed=` exists at all: the obvious hand-rolled version breaks the minus rule.

    A caller wanting a leading plus reaches for `f"{v:+.2f}"`, which emits an ASCII hyphen for
    negatives — and `one_minus_sign` then reports the figure for carrying two different glyphs for
    one sign. That had already happened in a consumer's figure.
    """
    from ogviz.layout.ticks import MINUS, format_value
    from ogviz.qc.typography import CANDIDATE_MINUS

    assert format_value(1.5, signed=True) == "+1.5"
    assert format_value(-1.5, signed=True) == f"{MINUS}1.5"
    assert format_value(0.0, signed=True) == "0", "a zero has no direction to claim"
    assert format_value(-0.0, signed=True) == "0"
    for value in (2.5, -2.5, 0.0):
        assert not CANDIDATE_MINUS.search(format_value(value, signed=True))


def test_a_corner_that_is_not_a_doubled_zero_keeps_its_label() -> None:
    """The other branch of `settle_corner_tick`, and the reason it is not simply "drop the first".

    Only a corner where BOTH axes read zero is redundant. When one of them does not — here the
    frequency-like axis starts at 100 — the first x label is still information, so it is moved
    rather than removed: left-aligning it puts it fully inside the panel, where a centred label
    would have hung half-way into the y labels' column.
    """
    import matplotlib.pyplot as plt

    from ogviz.layout.ticks import settle_corner_tick

    fig, ax = plt.subplots()
    ax.set_xlim(0.0, 2.0)
    ax.set_ylim(100.0, 400.0)
    fig.canvas.draw()

    assert settle_corner_tick(ax), "the corner was settled"
    labels = [label.get_text() for label in ax.get_xticklabels()]
    assert labels[0].strip(), "the first x label survives, having nothing to duplicate"
    assert ax.get_xticklabels()[0].get_horizontalalignment() == "left"
    plt.close(fig)


def test_a_row_takes_its_decimals_from_its_largest_nonzero_finite_value() -> None:
    """Three spellings existed across bars, violins and split, and a row containing a zero got a
    different answer from each."""
    from ogviz.layout.ticks import auto_decimals, row_decimals

    assert row_decimals([0.0, 0.004]) == auto_decimals(0.004)
    assert row_decimals([float("nan"), 0.0]) == auto_decimals(1.0)
    assert row_decimals([0.004], scale=1000.0) == auto_decimals(4.0)


def test_a_negative_decimals_count_is_refused_by_name() -> None:
    """It reached a format spec as `.-1f`, whose error names the spec and not the argument."""
    with pytest.raises(AssertionError, match="non-negative decimals"):
        format_value(1.5, decimals=-1)


def test_the_corner_rule_reads_the_lowest_tick_not_the_first_one_set() -> None:
    """`get_xticks` returns them in the order they were set, and `inside[0]` asked the wrong one."""
    from ogviz.layout.ticks import _lowest_tick_is_zero

    _fig, ax = plt.subplots()
    ax.set_xlim(0.0, 4.0)
    ax.set_xticks([2.0, 0.0, 4.0])  # a caller's own order: the lowest is not the first
    assert _lowest_tick_is_zero(ax, "x")

    ax.set_xticks([2.0, 1.0, 4.0])
    assert not _lowest_tick_is_zero(ax, "x")


def test_a_doubled_corner_zero_loses_the_x_axis_copy() -> None:
    """The branch that drops it: the only one that changes a LABEL rather than an alignment."""
    from ogviz.layout.ticks import settle_corner_tick

    _fig, ax = plt.subplots()
    ax.set_xlim(0.0, 2.0)
    ax.set_ylim(0.0, 50.0)
    ax.set_xticks([0.0, 1.0, 2.0])
    ax.set_yticks([0.0, 25.0, 50.0])
    assert settle_corner_tick(ax)
    printed = [label.get_text() for label in ax.get_xticklabels()]
    assert printed[0] == "", "the x axis's zero is the redundant one"
    assert any(text for text in printed[1:]), "every other x tick still states the scale"


def test_value_ticks_on_an_inverted_axis_keeps_the_inversion():
    """An inverted axis hands back its limits high-first, and `round_ticks` refused that span.

    Depth, rank and reaction time all run downward by convention, so this is an ordinary axis to
    label — and `value_ticks` raised "round_ticks got an empty range" on it. The ticks are placed
    on the span in order; the axis keeps running the way the caller set it.
    """
    for orientation in ("vertical", "horizontal"):
        _fig, ax = plt.subplots()
        ax.plot([0.0, 10.0], [0.0, 10.0])
        if orientation == "vertical":
            ax.invert_yaxis()
            limits = ax.get_ylim
        else:
            ax.invert_xaxis()
            limits = ax.get_xlim
        before = limits()
        assert before[0] > before[1], "premise: the limits really do come back high-first"

        ticks = value_ticks(ax, count=4, orientation=orientation)
        assert len(ticks) == 4
        assert all(min(before) < tick < max(before) for tick in ticks)
        assert limits() == before, "still inverted, and not moved"
        plt.close(_fig)


@pytest.mark.parametrize(
    ("text", "grouped"),
    [
        ("10000", "10,000"),
        (f"{MINUS}15000", f"{MINUS}15,000"),
        ("1200000", "1,200,000"),
        ("12,000", "12,000"),  # already grouped
        ("2024", "2024"),  # could be a year
        ("sub-1007", "sub-1007"),  # an identifier's digits
        ("1234.5", "1234.5"),  # a decimal is the check's to leave alone, so it is left alone here
        ("12000.5", "12000.5"),  # and a longer one is not matched at a shorter run inside it
        ("50%", "50%"),
        ("0.25", "0.25"),
    ],
)
def test_group_thousands_changes_exactly_what_the_check_reports(text, grouped) -> None:
    """The formatter and `ungrouped_thousands` read one set of patterns, so what the check accepts
    comes back identical and what it reports comes back grouped."""
    from ogviz.layout.ticks import UNGROUPED, group_thousands

    assert group_thousands(text) == grouped
    assert not [m for m in UNGROUPED.finditer(grouped) if len(m.group(0)) > 4]


def _large_panels():
    import numpy as np

    from ogviz import bar_panel, group_violins, line_panel, spectrogram
    from ogviz.panels.bars import Series
    from ogviz.panels.lines import Line

    rng = np.random.default_rng(0)

    def bars(ax):
        bar_panel(ax, [Series("s", [12000.0, 15000.0, 17000.0], "#4A6136")], ["a", "b", "c"])

    def violins(ax):
        group_violins(
            ax,
            [
                (0.0, rng.normal(20000.0, 2000.0, 40), "#E8A838", "#B97C10"),
                (1.0, rng.normal(24000.0, 2000.0, 40), "#7C9A6E", "#4A6136"),
            ],
        )

    def lines(ax):
        line_panel(
            ax, [Line(label="a", x=[0, 1, 2], y=[10000.0, 30000.0, 50000.0], color="#2E7CE0")]
        )

    def spectrum(ax):
        spectrogram(
            ax,
            rng.random((30, 60)),
            times=np.linspace(0.0, 3600.0, 60),
            frequencies=np.linspace(0.0, 50.0, 30),
        )

    return {"bars": bars, "violins": violins, "lines": lines, "spectrogram": spectrum}


@pytest.mark.parametrize("name", ["bars", "violins", "lines", "spectrogram"])
def test_a_panel_of_large_values_is_not_refused_for_its_own_ticks(name) -> None:
    """The panels left matplotlib's default formatter on the axis, which prints 10000, and this
    package's gate refused them for ticks the caller never wrote.

    The premise is asserted: the same axis handed back to the plain default formatter IS refused,
    so the clean result is the grouping's doing and not data that happened to tick below 1,000.
    """
    from matplotlib.ticker import ScalarFormatter

    from ogviz.qc import ungrouped_thousands

    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    _large_panels()[name](ax)
    assert not ungrouped_thousands(fig)

    axis = ax.xaxis if name == "spectrogram" else ax.yaxis
    labels = [label.get_text() for label in axis.get_ticklabels()]
    axis.set_major_formatter(ScalarFormatter())
    axis.set_ticks(axis.get_ticklocs())
    fig.canvas.draw()
    assert ungrouped_thousands(fig), f"premise: {labels} would have been refused ungrouped"
    plt.close(fig)


def test_grouping_leaves_a_callers_formatter_and_small_ticks_alone() -> None:
    """Only matplotlib's untouched default is changed, it keeps its settings, and a tick below
    1,000 prints exactly what matplotlib would have printed."""
    from matplotlib.ticker import FuncFormatter, ScalarFormatter

    from ogviz.layout.ticks import grouped_ticks

    fig, (own, small) = plt.subplots(1, 2)
    mine = FuncFormatter(lambda value, _pos: f"<{value:g}>")
    own.yaxis.set_major_formatter(mine)
    assert not grouped_ticks(own, "y")
    assert own.yaxis.get_major_formatter() is mine

    small.plot([0.0, 1.0], [-0.5, 750.0])
    fig.canvas.draw()
    before = [label.get_text() for label in small.get_yticklabels()]
    assert grouped_ticks(small, "y")
    assert not grouped_ticks(small, "y"), "a second call finds it already grouped"
    fig.canvas.draw()
    assert [label.get_text() for label in small.get_yticklabels()] == before
    # matplotlib refuses `ticklabel_format` on anything that is not a ScalarFormatter, so a caller
    # adjusting the notation after a panel must still be able to.
    assert isinstance(small.yaxis.get_major_formatter(), ScalarFormatter)
    small.ticklabel_format(axis="y", style="sci", scilimits=(0, 0))
    plt.close(fig)


@pytest.mark.parametrize(
    ("value", "kwargs", "expected"),
    [
        (0.0, {}, "0"),
        (-0.0, {}, "0"),
        (250.0, {}, "250"),
        (1500.0, {}, "1.5k"),
        (50_000.0, {}, "50k"),
        (200e9, {}, "200G"),
        (1e12, {}, "1T"),
        (10e12, {}, "10T"),
        (2.5e15, {}, "2.5P"),
        (-200e9, {}, f"{MINUS}200G"),
        (999.9, {"decimals": 0}, "1k"),
        (999.9e9, {"decimals": 0}, "1T"),
        (200e3, {"unit": "Hz"}, "200kHz"),
    ],
)
def test_format_si_covers_tiers_signs_and_promotion(value, kwargs, expected) -> None:
    from ogviz.layout.ticks import format_si

    assert format_si(value, **kwargs) == expected


def test_si_percent_and_multiplier_tick_formatters() -> None:
    from ogviz.layout.ticks import multiplier_ticks, percent_ticks, si_ticks

    fig, (ax_si, ax_pct, ax_mul) = plt.subplots(1, 3, figsize=(12.0, 4.0))
    ax_si.set_xlim(0.0, 1e12)
    ax_si.set_xticks([0.0, 200e9, 600e9, 1e12])
    si_ticks(ax_si, axis="x")

    ax_pct.set_ylim(0.001, 1.0)
    ax_pct.set_yticks([0.001, 0.01, 0.1, 1.0])
    percent_ticks(ax_pct, axis="y", fraction=True)

    ax_mul.set_ylim(0.0, 15.0)
    ax_mul.set_yticks([1.0, 5.0, 10.0, 15.0])
    multiplier_ticks(ax_mul, axis="y")

    fig.canvas.draw()
    assert [t.get_text() for t in ax_si.get_xticklabels()] == ["0", "200G", "600G", "1T"]
    assert [t.get_text() for t in ax_pct.get_yticklabels()] == ["0.1%", "1%", "10%", "100%"]
    assert [t.get_text() for t in ax_mul.get_yticklabels()] == [
        "1\u00d7",
        "5\u00d7",
        "10\u00d7",
        "15\u00d7",
    ]
    plt.close(fig)
