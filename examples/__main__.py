"""Render every example into `examples/out/`. Run with `uv run python -m examples`.

Each function below is one figure and is meant to be read as much as run: it is the shortest
call that produces the thing, so a reader can see what the library does and what stays theirs.
Colours, statistics and units are always the caller's.
"""

from __future__ import annotations

import contextlib
import io
import runpy
import shutil
import tempfile
from pathlib import Path

import matplotlib

# Pinned BEFORE pyplot is imported, and this is not a formality. The committed gallery is a
# reproducibility claim — the whole point of `svg.hashsalt` and of dropping the date stamp — and a
# backend is part of what a figure is rendered by. On a Mac with a display, matplotlib picks
# `macosx`, which lays text out differently from `Agg`: the violin panel that stood at slot 06 came
# out with SEVEN y-ticks under `macosx` and FOUR under `Agg`, from identical code and identical
# data, because the text metrics moved the axis limits enough to change what the locator chose.
#
# Every test runs under `Agg`. So without this line the gallery was rendered by something the suite
# never exercises, and could not be reproduced on a headless machine or in CI.
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex
from matplotlib.ticker import FixedLocator, FuncFormatter, LogLocator, NullFormatter
from scipy.stats import t as t_distribution

from examples.data import (
    ARM_LABELS,
    BENCHMARK_ARMS,
    BENCHMARK_GROUPS,
    BENCHMARK_METRICS,
    BLOCKS,
    COHORT,
    CONDITION_TINTS,
    CONDITIONS,
    CONTROL,
    CONTROL_EDGE,
    DOMAINS,
    FORMATIONS,
    LEAGUE_AVERAGE_XG,
    LOAD_LEVELS,
    METRICS,
    PROTOCOL_STAGES,
    REGIMES,
    SESSION_CONDITIONS,
    SPECTRAL_BANDS,
    SYSTEMS,
    TREATED,
    TREATED_EDGE,
    benchmark_scores,
    concentration_ppm,
    condition_measures,
    correlation_with_interval,
    coupled_variables,
    domain_profile,
    effort_ladders,
    epoch_timecourse,
    expected_goals,
    heart_rate_spectra,
    large_magnitudes,
    metric_grid,
    paired_sensors,
    regime_responses,
    repeated_session,
    skewed_groups,
    stage_endpoints,
    synthetic_quantitative_slices,
    synthetic_segmentation_cases,
    two_groups,
)
from ogviz import (
    DARK_CANVAS,
    DARK_INK,
    DARK_MUTED_INK,
    INK,
    LARGE_AXIS_TEXT,
    MUTED_INK,
    REFERENCE,
    SEG_FALSE_ALARM,
    SEG_FOUND,
    SEG_MISSED,
    SERIES,
    SMALL_AXIS_TEXT,
    TEMPLATE_AXIS_TEXT,
    Arm,
    Band,
    Cell,
    Cloud,
    Contour,
    Estimate,
    FigureCanvas,
    Leg,
    Line,
    Phase,
    Row,
    Series,
    Strand,
    align_ticks,
    band_panel,
    bar_panel,
    baseline,
    benchmark_panel,
    bracket_stack,
    broken_zero,
    caption,
    ceiling_ticks,
    color_scale,
    coupling_panels,
    crop_bounds,
    dark_style,
    effect_heatmap,
    error_bars,
    featured_grid,
    fit_titles,
    fit_under_header,
    format_value,
    group_violins,
    hairline_grid,
    identity_colors,
    intensity_window,
    label_band_ends,
    label_line_ends,
    label_rows,
    legend_pill,
    line_panel,
    mark_leaders,
    page_color,
    panel_letters,
    reference_line,
    reproducible_metadata,
    save,
    scale_ticks,
    scatter_panel,
    segmentation_overlay,
    series_colors,
    share_value_limits,
    slice_panel,
    slopegraph,
    spectrogram,
    split_violins,
    style_axis_text,
    table_panel,
    ticks_over_data,
    tint,
    titled,
    use_house_style,
    value_floor,
    value_ticks,
    venue_style,
    wrap_to_panel,
    zero_baseline,
)
from ogviz.layout.ticks import typeset
from ogviz.panels.lines import MUTED_SERIES
from ogviz.tags import mark
from ogviz.units import to_points

OUT = Path(__file__).parent / "out"
_LAST_STEM: str | None = None


def render(fig, name: str) -> None:
    """Write the example as both a raster and a vector.

    The README links the PNG. GitHub renders a clicked SVG at its intrinsic size — 1188 pt across
    for these — which lands smaller and softer than the same figure at 200 dpi, where the PNG is
    3300 px across. The SVG is kept beside it for anyone who wants to zoom without limit or read
    the coordinates.

    They cannot drift apart: one call writes both, so a regenerated example regenerates the pair.
    """
    global _LAST_STEM
    save(fig, OUT, name, formats=("png", "svg"), dpi=200)
    _LAST_STEM = name


def quickstart() -> None:
    """Plate 00: the README's first code block, run exactly as a reader would paste it.

    The file writes `figures/accuracy.*` relative to where it is run, as the README says it does,
    so it runs in a scratch folder and the pair is copied here under the gallery's numbering.
    """
    global _LAST_STEM
    script = Path(__file__).parent / "quickstart.py"
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        with contextlib.chdir(scratch):
            runpy.run_path(str(script), run_name="__main__")
        for written in sorted(Path(scratch, "figures").iterdir()):
            shutil.copyfile(written, OUT / f"00_quickstart{written.suffix}")
    _LAST_STEM = "00_quickstart"


def _groups(data: dict[str, np.ndarray]) -> list[tuple[float, np.ndarray, str, str]]:
    return [
        (0.0, data["control"], CONDITION_TINTS[0], page_color()),
        (1.0, data["treated"], CONDITION_TINTS[2], page_color()),
    ]


ALPHA = 0.05
# Big enough that a star reads as a mark rather than as punctuation. The house default is sized for
# a single panel; a grid cell is a fraction of the page, and the same point size in a cell that is
# half the width is half the apparent size to the reader.
GRID_STAR_SIZE = 26.0


def _significant(tests, seat) -> list[tuple[float, float, float]]:
    """Only the comparisons that cleared `ALPHA`, positioned for `group_violins`.

    A BRACKET IS DRAWN WHEN THERE IS SOMETHING TO SAY. `bracket_stack` will happily label a null
    result "n.s.", and that is the right behaviour for a caller who wants it — a two-group panel
    reporting one planned comparison should say the comparison was made and failed. But a grid
    stacks three of them per cell, and a cell whose three brackets all read "n.s." spends its whole
    headroom announcing an absence: the reader gets three lines, three labels and a taller axis in
    exchange for nothing, and the panels that DO have a finding are pushed down to match.

    The cost is that a missing bracket is ambiguous between "tested and null" and "never tested",
    so the figure has to say which — both grids state the rule in their subtitle. That is one line
    for the whole figure against three labels per cell.
    """
    return [(seat[a], seat[b], p) for a, b, p in tests if p < ALPHA]


def _ticks(ax, data: dict[str, np.ndarray]) -> None:
    """The group names, large and bold, and the title that says what they are groups of."""
    ax.set_xticks([0, 1])
    ax.set_xticklabels(
        [f"Control\nn={len(data['control'])}", f"Treated\nn={len(data['treated'])}"],
        fontsize=LARGE_AXIS_TEXT.category_tick,
        fontweight="bold",
    )
    ax.tick_params(axis="x", length=0)
    style_axis_text(ax, "Group", text=LARGE_AXIS_TEXT, ticks=False)


def two_group_violin() -> None:
    """The whole panel in one call: bodies, dots, IQR, mean line, median dot, means, bracket."""
    data = two_groups()
    fig, ax = plt.subplots(figsize=(7.6, 8.0))
    group_violins(
        ax,
        _groups(data),
        comparisons=[(0.0, 1.0, 0.004)],
        point_kwargs={"size": 64.0, "edge_width": 0.55},
    )
    ax.set_ylabel("Measurement (units)", fontsize=18, fontweight="bold", labelpad=8)
    _ticks(ax, data)
    header_bottom = titled(
        fig,
        "Two groups",
        subtitle="invented sample; body, dots, IQR, mean, bracket",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "01_two_group_violin")


def blocks_and_conditions() -> None:
    """Six ordered blocks (descriptive) beside three pooled conditions on one shared y-scale."""
    blocks, pooled, tests = repeated_session()
    subject = identity_colors(COHORT)
    tint_of = dict(zip(SESSION_CONDITIONS, CONDITION_TINTS, strict=True))
    seat = {cond: float(index) for index, cond in enumerate(SESSION_CONDITIONS)}

    fig, (left, right) = plt.subplots(
        1, 2, figsize=(14.4, 6.5), gridspec_kw={"width_ratios": [1.28, 1.0], "wspace": 0.16}
    )
    group_violins(
        left,
        [
            (float(i), vals, tint_of[cond], page_color())
            for i, (_bid, cond, vals) in enumerate(blocks)
        ],
        point_colors=[subject] * len(blocks),
        point_kwargs={"size": 52.0, "edge_width": 0.5},
        categories=[cond for _bid, cond, _vals in blocks],
        category_fontsize=15,
        mean_fontsize=15,
        mean_weight="normal",
    )
    group_violins(
        right,
        [(seat[cond], pooled[cond], tint_of[cond], page_color()) for cond in SESSION_CONDITIONS],
        comparisons=_significant(tests, seat),
        point_colors=[subject] * len(SESSION_CONDITIONS),
        point_kwargs={"size": 68.0, "edge_width": 0.5},
        categories=list(SESSION_CONDITIONS),
        category_fontsize=15,
        mean_fontsize=15,
        mean_weight="normal",
    )
    share_value_limits([left, right], label_edge=False)
    for ax in (left, right):
        for label in ax.get_xticklabels():
            label.set_fontweight("bold")
    left.set_title("Presentation blocks (descriptive)", fontsize=17, fontweight="bold", pad=12)
    right.set_title("Pooled conditions", fontsize=17, fontweight="bold", pad=12)
    left.set_ylabel("Response index (units)", fontsize=17, fontweight="bold", labelpad=8)
    style_axis_text(left, "Blocks (presentation order)", ticks=False)
    style_axis_text(right, "Condition", ticks=False)
    header_bottom = titled(
        fig,
        "Ordered blocks beside pooled conditions",
        subtitle=(
            f"invented cohort (n = {COHORT}); each dot colour tracks one participant "
            "across all nine violins"
        ),
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    panel_letters([left, right], letters="ab")
    render(fig, "21_blocks_and_conditions")


def display_units() -> None:
    """A stored unit that differs from the printed unit: axis ticks and printed means agree."""
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 7.0))
    for ax, (scale, thousands, label, decimals, values) in zip(
        axes,
        [
            (1e3, False, "Concentration (ppb)", 2, concentration_ppm()),
            (1.0, True, "Relaxation time (ms)", 0, large_magnitudes()),
        ],
        strict=True,
    ):
        group_violins(
            ax,
            _groups(values),
            comparisons=[(0.0, 1.0, 0.02)],
            point_kwargs={"size": 48.0, "edge_width": 0.55},
            display_scale=scale,
            thousands_separator=thousands,
            mean_decimals=decimals,
        )
        value_ticks(ax, count=5, scale=scale, thousands_separator=thousands)
        ticks_over_data(ax)
        ax.set_ylabel(label, fontsize=17, fontweight="bold", labelpad=8)
        _ticks(ax, values)
    header_bottom = titled(
        fig,
        "Stored units are not printed units",
        subtitle="invented samples; stored in ppm, drawn in ppb — axis and means agree",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "02_display_units")


def power_spectrum() -> None:
    """A power spectral density: three conditions on log-log, with a 95% CI around each.

    The companion to the spectrogram at the end of the gallery — the same measurement with time
    integrated out, which is the form most spectra are actually reported in.

    THE SERIES PALETTE, NOT THE CONDITION TINTS, and the difference is the whole colour argument in
    one figure. A condition grid may keep a pair that collapses under a deficiency, because every
    violin sits over its own labelled tick and nothing is identified by colour alone. This panel
    names its conditions in a LEGEND, so colour is the only key a reader has — and the gate refused
    the condition tints here for exactly that reason. `series_colors` is the palette that was
    checked with `indistinguishable_series` for this case.

    The ribbon is a 95% CI OF THE MEAN, and the subtitle says so because the alternative is a
    different claim, not a different style: a 95% interval across subjects is wider by the root of
    n — about five times, here — and a reader who takes one for the other draws the opposite
    conclusion about whether the conditions differ. Computed in log power, since the spectra are
    log-normal and an interval built on the raw values would run negative at the quiet end.
    """
    frequencies, spectra = heart_rate_spectra()
    palette = series_colors(3)
    # DERIVED from the cohort, not written out: the subtitle's n, the t multiplier and the
    # root-of-n factor above all said 24 subjects after `COHORT` had moved to 26. Three numbers
    # that have to agree with one constant are three numbers to compute from it.
    cohort = next(iter(spectra.values())).shape[0]
    t_multiplier = float(t_distribution.ppf(0.975, cohort - 1))
    fig, ax = plt.subplots(figsize=(11.5, 6.8))

    for label, low, high, tone in SPECTRAL_BANDS:
        # Tagged as a backdrop, or the gate reads a band's own name as a label sitting on a mark.
        band = ax.axvspan(low, high, color=tone, alpha=0.085, lw=0, zorder=0)
        mark(band, "backdrop")
        edge = ax.axvline(low, color=tone, alpha=0.35, lw=1.0, zorder=1)
        mark(edge, "backdrop")
        ax.text(
            np.sqrt(low * high),  # the midpoint of a log axis is the GEOMETRIC mean
            0.965,
            label,
            transform=ax.get_xaxis_transform(),
            ha="center",
            va="top",
            fontsize=15,
            fontweight="bold",
            color=tone,
        )

    for (label, rows), color in zip(spectra.items(), palette, strict=True):
        logs = np.log(rows)
        middle = np.exp(logs.mean(axis=0))
        half = t_multiplier * logs.std(axis=0, ddof=1) / np.sqrt(rows.shape[0])
        # UNDER the frame: a ribbon that reaches the left limit is drawn over the spine, and the
        # gate reports a buried axis. The line stays above it.
        ax.fill_between(
            frequencies,
            middle * np.exp(-half),
            middle * np.exp(half),
            color=color,
            alpha=0.25,
            lw=0,
            zorder=2,
        )
        ax.plot(frequencies, middle, color=color, lw=2.8, label=label, zorder=4)

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(frequencies[0], frequencies[-1])

    # THE AXIS HAS TO LOOK LOGARITHMIC, and two decades of bare powers of ten do not: with only
    # 10⁻² and 10⁻¹ labelled, the reader has two marks and no evidence of what happens between
    # them. So the decade ticks are joined by the 2x and 5x steps, LABELLED — 0.005, 0.01, 0.02,
    # 0.05, 0.1, 0.2, 0.5 — whose visibly UNEVEN spacing is the log structure made legible, and by
    # unlabelled minor ticks at every remaining multiple, which say the same thing at finer grain.
    # Plain decimals rather than scientific, because 5e-3 beside 10⁻² asks the reader to compare
    # a mantissa and an exponent at once. The axis label carries the word as well: a figure should
    # not depend on the reader inferring its scale from the tick spacing alone.
    decades_and_halves = (0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5)
    ax.xaxis.set_major_locator(FixedLocator(decades_and_halves))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _pos: typeset(f"{value:g}")))
    ax.xaxis.set_minor_locator(LogLocator(base=10.0, subs=tuple(np.arange(2, 10) * 0.1)))
    ax.xaxis.set_minor_formatter(NullFormatter())
    # The value axis is logarithmic too, and saying so on one axis and not the other reads as a
    # claim that they differ. Marks only — labelling both sets would crowd a panel this size.
    ax.yaxis.set_minor_locator(LogLocator(base=10.0, subs=tuple(np.arange(2, 10) * 0.1)))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.tick_params(axis="both", which="minor", length=3.5, width=0.9, color=MUTED_INK)
    ax.tick_params(axis="both", which="major", length=6.0, width=1.2)

    ax.set_xlabel("Frequency (Hz), log scale", fontsize=16, fontweight="bold", labelpad=8)
    ax.set_ylabel("Power (ms² per Hz), log scale", fontsize=16, fontweight="bold", labelpad=8)
    hairline_grid(ax, axis="y")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    legend_pill(ax, loc="lower left", fontsize=14)
    header_bottom = titled(
        fig,
        "Where the power sits",
        subtitle=(
            f"invented spectra, {cohort} subjects; the ribbon is a 95% CI of the geometric mean"
        ),
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "06_power_spectrum")


def grouped_bars() -> None:
    """Signed bars: a negative one grows downward, so its label goes below it."""
    profile = domain_profile()
    fig, ax = plt.subplots(figsize=(11.5, 6.4))
    bar_panel(
        ax,
        [
            Series("Control", profile["control"][0], CONTROL, profile["control"][1]),
            Series("Treated", profile["treated"][0], TREATED, profile["treated"][1]),
        ],
        list(DOMAINS),
    )
    ax.set_ylabel("Domain score (z)", fontsize=17, fontweight="bold")
    style_axis_text(ax, "Domain", text=LARGE_AXIS_TEXT)
    zero_baseline(ax)
    ax.legend(loc="upper left", ncol=2, frameon=False)
    header_bottom = titled(
        fig,
        "Grouped bars",
        subtitle="invented scores; value labels clear the whisker cap on the signed side",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "08_grouped_bars")


def bars_with_reference() -> None:
    """One series, per-bar colour, an asymmetric CI, and a level to compare against."""
    means, errors = expected_goals()
    fig, ax = plt.subplots(figsize=(9.0, 6.0))
    bar_panel(
        ax,
        [Series("xG", means, [REFERENCE, "#7B9BC4", "#4E7EBC", "#2E7CE0"], errors)],
        list(FORMATIONS),
        reference=(LEAGUE_AVERAGE_XG, "league average"),
        reference_side="right",
    )
    ax.set_ylabel("Expected goals per match", fontsize=17, fontweight="bold")
    style_axis_text(ax, "Formation", text=LARGE_AXIS_TEXT)
    ax.set_ylim(0, 2.15)
    header_bottom = titled(
        fig,
        "Expected goals by formation",
        subtitle="invented numbers; the label masks the reference line it crosses",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "07_bars_with_reference")


def horizontal() -> None:
    """Category names too long to sit under a tick: the case horizontal orientation exists for."""
    profile = domain_profile()
    names = [
        "autonomic burden",
        "sleep disturbance",
        "cognitive complaint",
        "post-exertional malaise",
        "pain interference",
    ]
    fig, (left, right) = plt.subplots(1, 2, figsize=(18.5, 6.4))
    group_violins(
        left, _groups(skewed_groups()), comparisons=[(0.0, 1.0, 0.004)], orientation="horizontal"
    )
    left.set_yticks([0, 1])
    left.set_yticklabels(["Control", "Treated"], fontweight="bold")
    style_axis_text(left, "Group")
    left.set_xlabel("Measurement (units)", fontsize=16, fontweight="bold")
    bar_panel(
        right,
        [
            Series("Control", profile["control"][0], CONTROL, profile["control"][1]),
            Series("Treated", profile["treated"][0], TREATED, profile["treated"][1]),
        ],
        names,
        orientation="horizontal",
    )
    # Room on the left: a negative bar's label sits at its left end, which is where the category
    # labels are. Without the margin they touch, and the QC gate says so.
    right.set_xlim(right.get_xlim()[0] * 1.45, right.get_xlim()[1])
    right.set_xlabel("Domain score (z)", fontsize=16, fontweight="bold")
    style_axis_text(right, "Domain")
    right.axvline(0.0, color=INK, lw=2.0, zorder=4)  # the same value, said by name
    right.legend(loc="lower right", frameon=False, bbox_to_anchor=(1.0, -0.26), ncol=2)
    titled(
        fig,
        "Laid on their side",
        subtitle="invented scores; orientation='horizontal' on any mark or panel",
    )
    fig.subplots_adjust(top=0.82, bottom=0.17, left=0.09, right=0.985, wspace=0.72)
    render(fig, "10_horizontal")


def split_violin_pair() -> None:
    """Two measurements of the same thing per category, back to back on a shared spine."""
    first, second = paired_sensors()
    fig, ax = plt.subplots(figsize=(13.0, 6.6))
    split_violins(
        ax,
        list(BLOCKS),
        first,
        second,
        left_color=SERIES[0],
        right_color=SERIES[1],
        mean_decimals=1,
        labels=("Sensor A", "Sensor B"),
        mean_weight="normal",
        mean_color=INK,
    )
    ax.set_ylabel("Interval (ms)", fontsize=17, fontweight="bold")
    style_axis_text(ax, "Block", text=LARGE_AXIS_TEXT)
    baseline(ax)
    header_bottom = titled(
        fig,
        "The same quantity, measured two ways",
        subtitle="invented pairs on a shared spine, so agreement looks like agreement",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "05_split_violins")


def _size_that_fits(ax, labels, *, slots: int, largest: float = 11.0) -> float:
    """The largest type size at which every label's longest WORD fits the width of one slot.

    `wrap_to_panel` breaks at spaces, so it cannot help a one-word name — and a category axis is
    mostly one-word names. This asks the other question: a word cannot be broken, so how big may it
    be set? Measured against the panel as rendered, so the answer follows whichever font resolved
    rather than the one the author happened to have installed.
    """
    from ogviz.layout.caption import longest_unbreakable

    slot = to_points(ax.get_window_extent().width / slots, fig=ax.get_figure(root=True))
    for size in (largest, 10.0, 9.0, 8.0, 7.0):
        if all(longest_unbreakable(label, size) <= slot * 0.94 for label in labels):
            return size
    return 7.0


def metric_grid_figure() -> None:
    """One panel per metric, every system in every panel: a benchmark table that can be read.

    Eight metrics as eight panels rather than eight columns, the same five systems in the same
    order and the same HUE in each, so a reader compares down a panel and across the grid without
    re-learning anything.

    COLOUR CARRIES TWO THINGS AT ONCE, which is the whole trick. Each system owns a hue, so it is
    recognisable in every panel; and within a panel the leader is drawn in that hue at full
    strength while everyone else is the same hue faded toward the page. So a system's bar changes
    saturation from panel to panel without ever changing colour, and "who won here" is answered
    before a reader has read a number. Four other things follow the same split — the leader's bar
    is outlined, its value, its name and its interval are set in the ink colour, and the rest are
    muted — because one signal repeated four ways survives a reader who is skimming.

    NONE OF IT IS SET BY HAND. `metric_grid` derives the leader from the values and the metric's own
    direction, so the marking cannot come to disagree with the bars — and it would disagree
    SILENTLY, since a saturated bar looks deliberate whichever one it is.

    TWO PANELS ARE ERRORS, where the shortest bar wins. That is why the direction is carried per
    metric rather than inferred, and it is the point of the figure: the system that wins those two
    is not the one that wins the six scores, which a single headline number would hide.
    """
    grid = metric_grid()
    hues = series_colors(len(SYSTEMS))
    fig, axes = plt.subplots(2, 4, figsize=(17.0, 8.6))
    for ax, (name, what, _lower) in zip(axes.flat, METRICS, strict=True):
        values, spread, lower_is_better, best = grid[name]
        # The leader at full strength, the rest of the same hue faded. `tint` blends toward the
        # page, so the pale form is derived from the hue rather than being a second colour that
        # would have to be re-chosen every time the first one changed.
        fills = [
            hue if index == best else tint(hue, strength=0.55) for index, hue in enumerate(hues)
        ]
        # SIZED TO THE SLOT, then wrapped inside it. Five names across a quarter-width panel
        # collide, and `wrap_to_panel` cannot help "Baseline" because there is nowhere to break one
        # word — so the type comes down until the longest UNBREAKABLE word fits the width one bar
        # actually gets. Measured, so it holds under whichever font resolves; the collision showed
        # up only under the pinned DejaVu, which is wider than the Arial this renders in locally.
        label_size = _size_that_fits(ax, SYSTEMS, slots=len(SYSTEMS))
        bar_panel(
            ax,
            [Series("", values, fills, spread)],
            [
                "\n".join(wrap_to_panel(ax, system, label_size, fraction=1.0 / len(SYSTEMS)))
                for system in SYSTEMS
            ],
            emphasis=best,  # the value label half of the marking, which the panel already does
            value_format="{:.3f}" if values.max() < 2.0 else "{:.2f}",
        )
        mark_leaders(ax, {best}, label_size=label_size)
        # The title wraps rather than shrinks, because unlike a system name it has spaces in it:
        # "Boundary (mm) — lower better" ran 70 px past its panel under the pinned font.
        ax.set_title(
            "\n".join(wrap_to_panel(ax, f"{name} — {what}", 14.0)),
            fontsize=14,
            fontweight="bold",
            pad=10,
        )
        # THE SIX BOUNDED METRICS SHARE 0-1, the two error metrics do not. A score that cannot
        # exceed 1 should show that ceiling: it says how much room is left, and it puts 0.74 at the
        # same height in every panel that uses the same scale, which is the whole reason to draw a
        # grid rather than eight separate figures. An error in millimetres has no such bound and
        # would be crushed into the bottom tenth of a shared axis, so those two keep their own.
        # Keyed on the DIRECTION, not on whether the numbers happen to be under 1. Written the
        # obvious way first — `values.max() <= 1.0` — it caught the volume error, which is a
        # fraction rather than a bounded score, and crushed it into the bottom quarter of an axis
        # it has no reason to share. Nothing about a number says which kind it is.
        if not lower_is_better:
            ax.set_ylim(0.0, 1.06)
        # A FULL BOX, which the house style does not normally draw. Eight panels side by side
        # need their own edges: with only two spines the eye reads the grid as one field of bars
        # and a value near the top of a short panel looks taller than one near the top of a tall
        # one. The frame is what says each panel has its own scale.
        for side in ("top", "right"):
            ax.spines[side].set_visible(True)
            ax.spines[side].set_color(INK)
            ax.spines[side].set_linewidth(0.9)
        zero_baseline(ax)
        ax.tick_params(axis="y", labelsize=12.0)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _position: format_value(value)))
    # One title per column, on the bottom row: under the top row it would run into the panel titles
    # below. The tick labels keep the size `_size_that_fits` measured for them.
    for ax in axes[-1]:
        style_axis_text(ax, "System", ticks=False, text=SMALL_AXIS_TEXT)
    header_bottom = titled(
        fig,
        "Every metric, one panel each",
        subtitle=(
            "invented scores, 95% intervals; each system keeps its hue and a panel's leader "
            "is the saturated bar"
        ),
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "09_metric_grid")


def bar_template() -> None:
    """The benchmark template: two headline metrics large, six small, every method in every panel.

    WHAT THE TEMPLATE DECIDES SO A PROJECT DOES NOT. Each method keeps its hue in every panel; in a
    panel the leader is drawn at full strength and outlined, and everything else is the same hue
    faded toward the page. A TIE LEADS TOGETHER, because two bars whose intervals do not separate
    them should not be told apart by a 0.003 difference. The methods sit in two groups on tinted
    bands, each band named, so "ours" and "the baselines" read as two sets without a legend. The
    ensemble is striped in its two members' colours, so it reads as the two combined.

    THE LEADER IS COMPUTED, never passed in. `benchmark_panel` works it out from the values, the
    metric's direction and `tied`, so the marking cannot come to disagree with the bars, and it
    would disagree silently, because a saturated bar looks deliberate whichever one it is.

    THE VALUE LABELS ARE PRINTED LAST, after the limits are final, because each label's height is
    measured from them. The six bounded metrics share a 0 to 1 scale; the two errors do not, since
    one scale across all eight would flatten six panels to show the seventh.
    """
    scores = benchmark_scores()
    blue, amber, green, _orange, purple = SERIES
    arms = [
        Arm("Ensemble\nA + B", green, "ours", second_color=blue),
        Arm("Method\nA", green, "ours"),
        Arm("Method\nB", blue, "ours"),
        Arm("Baseline\n1", amber, "baselines"),
        Arm("Baseline\n2", purple, "baselines"),
    ]
    assert tuple(arm.group for arm in arms) == BENCHMARK_GROUPS
    assert tuple(arm.label.replace("\n", " ") for arm in arms[1:]) == BENCHMARK_ARMS[1:]
    short = ["Ensemble", "A", "B", "Base 1", "Base 2"]
    bands = {
        "ours": to_hex(tint(blue, strength=0.90)),
        "baselines": to_hex(tint(amber, strength=0.88)),
    }
    band_names = {"ours": ("Our methods", "Ours"), "baselines": ("Baselines", "Base")}
    fig, large, small = featured_grid(size=(17.0, 12.4))
    panels = [*large, *small]
    drawn = []
    for ax, (name, lower, big) in zip(panels, BENCHMARK_METRICS, strict=True):
        values, spread = scores[name]

        def tied(best: int, other: int, values=values, spread=spread) -> bool:
            # Stands in for a paired interval over the same cases, which a real project computes.
            return abs(values[best] - values[other]) <= (spread[best] + spread[other]) / 6

        drawn.append(
            benchmark_panel(
                ax,
                arms,
                values,
                spread,
                lower_is_better=lower,
                tied=tied,
                labels=None if big else short,
                group_colors=bands,
                group_names=band_names if big else None,
                value_format="{:.2f}",
            )
        )
        top = float((values + spread).max())
        if lower:
            ticks = ceiling_ticks(top)
            ax.set_yticks(ticks, [format_value(t) for t in ticks])
            ax.set_ylim(0.0, max(ticks[-1], top * 1.18))
        else:
            ax.set_ylim(0.0, 1.0)
        ax.set_title(name, fontsize=20 if big else 13, fontweight="bold", pad=8)
        ax.tick_params(axis="x", length=0)
        titled_here = big or ax in small[3:]
        style_axis_text(
            ax,
            "Method" if titled_here else None,
            text=TEMPLATE_AXIS_TEXT if big else SMALL_AXIS_TEXT,
        )
    bounded = [
        ax for ax, (_n, lower, _b) in zip(panels, BENCHMARK_METRICS, strict=True) if not lower
    ]
    align_ticks(bounded)
    for ax, (_n, _lower, big), result in zip(panels, BENCHMARK_METRICS, drawn, strict=True):
        result.label(ax, fontsize=14 if big else 9.5, lead_fontsize=15 if big else 10.0)
    header_bottom = titled(
        fig,
        "The benchmark template",
        subtitle="invented scores, 95% intervals; the leader and any tie are outlined",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    panel_letters(panels)
    render(fig, "19_bar_template")


def condition_bars() -> None:
    """Four measures under three conditions: bars, intervals, brackets for the contrasts that clear.

    THE FIGURE DRAWS THE TABLE'S NUMBERS and computes none of its own: the means, the intervals and
    the p-values come in already worked out, and a project asserts them against the results table
    it prints before it draws (`assert_printed` checks the other direction, that the strings on the
    canvas are the ones formatted from it).

    The percentage panel is bounded at 100 and its interval is asymmetric, so its axis is
    `scale_ticks(100)`. Every other panel's ticks stop at the first one that covers the data
    (`ceiling_ticks`), so nothing floats above the last labelled tick and the room held open for the
    brackets stays unlabelled.

    TITLES SHRINK AS A SET. `fit_titles` finds the largest size at which every title fits its own
    panel and refuses, naming the title, if none does.
    """
    measures = condition_measures()
    panels = (
        ("rate", "Rate per minute", "events per minute"),
        ("strict", "Rate, strict threshold", "events per minute"),
        ("events", "Events, counted live", "events counted"),
        ("reported", "Reported afterwards", "% of participants"),
    )
    fig, axes = plt.subplots(
        2, 2, figsize=(14.0, 10.5), gridspec_kw={"wspace": 0.22, "hspace": 0.34}
    )
    contrasts = ((0, 1), (1, 2), (0, 2))
    for ax, letter, (key, title, ylabel) in zip(axes.flat, "ABCD", panels, strict=True):
        data = measures[key]
        means = np.asarray(data["means"], dtype=float)
        below = np.asarray(data["lower"], dtype=float)
        above = np.asarray(data["upper"], dtype=float)
        bar_panel(
            ax,
            [Series(title, means, list(CONDITION_TINTS), np.vstack([below, above]))],
            list(CONDITIONS),
            value_format="{:.0f}" if key == "reported" else "{:.1f}",
            rounded=True,
            error_width=2.4,
            error_capsize=6.0,
        )
        reach = float(np.nanmax(means + np.nan_to_num(above)))
        ticks = scale_ticks(100.0) if key == "reported" else ceiling_ticks(reach)
        top = max(reach, ticks[-1])
        ax.set_ylim(-0.04 * top, top * 1.25)
        cleared = [(a, b, p) for (a, b), p in zip(contrasts, data["p"], strict=True) if p < 0.05]  # type: ignore[arg-type]
        star_top = bracket_stack(ax, cleared, start=top * 1.1, span=top, fontsize=22)
        ax.set_ylim(-0.04 * top, max(star_top + 0.04 * top, top * 1.25))
        ax.set_yticks(ticks, [format_value(t) for t in ticks])
        ax.spines["bottom"].set_position(("data", 0))
        ax.spines["left"].set_bounds(0, top)
        ax.set_ylabel(ylabel, fontsize=16, fontweight="bold")
        ax.set_title(f"{letter}   {title}", loc="left", fontsize=19, fontweight="bold", pad=12)
        ax.tick_params(axis="x", length=0)
        style_axis_text(ax, "Condition" if ax in axes[-1] else None, text=LARGE_AXIS_TEXT)
    fit_titles(fig, list(axes.flat), largest=19.0, smallest=14.0)
    header_bottom = titled(
        fig,
        "Four measures, three conditions",
        subtitle="invented numbers; whiskers are 95% intervals, brackets mark contrasts that clear",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "20_condition_bars")


def coupling_triangle() -> None:
    """Three variables taken two at a time, each pair's correlation on one shared scale.

    The figure the strip is for: pooled, every leg trends up; within either group, none of them
    does. A reader given only the pooled number would call these three variables one thing.
    """
    data = coupled_variables()
    axis = {
        "marker": "Marker (ppb)",
        "mass": "Mass index",
        "burden": "Burden score (z)",
    }
    rows = (
        ("control", CONTROL, CONTROL_EDGE, "Control"),
        ("treated", TREATED, TREATED_EDGE, "Treated"),
    )

    def leg(first: str, second: str) -> Leg:
        estimates = []
        for key, fill, edge, label in rows:
            value, interval, p = correlation_with_interval(data[key][first], data[key][second])
            estimates.append(Estimate(label, value, interval, edge, fill=fill, p=p))
        pooled_x = np.concatenate([data[key][first] for key, *_rest in rows])
        pooled_y = np.concatenate([data[key][second] for key, *_rest in rows])
        value, interval, p = correlation_with_interval(pooled_x, pooled_y)
        estimates.append(Estimate("Pooled", value, interval, INK, p=p))
        return Leg(
            x_label=axis[first],
            y_label=axis[second],
            clouds=tuple(
                Cloud(data[key][first], data[key][second], fill, edge, label)
                for key, fill, edge, label in rows
            ),
            estimates=tuple(estimates),
        )

    legs = (leg("marker", "mass"), leg("mass", "burden"), leg("marker", "burden"))
    fig = plt.figure(figsize=(16.5, 8.2))
    coupling_panels(
        fig,
        legs,
        estimate_axis_label="Rank correlation (dot) with bootstrap 95% CI (bar)",
    )
    header_bottom = titled(
        fig,
        "Does one marker stand in for the others?",
        subtitle="Three made-up variables, taken two at a time, pooled and within each group",
    )
    figure_points = fig.get_figheight() * 72.0
    fig.subplots_adjust(
        left=0.085,
        # The star column sits just outside each panel, so the rightmost panel needs a lane at the
        # page edge to put it in. At 0.985 the stars of the third leg ran 17 px off the canvas.
        right=0.975,
        top=header_bottom - 34.0 / figure_points,
        bottom=62.0 / figure_points,
    )
    render(fig, "12_coupling_panels")


def the_gate() -> None:
    """The claim the README leads on: a figure the gate refused, why, and the one it accepts.

    THREE PARTS. On the left, a bar panel as a project might draw it with plain matplotlib, with a
    numbered pin on each defect. Below, one card per CHECK that complained, numbered to match. On
    the right, the same numbers drawn through this package, which passes. It was a two-part plate:
    the refused panel beside the raw error text. The text was complete and nobody could tell which
    line was about which part of the picture, and nothing showed what a passing figure looks like.

    EVERY CARD COMES FROM `complaints_by_check`. The name is the check's own, the sentence is the
    first one it returned, and the count beside it is how many it returned. A check that goes quiet
    loses its card and its pin, and a check that fires without a pin fails the build, so the plate
    cannot claim a defect the gate did not find or hide one it did.

    WHAT THE LEFT PANEL EXHIBITS, one defect per kind of check on the same 0-100% scale as the
    accepted panel: tick labels run together; a red/green legend pair that collapses under
    deuteranopia; two blues in the same legend that sit too close even under normal vision; value
    labels sharing ink pixels with bars and whiskers; a target threshold drawn behind the bars;
    two stacked brackets whose naive `va="bottom"` stars float closer to the bracket above than
    their own line, jammed and undersized; and an untitled category axis.

    THE LEFT PANEL IS SUPPOSED TO FAIL, which is why this writes with `fig.savefig` where every
    other example uses `save`. `save` would refuse, correctly, and would also settle the axis
    title, which is why that defect survives here and nowhere else in the gallery. The bypass is
    asserted from both sides: `_assert_shows_the_defect` rebuilds the left panel alone and fails
    the build if it is no longer refused, and `_assert_passes` does the same for the right panel
    and fails if it is. With the left panel hidden, the whole plate must pass the gate too, so the
    pins, the cards and the header are held to the rules the plate is about.
    """
    from matplotlib.patches import Patch

    from ogviz import (
        bound_value_spines,
        bracket_stack,
        scale_ticks,
        settle_axis_labels,
        wrap_to_width,
    )
    from ogviz.layout.axis_text import AxisText
    from ogviz.qc import audit
    from ogviz.theme import BAD, GRID, glyphs_must_render

    gate_axis_text = AxisText(category_tick=15.0, value_tick=17.0, category_title=18.5)
    values = np.array([54.2, 62.8, 78.4, 88.6])
    errors = np.array([3.6, 3.1, 2.8, 2.4])
    threshold = 75.0
    names = list(ARM_LABELS)
    kinds = ["raw", "filtered", "tuned", "joint"]
    comparisons = [(1, 3, 0.004), (0, 3, 0.0004)]

    # Left panel mixes two distinct colour defects across four per-bar colours:
    # - red vs green (#D62728 / #2CA02C): distinct on screen, merges under deuteranopia (0.16)
    # - two close blues (#2E7CE0 / #4D8FE3): too similar even under normal vision (0.14 < 0.18)
    bad_colors = ["#D62728", "#2CA02C", "#2E7CE0", "#4D8FE3"]
    # Right panel: four distinct, colourblind-safe categorical colours (min worst-CVD sep 0.216).
    good_colors = [SERIES[4], SERIES[1], SERIES[2], SERIES[0]]

    def build(ax) -> None:
        ax.bar(
            range(len(values)),
            values,
            yerr=errors,
            color=bad_colors,
            width=0.72,
            capsize=4,
            ecolor=INK,
            zorder=3,
        )
        # Drawn under the bars (`zorder=1`) so bars slice through the target threshold.
        mark(ax.axhline(threshold, color=INK, lw=3.8, zorder=1), "reference")
        for index, value in enumerate(values):
            ax.text(
                index,
                value - 5.5,
                f"{value:.1f}%",
                ha="center",
                va="bottom",
                fontsize=13,
                fontweight="bold",
                color=INK,
                zorder=4,
            )
        ax.set_xticks(range(len(values)))
        # Long single-line tick labels so neighbouring categories collide horizontally.
        ax.set_xticklabels(
            [f"{name} ({kind} signal)" for name, kind in zip(names, kinds, strict=True)],
            fontsize=13.0,
        )
        ax.set_yticks(scale_ticks(100))
        ax.set_ylim(0.0, 125.0)
        ax.set_ylabel("Signal recovery (%)", fontsize=15, fontweight="bold")
        ax.set_title("Signal recovery by method", fontsize=10.5, pad=6, loc="left")
        # Two stacked plain-Matplotlib brackets with naive `va="bottom"` tiny jammed stars:
        # asterisks float high in their layout box so the lower star sits closer to the upper line.
        for (x_left, x_right, _p), y_bar, text in zip(
            comparisons, (105.0, 113.0), ("**", "***"), strict=True
        ):
            (bline,) = ax.plot(
                [x_left, x_left, x_right, x_right],
                [y_bar - 2.2, y_bar, y_bar, y_bar - 2.2],
                color=MUTED_INK,
                lw=1.1,
                zorder=10,
            )
            mark(bline, "bracket")
            star = ax.text(
                (x_left + x_right) / 2,
                y_bar + 1.8,
                text,
                ha="center",
                va="bottom",
                fontsize=10.5,
                fontweight="bold",
                color=INK,
                zorder=10,
            )
            mark(star, "bracket_star")
            mark(star, "anchored")
            mark(star, "anchor", bline)
        ax.legend(
            handles=[
                Patch(color=color, label=name)
                for color, name in zip(bad_colors, names, strict=True)
            ],
            loc="upper left",
            bbox_to_anchor=(0.0, 0.785),
            ncol=2,
            columnspacing=0.9,
            handletextpad=0.5,
            fontsize=11.0,
            frameon=False,
        )
        hairline_grid(ax, axis="y")
        ax.spines["bottom"].set_zorder(4)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)

    def build_fixed(ax) -> None:
        """The same four series through ogviz: identical scale, every defect resolved."""
        bar_panel(
            ax,
            [
                Series(
                    "Signal recovery",
                    values,
                    good_colors,
                    errors=errors,
                )
            ],
            [f"{name}\n{kind}" for name, kind in zip(names, kinds, strict=True)],
            rounded=True,
            emphasis=3,
            reference=(threshold, "target"),
            reference_side="right",
        )
        ax.set_yticks(scale_ticks(100))
        ax.set_ylim(0.0, 125.0)
        bracket_stack(ax, comparisons, start=105.0, span=100.0)
        style_axis_text(ax, "Method", text=gate_axis_text)
        ax.set_ylabel("Signal recovery (%)", fontsize=18.5, fontweight="bold")
        ax.set_title(
            "Signal recovery by method", fontsize=21.0, fontweight="bold", pad=6, loc="left"
        )

    # Pin locations on the rejected panel (axes fraction coordinates).
    pins = {
        "text_overlaps": (0.28, -0.075),
        "value_label_off_its_marks": (-0.115, 0.67),
        "series_confusable_under_cvd": (0.11, 0.65),
        "ambiguous_legend": (0.485, 0.73),
        "colliding_ink": (0.14, 0.35),
        "text_over_data": (0.38, 0.41),
        "significance_gaps": (0.68, 0.87),
        "unspaced_stars": (0.43, 0.945),
        "undersized_stars": (0.57, 0.945),
        "buried_baselines": (0.985, 0.60),
        "undersized_title": (0.39, 1.035),
        "category_axis_untitled": (0.50, -0.145),
    }

    fig = plt.figure(figsize=(16.0, 15.8))
    grid = fig.add_gridspec(2, 2, height_ratios=(1.0, 1.22), hspace=0.26, wspace=0.22)
    panel, fixed = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1])
    report = fig.add_subplot(grid[1, :])
    build(panel)
    build_fixed(fixed)
    fig.canvas.draw()
    probe = _assert_shows_the_defect(build)
    found = {name: lines for name, lines in probe.items() if name in pins}
    unpinned = sorted(set(probe) - set(pins))
    if unpinned:
        message = f"the refused panel trips {unpinned}, which the plate has no pin for"
        raise AssertionError(message)
    _assert_passes(build_fixed)

    def badge(ax, x: float, y: float, number: int) -> None:
        ax.text(
            x,
            y,
            str(number),
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=11,
            fontweight="bold",
            color="white",
            zorder=20,
            clip_on=False,
            bbox={"boxstyle": "circle,pad=0.28", "facecolor": BAD, "edgecolor": "white", "lw": 1.4},
        )

    for ax_head, text_head, color_head in (
        (panel, "Rejected by ogviz", BAD),
        (fixed, "Accepted by ogviz", "#0E7A59"),
    ):
        lbl = ax_head.text(
            0.0,
            1.11,
            text_head,
            transform=ax_head.transAxes,
            ha="left",
            va="bottom",
            fontsize=14.5,
            fontweight="bold",
            color=color_head,
            clip_on=False,
        )
        mark(lbl, "anchored")
    header_bottom = titled(
        fig,
        "Refused before disk: why the gate stops a figure",
        subtitle=(
            f"{len(found)} checks failed on the left (same data and scale); "
            "each card below quotes the live gate output"
        ),
    )
    fit_under_header(fig, header_bottom - 0.035, bottom=0.0)
    as_drawn = panel.yaxis.label.get_position()
    settle_axis_labels(fig)
    bound_value_spines(fig)
    panel.yaxis.label.set_position(as_drawn)

    # The cards, on the layout as it finally is: their wrap width is measured from the report
    # axes, which the header fit has just moved.
    report.set_axis_off()
    divider = report.plot(
        [0.0, 1.0],
        [1.045, 1.045],
        transform=report.transAxes,
        color=GRID,
        lw=1.2,
        clip_on=False,
    )[0]
    mark(divider, "backdrop")
    fig.canvas.draw()
    columns = 2
    rows = -(-len(found) // columns)
    column_width = to_points(report.get_window_extent().width, fig=fig) / columns
    name_size = 12.8
    display_lines = {name: lines[0].replace("`", "") for name, lines in found.items()}
    line_size = next(
        (
            size
            for size in (11.5, 11.0, 10.5, 10.0)
            if all(
                len(wrap_to_width(text, column_width * 0.93, size)) <= 3
                for text in display_lines.values()
            )
        ),
        10.0,
    )
    for index, (name, lines) in enumerate(found.items()):
        column, row = divmod(index, rows)
        x = column / columns
        y = 1.0 - (row + 0.14) / rows
        badge(report, x + 0.012, y, index + 1)
        report.text(
            x + 0.034,
            y,
            name + (f"  \u00d7{len(lines)}" if len(lines) > 1 else ""),
            transform=report.transAxes,
            family="monospace",
            fontsize=name_size,
            fontweight="bold",
            color=INK,
            va="center",
        )
        wrapped = wrap_to_width(display_lines[name], column_width * 0.93, line_size)
        if len(wrapped) > 3:
            message = f"gate card for {name} wraps onto {len(wrapped)} lines and would crowd"
            raise AssertionError(message)
        report.text(
            x + 0.034,
            y - 0.19 / rows,
            "\n".join(wrapped),
            transform=report.transAxes,
            fontsize=line_size,
            color=MUTED_INK,
            va="top",
            linespacing=1.24,
        )

    for number, name in enumerate(found, start=1):
        badge(panel, *pins[name], number)

    # Bypassing `save` also bypassed what it does around the write: the directory it creates,
    # and the tight crop every other gallery image gets. Both restored here. Rendered into memory
    # first, as `save` does, so the check below can still refuse before a file lands.
    rendered: list[tuple[Path, bytes]] = []
    with glyphs_must_render():
        for suffix, kwargs in ((".png", {"dpi": 200}), (".svg", {})):
            path = OUT / f"13_the_gate{suffix}"
            buffer = io.BytesIO()
            fig.savefig(
                buffer,
                format=suffix[1:],
                metadata=reproducible_metadata(path),
                bbox_inches="tight",
                **kwargs,
            )
            rendered.append((path, buffer.getvalue()))

    # Held to its own rules: with the refused panel out of the picture, what is left has to pass.
    # REMOVED rather than hidden, because several checks walk the text of an invisible axes, and
    # done after rendering because a removed axes cannot be put back. `ungrouped_thousands` is
    # waived by name because the card quoting "prints 12500 without a separator" contains 12500.
    panel.remove()
    stray = audit(fig)
    plt.close(fig)
    if stray:
        message = "the gate plate fails the gate outside its refused panel:\n  - " + "\n  - ".join(
            stray
        )
        raise AssertionError(message)
    OUT.mkdir(parents=True, exist_ok=True)
    for path, content in rendered:
        path.write_bytes(content)
    global _LAST_STEM
    _LAST_STEM = "13_the_gate"


def _assert_passes(build) -> None:
    """The other premise: the "accepted" panel really is accepted when it stands alone."""
    from ogviz.layout.write import settle
    from ogviz.qc import assert_clean

    probe, ax = plt.subplots(figsize=(7.4, 5.8))
    build(ax)
    probe.tight_layout()
    settle(probe)
    assert_clean(probe)
    plt.close(probe)


def _assert_shows_the_defect(build) -> dict[str, list[str]]:
    """The premise: a panel built by `build` really is refused on its own. Returns what refused it.

    Without this the figure would keep rendering after a change that made the refused panel clean:
    a plate with no pins and no cards, and nothing to see. The house style is autouse in the tests
    and moves layout, so a figure written to be broken is exactly the thing that quietly stops
    being broken. The complaints come from this standalone build, so a card never quotes a
    sentence that depends on the plate's other panels.
    """
    from ogviz.qc import complaints_by_check

    probe, ax = plt.subplots(figsize=(6.6, 5.4))
    build(ax)
    probe.canvas.draw()
    complaints = complaints_by_check(probe)
    plt.close(probe)
    if not complaints:
        message = "the refused panel no longer fails the gate: the figure shows nothing"
        raise AssertionError(message)
    return complaints


def effect_matrix() -> None:
    """Every act against every judge, coloured by sign and magnitude, with the number in the cell.

    Three things a hand-rolled version of this gets wrong, all visible here: the scale is symmetric
    about zero so equal effects in opposite directions colour equally; each number takes its colour
    from the cell behind it, which is the only way one is legible at both ends of the map; and the
    unjudged cell is drawn as missing rather than shaded like a measured zero.
    """
    from examples.data import ACTS, JUDGES, act_scores

    effects, p_values = act_scores()
    fig, ax = plt.subplots(figsize=(8.4, 7.0))
    effect_heatmap(
        ax,
        effects,
        row_labels=ACTS,
        column_labels=JUDGES,
        p_values=p_values,
        row_dividers=[4],
    )
    header_bottom = titled(
        fig,
        "Who wins on what",
        subtitle="invented effects; the dash is an act that criterion never judged",
    )
    fit_under_header(fig, header_bottom)
    render(fig, "14_effect_heatmap")


def stft_spectrogram() -> None:
    """Time against frequency, coloured by power, with the colour scale that makes it readable.

    The template for a Short-Time Fourier Transform figure. Three readings the panel exists to
    support are all present: the horizontal band is a constant tone that STOPS partway through, the
    diagonal is a sweep crossing it, and the vertical line is one broadband instant.

    The colour scale is not decoration here the way it can be argued to be on `effect_heatmap`,
    which prints its number in every cell. A spectrogram prints no numbers at all, so without the
    bar a reader cannot tell 70 dB of dynamic range from 20, and the figure stops being a
    measurement. That is why it is drawn by default and why the floor is stated in the caption:
    everything below 70 dB down is one colour, and saying so is the difference between a noise floor
    and an empty one.
    """
    from examples.data import short_time_spectrum

    power_db, times, frequencies = short_time_spectrum()
    fig, ax = plt.subplots(figsize=(11.0, 5.4))
    spectrogram(ax, power_db, times=times, frequencies=frequencies)
    header_bottom = titled(
        fig,
        "What is present, and when",
        subtitle="an invented signal; a 32 ms Hann window, floored 70 dB below the peak",
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, header_bottom))
    render(fig, "18_stft_spectrogram")


def rounds_slopegraph() -> None:
    """Three disciplines across four rounds: the SHAPE of each line is the comparison.

    A slopegraph rather than a line panel because the x axis is a sequence of stages, not a
    quantity — so the stages are evenly spaced whatever they represent, and every series carries a
    marked point at every stage so a crossing says which series went where.
    """
    from examples.data import ROUNDS, scores_by_round
    from ogviz.theme import SERIES

    scores = scores_by_round()
    strands = [
        Strand(name, values, SERIES[index], spread)
        for index, (name, (values, spread)) in enumerate(scores.items())
    ]
    fig, ax = plt.subplots(figsize=(10.0, 5.6))
    # Named at their ends rather than in a legend: a legend costs the reader a lookup per line, and
    # the labels are placed by solving all three together, so converging series do not pile up.
    slopegraph(ax, strands, ROUNDS, end_labels=True)
    style_axis_text(ax, "Round", ticks=False)
    ax.set_ylabel("Judge score, centred", fontsize=15, fontweight="bold", labelpad=8)
    header_bottom = titled(
        fig,
        "Who improves, and who is found out",
        subtitle="invented scores; the band is the spread across judges",
    )
    # The end labels live outside the panel, so the panel has to stop before the page does.
    fit_under_header(fig, header_bottom)
    render(fig, "15_slopegraph")


def controlled_comparison() -> None:
    """A head-to-head where one bar is NOT comparable with the others, and the axis says so.

    Four things a plain grouped bar panel cannot do, all of them about saying what the figure means
    rather than what the numbers are: the reference stands apart on the category axis; a backdrop
    covers only the arms that ARE comparable; the ceiling line is drawn over those arms alone,
    because it says nothing about the reference beside them; and the axis carries three rows —
    which metric, which arm, and what each was trained on.
    """
    from examples.data import ARM_COLORS, ARMS, arm_comparison

    metrics = arm_comparison()
    # The reference sits a gap away from the three arms it is not comparable with.
    positions = [0.0, 1.0, 2.0, 3.45]
    fair = (0, 2)
    ceiling = metrics["Fine score"][0][-1]

    fig, ax = plt.subplots(figsize=(9.0, 6.6))
    bar_panel(
        ax,
        [
            Series(
                "Coarse",
                metrics["Coarse score"][0],
                [tint(color, strength=0.45) for color in ARM_COLORS],
            ),
            Series("Fine", metrics["Fine score"][0], list(ARM_COLORS)),
        ],
        list(ARMS),
        positions=positions,
        highlight=fair,
        show_values=False,
    )
    for name, offset in (("Coarse score", -0.155), ("Fine score", 0.155)):
        values, spread = metrics[name]
        error_bars(
            ax,
            [place + offset for place in positions],
            values,
            [low for low, _high in spread],
            [high for _low, high in spread],
        )
    reference_line(
        ax,
        ceiling,
        "reference level",
        span=(positions[fair[0]] - 0.46, positions[fair[1]] + 0.46),
    )
    label_rows(
        ax,
        positions,
        [
            ["coarse / fine"] * len(ARMS),
            list(ARMS),
            ["the three on the left saw the same data"],
        ],
        sizes=[9.5, 12.0, 10.5],
        weights=["normal", "bold", "bold"],
        colors=[None, list(ARM_COLORS), None],
    )
    ax.set_xticks([])
    ax.set_ylabel("Score", fontsize=15, fontweight="bold", labelpad=8)
    ax.set_ylim(0.0, 0.86)
    header_bottom = titled(
        fig,
        "One of these is not like the others",
        subtitle="invented scores; the reference stands apart",
    )
    fig.tight_layout(rect=(0.0, 0.14, 1.0, header_bottom))
    render(fig, "17_controlled_comparison")


def violin_grid() -> None:
    """One violin panel per regime, each on its own scale, with the subtitle stating so."""
    regimes = regime_responses()
    subject = identity_colors(COHORT)

    fig, axes = plt.subplots(2, 2, figsize=(13.0, 10.5))
    for ax, name in zip(axes.flat, REGIMES, strict=True):
        levels, tests = regimes[name]
        seat = {level: float(index) for index, level in enumerate(LOAD_LEVELS)}
        group_violins(
            ax,
            [
                (seat[level], levels[level], fill, page_color())
                for level, fill in zip(LOAD_LEVELS, CONDITION_TINTS, strict=True)
            ],
            comparisons=_significant(tests, seat),
            bracket_kwargs={"fontsize": GRID_STAR_SIZE},
            point_colors=[subject] * len(LOAD_LEVELS),
            outline_violins=True,
            point_kwargs={"edge_width": 0.5, "size": 36.0},
            categories=list(LOAD_LEVELS),
            category_fontsize=15,
            mean_fontsize=15,
            mean_weight="normal",
            mean_decimals=2,
        )
        ax.set_title(name, fontsize=17, fontweight="bold", pad=14)
        for label in ax.get_xticklabels():
            label.set_fontweight("bold")
    for ax in axes[-1]:
        style_axis_text(ax, "Load level", ticks=False)
    for ax in axes[:, 0]:
        ax.set_ylabel("Response gain (z)", fontsize=16, fontweight="bold", labelpad=8)
    header_bottom = titled(
        fig,
        "Three load levels across four signal regimes",
        subtitle="invented cohort, own scale per panel \u2014 brackets where p < 0.05",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    panel_letters(list(axes.flat), letters="abcd")
    render(fig, "03_violin_grid")


def effort_curves() -> None:
    """Measured points over a log cost axis, with the value axis cut and the cut marked."""
    ladders = effort_ladders()
    palette = series_colors(3)
    lines = [
        Line(name, x, y, palette[index], order=index)
        for index, (name, (x, y)) in enumerate(list(ladders.items())[:3])
    ]
    baseline_x, baseline_y = ladders["Baseline"]
    lines.append(Line("Baseline", baseline_x, baseline_y, MUTED_SERIES, muted=True))

    fig, ax = plt.subplots(figsize=(12.0, 6.6))
    line_panel(
        ax,
        lines,
        x_ticks=[0.2, 0.3, 0.5, 0.7, 1.0, 1.5, 2.0, 3.0],
        money=True,
        legend=False,
    )
    ax.set_ylabel("Pass rate (%)", fontsize=16, fontweight="bold")
    ax.set_xlabel("Cost per task (USD, log scale)", fontsize=16, fontweight="bold")
    broken_zero(ax, floor=value_floor(lines))
    # Named at the line, in the line's colour, once the limits are final: no key to carry a
    # colour back from.
    label_line_ends(ax, lines, fontsize=16)
    header_bottom = titled(
        fig,
        "Score by effort level",
        subtitle="a made-up benchmark, four made-up systems",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    render(fig, "11_effort_curves")


def comparison_table() -> None:
    """A model-card benchmark table drawn as a figure in the house typography."""
    rows = [
        Row(
            "Voxel overlap",
            (
                Cell("0.790", best=True),
                Cell("0.771"),
                Cell("0.762"),
                Cell("0.787"),
                Cell("0.738"),
            ),
            sub="Dice score across held-out cases",
        ),
        Row(
            "Object detection",
            (
                Cell("0.741", best=True),
                Cell("0.703"),
                Cell("0.692"),
                Cell("0.681"),
                Cell("0.617"),
            ),
            sub="instance-level F1",
        ),
        Row(
            "Object recall",
            (
                Cell("0.712", best=True),
                Cell("0.701"),
                Cell("0.662"),
                Cell("0.644"),
                Cell("0.581"),
            ),
            sub="fraction of true instances found",
        ),
        Row(
            "Object precision",
            (
                Cell("0.801", sub="2-member"),
                Cell("0.779", sub="single"),
                Cell("0.812", sub="single", best=True),
                Cell("0.769", sub="5-fold"),
                Cell("0.742", sub="5-fold"),
            ),
            sub="fraction of predicted instances real",
            height=1.4,
        ),
        Row(
            "Boundary error",
            (
                Cell("4.62 mm"),
                Cell("5.14 mm"),
                Cell("5.38 mm"),
                Cell("4.41 mm", best=True),
                Cell("8.93 mm"),
            ),
            sub="95th-percentile distance; lower is better",
        ),
        Row(
            "Volume ratio",
            (
                Cell("1.02\u00d7", best=True),
                Cell("1.09\u00d7"),
                Cell("0.94\u00d7"),
                Cell("1.14\u00d7"),
                Cell("1.28\u00d7"),
            ),
            sub="predicted / reference, 1.00\u00d7 = calibrated",
        ),
        Row(
            "Training compute",
            (
                Cell("1.4 GPU-h"),
                Cell("0.7 GPU-h"),
                Cell("0.6 GPU-h", best=True),
                Cell("18.5 GPU-h"),
                Cell(),
            ),
            sub="em dash marks an external baseline whose training cost was not measured",
        ),
    ]
    fig, ax = plt.subplots(figsize=(14.0, 8.0))
    table_panel(
        ax,
        list(BENCHMARK_ARMS),
        rows,
        highlight=0,
        highlight_color=SERIES[0],
    )
    caption(
        fig,
        "Invented numbers matching the five benchmark arms in plate 19. Shaded cells mark the "
        "strongest value in each row — including precision, boundary error, and compute, where "
        "other arms outperform the highlighted ensemble. An em dash marks an unmeasured quantity "
        "rather than a zero.",
        heading="Benchmark decomposition across five methods",
    )
    render(fig, "16_comparison_table")


def violin_grid_tall() -> None:
    """Six heterogeneous endpoints across three protocol stages, each on its own scale."""
    measures = stage_endpoints()
    subject = identity_colors(COHORT)
    fig, axes = plt.subplots(3, 2, figsize=(13.0, 15.5))
    seat = {stage: float(index) for index, stage in enumerate(PROTOCOL_STAGES)}
    for ax, (title, (unit, stages, tests, ceiling)) in zip(
        axes.flat, measures.items(), strict=True
    ):
        group_violins(
            ax,
            [
                (seat[stage], stages[stage], fill, page_color())
                for stage, fill in zip(PROTOCOL_STAGES, CONDITION_TINTS, strict=True)
            ],
            comparisons=_significant(tests, seat),
            bracket_kwargs={"fontsize": GRID_STAR_SIZE},
            point_colors=[subject] * len(PROTOCOL_STAGES),
            outline_violins=True,
            point_kwargs={"edge_width": 0.5, "size": 34.0},
            categories=list(PROTOCOL_STAGES),
            category_fontsize=14,
            mean_fontsize=15,
            mean_weight="normal",
            anchor_value=0.0 if ceiling is not None else None,
        )
        if ceiling is not None:
            ticks = scale_ticks(ceiling)
            ax.set_yticks(ticks, [format_value(t) for t in ticks])
        else:
            value_ticks(ax, count=4)
            ticks_over_data(ax)
        ax.set_title(title, fontsize=16, fontweight="bold", pad=12)
        ax.set_ylabel(unit, fontsize=14, labelpad=8)
        for label in ax.get_xticklabels():
            label.set_fontweight("bold")
    for ax in axes[-1]:
        style_axis_text(ax, "Protocol stage", ticks=False)
    header_bottom = titled(
        fig,
        "Six synthetic endpoints across three stages",
        subtitle="invented cohort, own scale per panel \u2014 brackets where p < 0.05",
    )
    fit_under_header(fig, header_bottom, bottom=0.0)
    panel_letters(list(axes.flat), letters="abcdef")
    render(fig, "04_violin_grid_tall")


def quantitative_slices() -> None:
    """Dark plate: grayscale structural underlay with signed quantitative maps and contours."""
    phantom = synthetic_quantitative_slices()
    underlay = phantom["underlay"]
    tissue = phantom["tissue_mask"]
    win = intensity_window(underlay, low=1.5, high=98.5)
    xlim, ylim = crop_bounds(underlay > 0.02, pad=10, square=True)

    contours = [
        Contour(phantom["roi_deep"], "#F4C430", linewidth=1.4, smooth_sigma=1.1, halo=DARK_CANVAS),
        Contour(phantom["roi_band"], "#38BDF8", linewidth=1.4, smooth_sigma=1.1, halo=DARK_CANVAS),
        Contour(
            phantom["roi_rim"],
            "#6EE7B7",
            linewidth=1.2,
            linestyle="--",
            smooth_sigma=1.1,
            halo=DARK_CANVAS,
        ),
    ]
    rmse_base = float(np.sqrt(np.mean(phantom["err_baseline"][tissue] ** 2)))
    rmse_prop = float(np.sqrt(np.mean(phantom["err_proposed"][tissue] ** 2)))

    with dark_style():
        fig = plt.figure(figsize=(14.0, 5.6), facecolor=DARK_CANVAS)
        grid = fig.add_gridspec(1, 4, left=0.025, right=0.985, top=0.80, bottom=0.28, wspace=0.055)
        panels = [
            ("Structural underlay", None, "Synthetic phantom (1.0 mm)"),
            ("Ground-truth field", phantom["truth"], "Deep +36 | Band -32 ppb"),
            ("Sequential filter", phantom["baseline"], f"Interior RMSE: {rmse_base:.1f} ppb"),
            ("Joint inversion", phantom["proposed"], f"Interior RMSE: {rmse_prop:.1f} ppb"),
        ]
        mappable = None
        for idx, (ttl, ov, sub_lbl) in enumerate(panels):
            ax = fig.add_subplot(grid[0, idx])
            im = slice_panel(
                ax,
                underlay,
                overlay=ov,
                overlay_mask=tissue if ov is not None else None,
                window=win,
                cmap="RdBu_r",
                vmin=-45.0,
                vmax=45.0,
                alpha=0.84,
                contours=contours,
                xlim=xlim,
                ylim=ylim,
                title=ttl,
                label=sub_lbl,
                orient=("L", "R") if idx == 0 else None,
                scale_bar=(28.0, "20 mm") if idx == 0 else None,
                title_size=13.5,
                label_size=10.5,
            )
            if ov is not None:
                mappable = im
        assert mappable is not None
        cax = fig.add_axes((0.24, 0.145, 0.52, 0.030))
        color_scale(
            None,
            mappable,
            cax=cax,
            orientation="horizontal",
            label="Quantitative field shift (ppb)   [blue = negative pole, red = positive pole]",
            ticks=[-40, -20, 0, 20, 40],
            value_format="{:+.0f}",
            tick_size=11.0,
            label_size=11.5,
            label_pad=5.0,
        )
        fig.text(
            0.50,
            0.018,
            "Pure-math synthetic phantom (zero real scans)   |   "
            "Contours: gold = deep nuclei, cyan = posterior band, mint dashed = anterior rim",
            color=DARK_MUTED_INK,
            fontsize=10.0,
            ha="center",
            va="bottom",
        )
        titled(
            fig,
            "Quantitative field maps over a grayscale structural underlay",
            subtitle=(
                "Joint inversion preserves interior dipolar contrast where sequential filtering "
                "attenuates the core and drifts at the boundary"
            ),
            size=17.5,
            subtitle_size=11.5,
            title_y=0.965,
        )
        render(fig, "22_quantitative_slices")


def segmentation_overlays() -> None:
    """Dark imaging plate: qualitative segmentation error overlays (TP / FP / FN) over slices."""
    from matplotlib.patches import Patch

    cases = synthetic_segmentation_cases()
    with dark_style():
        fig = plt.figure(figsize=(13.6, 8.3), facecolor=DARK_CANVAS)
        grid = fig.add_gridspec(
            len(cases),
            4,
            left=0.155,
            right=0.985,
            top=0.79,
            bottom=0.055,
            wspace=0.055,
            hspace=0.22,
        )
        for row_idx, case in enumerate(cases):
            underlay = np.asarray(case["underlay"])
            outer = np.asarray(case["outer"])
            ref = np.asarray(case["reference"])
            base_pred = np.asarray(case["baseline"])
            prop_pred = np.asarray(case["proposed"])
            dice_base = float(case["dice_baseline"])  # type: ignore[arg-type]
            dice_prop = float(case["dice_proposed"])  # type: ignore[arg-type]
            win = intensity_window(underlay, low=1.0, high=99.0)
            xlim, ylim = crop_bounds(outer, pad=8, square=True)

            cols = [
                ("Structural slice" if row_idx == 0 else "", None, "Native grid"),
                (
                    "Reference mask" if row_idx == 0 else "",
                    segmentation_overlay(ref),
                    f"{int(ref.sum())} target pixels",
                ),
                (
                    "Baseline model" if row_idx == 0 else "",
                    segmentation_overlay(ref, base_pred),
                    f"Dice {dice_base:.3f}",
                ),
                (
                    "Proposed model" if row_idx == 0 else "",
                    segmentation_overlay(ref, prop_pred),
                    f"Dice {dice_prop:.3f}",
                ),
            ]
            for col_idx, (ttl, rgba, sub_lbl) in enumerate(cols):
                ax = fig.add_subplot(grid[row_idx, col_idx])
                slice_panel(
                    ax,
                    underlay,
                    rgba_overlay=rgba,
                    window=win,
                    xlim=xlim,
                    ylim=ylim,
                    title=ttl,
                    label=sub_lbl,
                    orient=("L", "R") if col_idx == 0 else None,
                    title_size=13.5,
                    label_size=10.5,
                )
                if col_idx == 0:
                    row_lbl = ax.text(
                        -0.08,
                        0.50,
                        str(case["title"]).replace(": ", "\n"),
                        transform=ax.transAxes,
                        color=DARK_INK,
                        fontsize=11.5,
                        fontweight="bold",
                        ha="right",
                        va="center",
                    )
                    mark(row_lbl, "anchored")

        handles = [
            Patch(facecolor=SEG_FOUND, edgecolor="none", label="Reference / true positive"),
            Patch(facecolor=SEG_MISSED, edgecolor="none", label="Missed (false negative)"),
            Patch(
                facecolor=SEG_FALSE_ALARM, edgecolor="none", label="False alarm (false positive)"
            ),
        ]
        fig.legend(
            handles=handles,
            loc="upper center",
            ncol=3,
            frameon=False,
            fontsize=11.5,
            labelcolor=DARK_INK,
            bbox_to_anchor=(0.55, 0.885),
            columnspacing=2.0,
        )
        titled(
            fig,
            "Qualitative segmentation error maps on synthetic structural slices",
            subtitle="Okabe-Ito colourblind-safe TP / FN / FP overlays; pure-math phantom targets",
            size=17.5,
            subtitle_size=11.5,
            title_y=0.975,
        )
        render(fig, "23_segmentation_overlays")


def timecourse_bands() -> None:
    """Continuous mean traces with 95% confidence ribbons across shaded protocol epochs."""
    t, traces, epochs = epoch_timecourse()
    palette = [SERIES[0], SERIES[3]]
    bands = [
        Band(name, t, mean, low, high, colour)
        for (name, (mean, low, high)), colour in zip(traces.items(), palette, strict=True)
    ]
    phases = [
        Phase(start, end, label, color="#F3F2EC" if index % 2 == 0 else "#EAE6D8")
        for index, (start, end, label) in enumerate(epochs)
    ]

    fig, ax = plt.subplots(figsize=(10.2, 5.4))
    band_panel(ax, bands, phases=phases, legend=False, phase_fontsize=12.5)
    ax.set_xticks([0, 45, 90, 115, 150, 180])
    ax.set_xlabel("Elapsed time (s)")
    ax.set_ylabel("Response (units)")
    header_bottom = titled(
        fig,
        "Response timecourse with 95% ribbons",
        subtitle="Shaded protocol epochs and direct endpoint labels; synthetic curves",
    )
    fit_under_header(fig, header_bottom)
    fig.subplots_adjust(right=0.75)
    label_band_ends(ax, bands, fontsize=13.5)
    render(fig, "24_timecourse_bands")


def magazine_canvas() -> None:
    """Asymmetric 2+3 Nature double-column plate (183 mm) built with FigureCanvas."""
    from examples.data import ROUNDS, scores_by_round
    from ogviz.layout.axis_text import AxisText

    global _LAST_STEM
    t, traces, epochs = epoch_timecourse()
    coupled = coupled_variables()
    round_scores = scores_by_round()
    skewed = skewed_groups()
    print_axis = AxisText(category_tick=7.5, value_tick=7.5, category_title=8.5)

    with venue_style("nature_double") as v:
        cv = FigureCanvas.for_venue(
            v,
            height_mm=118.0,
            left=13.5,
            right=5.5,
            top=10.0,
            bottom=11.0,
        )
        top_l, top_r = cv.row(10.0, 41.0, ratios=(0.56, 0.44), gap=16.0)
        bot_l, bot_m, bot_r = cv.row(67.0, 38.0, count=3, gap=15.0)

        # Panel a: continuous timecourse with shaded epochs and 95% confidence ribbons.
        bands = [
            Band(name, t, mean, low, high, colour)
            for (name, (mean, low, high)), colour in zip(
                traces.items(), (SERIES[0], SERIES[3]), strict=True
            )
        ]
        phases = [
            Phase(start, end, label, color="#F3F2EC" if idx % 2 == 0 else "#EAE6D8")
            for idx, (start, end, label) in enumerate(epochs)
        ]
        band_panel(top_l, bands, phases=phases, legend=False, phase_fontsize=6.5)
        top_l.set_xticks([0, 45, 90, 115, 150, 180])
        top_l.set_xlabel("Elapsed time (s)", fontsize=8.5, fontweight="bold")
        top_l.set_ylabel("Response (units)", fontsize=8.5, fontweight="bold")
        top_l.tick_params(labelsize=7.5)
        top_l.legend(
            loc="lower left",
            bbox_to_anchor=(0.0, 1.01),
            ncol=2,
            frameon=False,
            fontsize=6.8,
            handlelength=1.4,
            columnspacing=1.0,
        )

        # Panel b: four-method comparison with distinct colourblind-safe per-bar colours.
        values = np.array([54.2, 62.8, 78.4, 88.6])
        errors = np.array([3.6, 3.1, 2.8, 2.4])
        bar_panel(
            top_r,
            [Series("Recovery", values, [SERIES[4], SERIES[1], SERIES[2], SERIES[0]], errors)],
            ["Base", "Var A", "Var B", "Joint"],
            rounded=True,
            emphasis=3,
            error_width=0.9,
            error_capsize=2.5,
        )
        top_r.set_yticks(scale_ticks(100))
        top_r.set_ylim(0.0, 106.0)
        for text in top_r.texts:
            text.set_fontsize(8.0)
        style_axis_text(top_r, "Method", text=print_axis)
        top_r.set_ylabel("Recovery (%)", fontsize=8.5, fontweight="bold")

        # Panel c: two-group scatter relationship.
        scatter_panel(
            bot_l,
            Leg(
                "Marker (z)",
                "Mass (z)",
                (
                    Cloud(
                        coupled["control"]["marker"],
                        coupled["control"]["mass"],
                        CONTROL,
                        CONTROL_EDGE,
                        "Control",
                    ),
                    Cloud(
                        coupled["treated"]["marker"],
                        coupled["treated"]["mass"],
                        TREATED,
                        TREATED_EDGE,
                        "Treated",
                    ),
                ),
            ),
            point_size=14.0,
        )
        for line in bot_l.lines:
            line.set_linewidth(1.8)
        bot_l.set_xlabel("Marker (z)", fontsize=8.5, fontweight="bold")
        bot_l.set_ylabel("Mass (z)", fontsize=8.5, fontweight="bold")
        bot_l.tick_params(labelsize=7.5)
        bot_l.legend(loc="upper left", frameon=False, fontsize=6.5, handletextpad=0.3)

        # Panel d: multi-round slopegraph.
        strands = [
            Strand(name, vals, SERIES[idx], spread)
            for idx, (name, (vals, spread)) in enumerate(round_scores.items())
        ]
        slopegraph(
            bot_m, strands, ROUNDS, end_labels=False, legend=False, line_width=1.4, marker_size=4.0
        )
        bot_m.set_xlabel("Stage", fontsize=8.5, fontweight="bold")
        bot_m.set_ylabel("Score", fontsize=8.5, fontweight="bold")
        bot_m.tick_params(labelsize=7.5)
        bot_m.legend(loc="upper left", frameon=False, fontsize=6.2, handlelength=1.4)

        # Panel e: two-group skewed violins with compact observations.
        group_violins(
            bot_r,
            _groups(skewed),
            categories=["Control", "Treated"],
            category_fontsize=7.5,
            mean_fontsize=7.0,
            mean_min_fontsize=6.5,
            mean_decimals=2,
            mean_weight="normal",
            point_kwargs={"size": 10.0, "edge_width": 0.35},
        )
        style_axis_text(bot_r, "Group", text=print_axis)
        bot_r.set_ylabel("Value (units)", fontsize=8.5, fontweight="bold")

        cv.panel_letters(size=10.5)
        cv.save(OUT, "25_magazine_canvas", dpi=240)
    _LAST_STEM = "25_magazine_canvas"


EXAMPLES = (
    # The README's own first example, so the code a new reader copies is gated like every plate.
    quickstart,
    # Violins: one panel, then two, then a grid, then a taller grid, then the two special marks.
    # The order is the order a reader builds the idea up in, not the order these were written.
    two_group_violin,
    display_units,
    violin_grid,
    violin_grid_tall,
    split_violin_pair,
    power_spectrum,
    # Bars: one series, then two, then a decorated one, then the other orientation.
    bars_with_reference,
    grouped_bars,
    metric_grid_figure,
    bar_template,
    condition_bars,
    horizontal,
    # Relationships over a continuous axis: one panel of series, then the composite built from them.
    effort_curves,
    coupling_triangle,
    # What a family of tests leaves once it is treated as a family.
    the_gate,
    # Matrices: many effects at once, then the same shape set as a table.
    effect_matrix,
    # A sequence of stages, where the shape of each series is the comparison.
    rounds_slopegraph,
    comparison_table,
    controlled_comparison,
    # Time against frequency: the one panel whose whole quantity is in the colour.
    stft_spectrogram,
    blocks_and_conditions,
    # Structural imaging & overlays.
    quantitative_slices,
    segmentation_overlays,
    # Continuous timecourses & ribbons.
    timecourse_bands,
    # Layout-free millimeter canvas for asymmetric multi-panel journal plates.
    magazine_canvas,
)


GALLERY_LEAD = (
    bar_template,
    magazine_canvas,
    quantitative_slices,
    segmentation_overlays,
    timecourse_bands,
    blocks_and_conditions,
    quickstart,
    condition_bars,
    metric_grid_figure,
    controlled_comparison,
    bars_with_reference,
    grouped_bars,
    horizontal,
    the_gate,
    violin_grid,
    violin_grid_tall,
    split_violin_pair,
    two_group_violin,
    display_units,
)


def _write_gallery_readme(stems: dict[object, str]) -> None:
    ordered = [*GALLERY_LEAD, *(ex for ex in EXAMPLES if ex not in GALLERY_LEAD)]
    lines = [
        "<!-- generated by `python -m examples`; do not edit -->",
        "[← Back to README](../README.md)",
        "",
        "# Gallery",
        "",
        "Rendered by `uv run just figures` from [`examples/__main__.py`](__main__.py).",
        "",
    ]
    for example in ordered:
        alt = example.__name__.replace("_", " ")
        doc = (example.__doc__ or "").strip().splitlines()
        caption_line = doc[0].strip() if doc else ""
        lines.append(f"### `{example.__name__}`")
        lines.append("")
        if caption_line:
            lines.extend([caption_line, ""])
        lines.extend([f"![{alt}](out/{stems[example]}.png)", ""])
    (Path(__file__).parent / "README.md").write_text("\n".join(lines))


def main() -> None:
    global _LAST_STEM
    use_house_style()
    stems: dict[object, str] = {}
    for example in EXAMPLES:
        _LAST_STEM = None
        example()
        assert _LAST_STEM is not None, f"{example.__name__} recorded no output stem"
        stems[example] = _LAST_STEM
        print(f"  {example.__name__}")
    _write_gallery_readme(stems)
    print(f"{len(EXAMPLES)} examples -> {OUT}")


if __name__ == "__main__":
    main()
