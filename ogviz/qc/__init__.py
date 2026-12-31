"""Automated checks on a rendered figure, so defects are caught by the build and not by eye.

Every check answers one question about a FINISHED figure, measured from the artists that were
actually drawn. Each exists because the corresponding defect shipped at least once: a star closer to
its bracket than its neighbours, a bracket line clipped out of the axes while its star stayed, two
tick labels touching, a dot on top of the mean line.

`audit` runs them all and returns every complaint. `assert_clean` is the build gate — `save` calls
it, so a project cannot write a figure that fails one of these without being told.

This module is a FACADE and defines nothing but the registry and the runner. The checks live beside
the question they answer: `reading` for what every check has to work out first, then `significance`,
`marks`, `arrangement`, `typography`, `color` and `ink`. It held all of them until 2026-08-01, at
725 lines, with fourteen private helpers interleaved between the checks that used them.
"""

from __future__ import annotations

from inspect import signature
from typing import TYPE_CHECKING

from ogviz.layout.bounds import text_off_canvas, text_wider_than_its_panel
from ogviz.layout.caption import overflowing_text
from ogviz.layout.collision import text_over_data

# The FUNCTION, which otherwise loses its own name to the module holding it. `from ogviz.qc import
# repair` returned `ogviz.qc.repair` the module — not callable — and the README promises
# `repair(fig)` beside `audit(fig)` and `assert_clean(fig)`, which both work. Identical to the trap
# recorded in `layout/panels.py`, where `ogviz.panels` shadowed a `panels()` listed in `__all__` and
# documented as callable. `test_public_surface.py` is what stops it happening a third time.
from ogviz.layout.density import dead_space
from ogviz.layout.overlap import (
    DEFAULT_MIN_GAP,
    clipped_artists,
    text_hidden_behind_knockouts,
    text_overlaps,
)
from ogviz.layout.panels import grid_warnings
from ogviz.layout.render import ensure_rendered, one_render
from ogviz.qc.arrangement import (
    category_axis_untitled,
    header_crowds_the_panels,
    label_intrudes_neighbor,
    layout_not_applied,
    mean_rows_unaligned,
    panel_letters_misaligned,
    panels_disagree_about_ticks,
    rows_outside_their_panel,
    ticks_in_the_headroom,
    unused_value_headroom,
    value_axis_untitled,
    value_label_off_its_marks,
)
from ogviz.qc.color import (
    ambiguous_legend,
    legend_colors,
    low_text_contrast,
    non_perceptual_colormap,
    series_confusable_in_greyscale,
    series_confusable_under_cvd,
    shared_colorbar_scale_mismatch,
)
from ogviz.qc.ink import colliding_ink, drawn_but_invisible
from ogviz.qc.marks import buried_baselines, dots_off_the_marks, truncated_bar_baseline
from ogviz.qc.printed import assert_printed, unprinted
from ogviz.qc.reading import (
    GAP_TOLERANCE_PX,
    artist_name,
    bracket_tops_px,
    drawn_artists,
    is_backdrop,
    is_excused,
    knocked_out_over,
    orientation_of,
)
from ogviz.qc.repair import repair
from ogviz.qc.significance import (
    significance_gaps,
    stack_spacing,
    star_overhangs_bracket,
    undersized_stars,
    unspaced_stars,
)
from ogviz.qc.typography import (
    duplicate_tick_labels,
    figure_number_in_title,
    hairline_stroke,
    one_minus_sign,
    type_too_small,
    undersized_title,
    ungrouped_thousands,
)
from ogviz.require import require

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from matplotlib.figure import Figure

__all__ = [
    "ADVISORY_CHECKS",
    "CHECKS",
    "GAP_TOLERANCE_PX",
    "THOROUGH_CHECKS",
    "ambiguous_legend",
    "artist_name",
    "assert_clean",
    "assert_printed",
    "audit",
    "bracket_tops_px",
    "buried_baselines",
    "category_axis_untitled",
    "check_names",
    "clipped_artists",
    "colliding_ink",
    "complaints_by_check",
    "dots_off_the_marks",
    "drawn_artists",
    "drawn_but_invisible",
    "duplicate_tick_labels",
    "ensure_rendered",
    "figure_number_in_title",
    "grid_warnings",
    "hairline_stroke",
    "header_crowds_the_panels",
    "is_backdrop",
    "is_excused",
    "knocked_out_over",
    "label_intrudes_neighbor",
    "layout_not_applied",
    "legend_colors",
    "low_text_contrast",
    "mean_rows_unaligned",
    "non_perceptual_colormap",
    "one_minus_sign",
    "one_render",
    "orientation_of",
    "overflowing_text",
    "panel_letters_misaligned",
    "panels_disagree_about_ticks",
    "refusal",
    "repair",
    "rows_outside_their_panel",
    "series_confusable_in_greyscale",
    "series_confusable_under_cvd",
    "shared_colorbar_scale_mismatch",
    "significance_gaps",
    "skipped_names",
    "stack_spacing",
    "star_overhangs_bracket",
    "text_hidden_behind_knockouts",
    "text_off_canvas",
    "text_over_data",
    "text_overlaps",
    "text_wider_than_its_panel",
    "ticks_in_the_headroom",
    "truncated_bar_baseline",
    "type_too_small",
    "undersized_stars",
    "undersized_title",
    "ungrouped_thousands",
    "unprinted",
    "unspaced_stars",
    "unused_value_headroom",
    "value_axis_untitled",
    "value_label_off_its_marks",
]


CHECKS = (
    text_overlaps,
    panels_disagree_about_ticks,
    layout_not_applied,
    value_label_off_its_marks,
    unused_value_headroom,
    series_confusable_under_cvd,
    ambiguous_legend,
    non_perceptual_colormap,
    shared_colorbar_scale_mismatch,
    rows_outside_their_panel,
    mean_rows_unaligned,
    ticks_in_the_headroom,
    colliding_ink,
    text_over_data,
    overflowing_text,
    clipped_artists,
    text_off_canvas,
    text_wider_than_its_panel,
    label_intrudes_neighbor,
    text_hidden_behind_knockouts,
    significance_gaps,
    stack_spacing,
    star_overhangs_bracket,
    unspaced_stars,
    undersized_stars,
    dots_off_the_marks,
    buried_baselines,
    truncated_bar_baseline,
    one_minus_sign,
    ungrouped_thousands,
    duplicate_tick_labels,
    undersized_title,
    grid_warnings,
    category_axis_untitled,
    panel_letters_misaligned,
)

THOROUGH_CHECKS = (drawn_but_invisible,)

# Never fail a build. `guard(advise=True)` runs them and `--list-checks` names them; before this
# tuple existed the guard listed the three by hand and the CLI could not name them at all.
ADVISORY_CHECKS = (
    dead_space,
    type_too_small,
    hairline_stroke,
    figure_number_in_title,
    header_crowds_the_panels,
    low_text_contrast,
    series_confusable_in_greyscale,
    value_axis_untitled,
)


def _run(check: Callable[..., list[str]], fig: Figure, **settings: float) -> list[str]:
    """Call a check, handing it whichever settings its own signature declares.

    `audit` used to name `text_overlaps` in a conditional to give it `min_gap`. That meant the next
    check needing an option had to be added to the same condition, and a check that GAINED an option
    without being added there would be silently called with its defaults — the option would look
    supported and do nothing. Read from the signature, a check opts in by declaring the parameter.
    """
    wanted = signature(check).parameters
    return check(fig, **{name: value for name, value in settings.items() if name in wanted})


type Skip = str | Callable[..., list[str]] | Iterable[str | Callable[..., list[str]]]


def check_names() -> tuple[str, ...]:
    """The name of every check, in the order they run: gate, then thorough, then advisory.

    A check's name is its id — what `skip=` takes, what `--list-checks` prints and what the gate's
    refusal names — so it is the function's own name and there is no second vocabulary to keep in
    step with it.
    """
    return tuple(check.__name__ for check in CHECKS + THOROUGH_CHECKS + ADVISORY_CHECKS)


def skipped_names(skip: Skip | None, *, extra_names: Iterable[str] = ()) -> frozenset[str]:
    """`skip` as a set of check names, refusing a name that is no check.

    Takes a name, a check function, or any iterable of either. A bare string is ONE name: iterated
    it would be its letters, and each letter would then be refused as an unknown check, which is a
    confusing answer to `skip="colliding_ink"`. An unknown name raises rather than being ignored —
    a waiver for a check that was renamed or removed would otherwise waive nothing, silently, and
    the figure it was written for would start failing for a reason nobody connects to the rename.
    """
    if skip is None:
        return frozenset()
    entries = (skip,) if isinstance(skip, str) or callable(skip) else tuple(skip)
    asked = frozenset(entry if isinstance(entry, str) else entry.__name__ for entry in entries)
    known = set(check_names()) | set(extra_names)
    unknown = sorted(asked - known)
    require(
        not unknown,
        f"skip names no check: {', '.join(map(repr, unknown))}. "
        f"The checks are: {', '.join(check_names())}",
    )
    return asked


def complaints_by_check(
    fig: Figure,
    *,
    thorough: bool = False,
    min_gap: float = DEFAULT_MIN_GAP,
    skip: Skip | None = None,
    extra_checks: Iterable[Callable[..., list[str]]] = (),
) -> dict[str, list[str]]:
    """What `audit` returns, keyed by the check that said it. Checks with nothing to say are absent.

    This is how a caller learns WHICH check to waive: a complaint is a sentence about the figure and
    does not carry the name of the function that wrote it. Projects matched on a substring of the
    sentence instead, which ties their waiver to this package's wording.

    `extra_checks` appends project-specific check functions `(fig) -> list[str]` to the sweep so
    they share `one_render` and participate in `skip=` and `refusal` by their function name.
    """
    extras = tuple(extra_checks)
    waived = skipped_names(skip, extra_names=(check.__name__ for check in extras))
    with one_render(fig):
        checks = (*(CHECKS + THOROUGH_CHECKS if thorough else CHECKS), *extras)
        found: dict[str, list[str]] = {}
        for check in checks:
            if check.__name__ in waived:
                continue
            found.setdefault(check.__name__, []).extend(_run(check, fig, min_gap=min_gap))
    return {name: complaints for name, complaints in found.items() if complaints}


def audit(
    fig: Figure,
    *,
    thorough: bool = False,
    min_gap: float = DEFAULT_MIN_GAP,
    skip: Skip | None = None,
    extra_checks: Iterable[Callable[..., list[str]]] = (),
) -> list[str]:
    """Every complaint the checks can make about this figure.

    `thorough` adds the checks that render the figure once per artist. They are exact and slow —
    nine seconds on a six-panel grid against milliseconds for the rest — so they are asked for
    rather than paid for on every save. `python -m ogviz.qc --thorough` is the usual way in.

    `min_gap` is the least space two labels on one row may have and still read as two words. The
    default catches labels that have run together; it does not catch a figure that is merely tight,
    and "this is too crowded" has only ever been caught by eye. A project that wants breathing room
    enforced passes its own floor. It is a caller's number rather than a default because a floor
    generous enough to enforce comfort turns a figure the default passes clean into dozens of
    complaints, and one project's comfortable is another project's dense.

    `skip` waives checks BY NAME for this figure — `skip="colliding_ink"`, or a list, or the check
    functions themselves — and leaves every other check running. The alternative a caller had was
    `save(check_overlap=False)`, which drops the whole gate: a table exempted for its abutting text
    also lost the colour-vision, clipping and buried-spine checks it had no quarrel with.
    `complaints_by_check` says which check a complaint came from.

    `extra_checks` runs caller-supplied `(fig) -> list[str]` rules inside the same single-render
    sweep as `CHECKS`.

    ONE RENDER for the whole set. Every check renders first, because every check has to work when
    called on its own; run as a set that meant the canvas was drawn once per check — measured at 22
    full renders and 690 ms on a 2x3 bar grid, against 25 ms for the same answer. `one_render` holds
    the draw for the sweep. It is sound only because the checks READ, and it is the reason a check
    must not start writing to the figure without moving out of `CHECKS`.
    """
    found = complaints_by_check(
        fig, thorough=thorough, min_gap=min_gap, skip=skip, extra_checks=extra_checks
    )
    return [complaint for complaints in found.values() for complaint in complaints]


def assert_clean(
    fig: Figure,
    *,
    min_gap: float = DEFAULT_MIN_GAP,
    skip: Skip | None = None,
    extra_checks: Iterable[Callable[..., list[str]]] = (),
) -> None:
    """The build gate. Reports every complaint at once rather than the first.

    RAISED, not asserted, and the same is true of every other gate in this package. `python -O`
    deletes an `assert` statement outright, so writing the gate that way put the whole contract
    behind an interpreter flag: measured, a figure whose two labels shared 524 px of ink passed this
    function under `-O` without a word. `AssertionError` is kept as the type, since that is what
    callers already catch and what the message reads as.

    The message ends by naming the checks that complained, because that name is what `skip=` takes
    and nothing in a complaint's own sentence gives it.
    """
    found = complaints_by_check(fig, min_gap=min_gap, skip=skip, extra_checks=extra_checks)
    if found:
        raise AssertionError(refusal(found))


def refusal(found: dict[str, list[str]]) -> str:
    """Format `complaints_by_check`'s answer for `assert_clean`: every complaint tagged by check.

    Each line carries its `[check_name]` tag inline so a human or coding agent sees which rule
    raised each defect without cross-referencing the summary footer. `ogviz.guard` uses the same
    inline `[check_name]` prefix on its `FigureRejectedError` lines.
    """
    lines = [
        f"[{check_name}] {complaint}" for check_name, group in found.items() for complaint in group
    ]
    names = ", ".join(found)
    return (
        "figure QC:\n  - "
        + "\n  - ".join(lines)
        + f"\n  raised by: {names}\n"
        + f"  fix the figure, or waive a check for it by name: skip={next(iter(found))!r}"
    )
