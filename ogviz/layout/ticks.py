"""Round-number ticks, and the display scale a stored unit is not always written in.

Two facilities that a figure needs and matplotlib does not give directly.

`round_ticks` picks exactly N round values inside the axis, instead of however many matplotlib's
locator lands on. Four labelled gridlines read; nine do not, and the count changing between panels
of one figure reads as an error.

`display_scale` — the panels' name for `format_value(scale=...)`, which is what lives here — exists
because a value's stored unit and its printed unit differ more often than not. A trace quantity is
stored in ppm and written in ppb; a volume is stored in mm3 and
sometimes written in mL. Without it an axis labelled "ppb" carries -0.002 and a printed mean reads
"-0.00" — the number is right and the figure is wrong, which is worse than a crash. The SCALE is a
display fact, so it lives here; the DATA is never touched.
"""

from __future__ import annotations

import functools
import math
import re
from typing import TYPE_CHECKING, Literal

from matplotlib.axes import Axes as MplAxes
from matplotlib.ticker import FuncFormatter, ScalarFormatter

from ogviz.orientation import is_vertical, require_linear_value_axis, value_span
from ogviz.require import require

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from matplotlib.axes import Axes

    from ogviz.orientation import Orientation

_NICE_MULTIPLES = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0)
_NICE_STEPS = sorted({m * 10.0**k for k in range(-9, 10) for m in _NICE_MULTIPLES})
INSET_FRACTION = 0.10  # keep ticks off the very ends, where a label collides with the frame


def round_ticks(low: float, high: float, count: int) -> list[float]:
    """Exactly `count` round values inside [low, high], inset from both ends.

    The steps tried run 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8 across nineteen decades, so a nice step
    exists for any span a figure can show. What has no round answer is a COUNT the span cannot hold
    — nine ticks inset into a unit range need a step under 0.1 that lands on round numbers, and
    there is none. Then the ticks come back evenly spaced and NOT round, because `count` is the
    caller's contract and silently returning fewer would break `value_ticks`' labels. A caller who
    sees decimals it did not expect asked for too many ticks.
    """
    require(
        count >= 2,
        "round_ticks needs at least two ticks",
    )
    require(
        high > low,
        f"round_ticks got an empty range [{low}, {high}] and would return {count} identical "
        "ticks, which matplotlib draws as one label.",
    )
    margin = (high - low) * INSET_FRACTION
    inner_low, inner_high = low + margin, high - margin
    for step in reversed(_NICE_STEPS):
        first = math.ceil(inner_low / step) * step
        if first + (count - 1) * step <= inner_high:
            return [first + index * step for index in range(count)]
    even = (inner_high - inner_low) / (count - 1)
    return [inner_low + even * index for index in range(count)]


# The house rule on grouping, stated once for the check that enforces it
# (`qc.typography.ungrouped_thousands`) and for the formatter that obeys it (`grouped_ticks`), so
# the two cannot disagree about what counts. A run of four or more digits not inside a decimal
# and not ending a percentage is a number a reader counts...
#
# `(?!\d)` straight after the run stops the engine BACKTRACKING into it: without it, "12000.5" was
# refused at the whole run by the decimal lookahead and then matched at "1200", so the check
# reported a number the text does not contain.
UNGROUPED = re.compile(r"(?<![\d,.])\d{4,}(?!\d)(?![\d,]*\.?\d*%)(?!\.\d)")
# ...unless it closes a hyphenated token or is glued to the letters before it, which makes it an
# identifier: sub-1007, acq-1200, sub0042_ses1 (a recording key as a dataset spells it)...
IDENTIFIER_TAIL = re.compile(r"[A-Za-z]\w*-$|[A-Za-z]$")
# ...or is four digits that could be a year, an identifier no figure says is one.
YEARS = range(1800, 2200)


def group_thousands(text: str) -> str:
    """Put a comma in every digit run `ungrouped_thousands` would report, and change nothing else.

    Exactly the check's own reading, from the same three patterns: a year, an identifier's digits
    and a decimal's fraction are left as they are, so text the check already accepts comes back
    identical.
    """

    def group(match: re.Match[str]) -> str:
        run = match.group(0)
        if len(run) == 4 and int(run) in YEARS:
            return run
        if IDENTIFIER_TAIL.search(text[: match.start()]):
            return run
        return f"{int(run):,}"

    return UNGROUPED.sub(group, text)


class _GroupedScalar(ScalarFormatter):
    """matplotlib's default number formatter, with `group_thousands` applied to what it prints.

    A SUBCLASS, not a wrapper around the axis's formatter, because matplotlib checks the type:
    `ax.ticklabel_format(...)` raises unless the formatter is a `ScalarFormatter`, so a wrapper
    would have broken every caller who adjusts the notation after a panel is drawn. Everything but
    the digits — decimals, the offset, the minus sign, which ticks carry a label — is the parent's,
    built from the same rcParams, so a tick below 1,000 is byte-identical.
    """

    def __call__(self, x, pos=None) -> str:
        return group_thousands(super().__call__(x, pos))

    def get_offset(self) -> str:
        return group_thousands(super().get_offset())


def grouped_ticks(ax: Axes, axis: Literal["x", "y"]) -> bool:
    """Group the thousands on an axis still carrying matplotlib's DEFAULT number formatter.

    Every panel here drew its value axis with matplotlib's `ScalarFormatter`, which prints 10000,
    so the package's own panels were refused by its own gate — `ungrouped_thousands` — for ticks
    the caller never wrote, on any data from 1,000 up. Every consumer called `value_ticks` by hand
    to get past it.

    Only the default formatter is changed, and it keeps its settings: a caller who set their
    own (or called `value_ticks`, which replaces it) keeps it, and so does a log axis, whose labels
    are powers and not digit runs. Returns whether it changed anything.
    """
    target = ax.xaxis if axis == "x" else ax.yaxis
    formatter = target.get_major_formatter()
    if type(formatter) is not ScalarFormatter:
        return False
    # RE-CLASSED in place rather than rebuilt: the subclass adds no state, so the instance keeps
    # every setting it had — including a `ticklabel_format` a caller applied before the panel,
    # which matplotlib exposes no public getter to copy — and the axis keeps the object it holds.
    formatter.__class__ = _GroupedScalar
    return True


def groups_its_ticks[**P, R](panel: Callable[P, R]) -> Callable[P, R]:
    """Run a panel, then `grouped_ticks` on both axes of the axes it drew on (its first argument).

    Both, not only the value axis, because the check reads both and a category axis is labelled by
    a fixed formatter this leaves alone — as it does any axis the panel or its caller formatted.
    """

    @functools.wraps(panel)
    def drawn(*args: P.args, **kwargs: P.kwargs) -> R:
        result = panel(*args, **kwargs)
        ax = args[0] if args else kwargs.get("ax")
        if isinstance(ax, MplAxes):
            grouped_ticks(ax, "x")
            grouped_ticks(ax, "y")
        return result

    return drawn


MINUS = "\u2212"  # the typographic minus matplotlib sets its own tick labels with


def typeset(text: str) -> str:
    """Swap the ASCII hyphen for a real minus, matching what matplotlib does to a tick label.

    `"{:.2f}".format(-0.3)` writes a hyphen; matplotlib writes U+2212 on the axis. A panel that
    prints its values therefore lands both glyphs in one figure, at two different widths, for the
    same sign. `axes.unicode_minus` is the rcParam that decides, so this follows it rather than
    forcing the substitution.
    """
    import matplotlib as mpl

    return text.replace("-", MINUS) if mpl.rcParams["axes.unicode_minus"] else text


def row_decimals(values: Iterable[float], *, scale: float = 1.0) -> int:
    """`auto_decimals` for a ROW of printed numbers: the precision the largest one wants.

    A row of labels takes its precision from its largest value so the row reads as one measurement
    rather than several. THREE spellings of this existed — one that skipped non-finite and zero
    values, one that skipped zeros only, and one that skipped nothing and so could never reach a
    default — and a row containing a zero got a different answer from each panel.
    Zero and non-finite values do not vote: a zero has no precision to ask about, and a NaN has
    no magnitude.
    """
    largest = max(
        (abs(value * scale) for value in values if math.isfinite(value) and value != 0),
        default=1.0,
    )
    return auto_decimals(largest)


def format_value(
    value: float,
    *,
    scale: float = 1.0,
    decimals: int | None = None,
    thousands_separator: bool = True,
    strip_trailing_zeros: bool | None = None,
    signed: bool = False,
) -> str:
    """A value in its DISPLAY unit. `scale` converts the stored unit; the data is untouched.

    A thousands separator is the HOUSE DEFAULT: from 1000 up, a number is grouped. Below 1000 the
    setting changes nothing, so this is a decision about large numbers only — and there, an
    ungrouped "1200000" has to be counted digit by digit while "1,200,000" is read at a glance.

    Pass `thousands_separator=False` for the cases where grouping is wrong: a year, an identifier, a
    part number. Those are not quantities, and nothing here can tell them apart from one.

    `signed=True` puts an explicit plus on a positive, which effect sizes and deltas want
    constantly. It is here rather than left to the caller because the obvious way to write it —
    `f"{v:+.2f}"` — silently reintroduces the ASCII hyphen this function exists to replace, and
    `one_minus_sign` then reports the figure for carrying two minus glyphs. That had already
    happened in a consumer's figure. A zero takes no sign: "+0" claims a direction it does not have.
    """
    # `decimals` reaches a format spec, where a negative count is `.-1f` and raises "Format
    # specifier missing precision" — an error naming the spec rather than the argument.
    require(
        decimals is None or decimals >= 0,
        f"format_value needs a non-negative decimals count, got {decimals}",
    )
    scaled = value * scale
    chosen_here = decimals is None
    if decimals is None:
        decimals = auto_decimals(scaled)
    text = format(scaled, f"{',' if thousands_separator else ''}.{decimals}f")
    # Stripped when the decimals were chosen HERE, kept when the caller stated a count. Stating a
    # count is stating a precision, and a row states it once for the whole row: padding [1.0, 2.5]
    # to "1.00" and "2.50" is what makes them read as one measurement, and stripping would leave
    # "1" beside "2.5". Alone, "0.550" has no such excuse — `auto_decimals` aims at three
    # significant figures, and the third one there is a zero nobody measured.
    if strip_trailing_zeros is None:
        strip_trailing_zeros = chosen_here
    # TWO rules about a zero, and conflating them is what hid the sign of a real measurement.
    #
    # A value that IS zero must not carry a minus. `-0.0` is a float artefact — it turns up at a
    # zero tick and in a difference that cancelled — and a signed "-0.00" on an axis reads as a
    # measurement. The sign goes; the decimals stay, so a row that stated a precision keeps it.
    if scaled == 0.0:
        text = format(0.0, f"{',' if thousands_separator else ''}.{decimals}f")
    if strip_trailing_zeros and "." in text:
        stripped = text.rstrip("0").rstrip(".")
        # A value that merely ROUNDS to zero at the chosen decimals is a different thing, and
        # stripping it flat is how its sign disappeared: -0.0014 at two decimals is "-0.00", which
        # says "small and negative", and "-0" says nothing at all. Measured — before this,
        # `format_value(-0.0014, decimals=2, strip_trailing_zeros=True)` returned "0".
        if scaled == 0.0 or stripped not in ("-0", "0"):
            text = stripped
    if signed and scaled > 0.0:
        text = f"+{text}"
    return typeset(text)


def auto_decimals(value: float) -> int:
    """Decimal places that keep `value` informative: more for small magnitudes, fewer for large."""
    magnitude = abs(value)
    if not math.isfinite(magnitude) or magnitude == 0:
        return 2
    return int(min(max(2 - math.floor(math.log10(magnitude)), 0), 6))


def value_ticks(
    ax: Axes,
    *,
    count: int = 4,
    scale: float = 1.0,
    decimals: int | None = None,
    thousands_separator: bool = True,
    strip_trailing_zeros: bool | None = None,
    orientation: Orientation = "vertical",
) -> list[float]:
    """Place `count` round ticks on the value axis, labelled in the display unit.

    Call it after the limits are final — it reads them. Returns the tick positions in DATA units,
    so a caller can reuse them; the labels are what carry the scale.

    `strip_trailing_zeros` defaults to `format_value`'s rule rather than to True, which is the fix
    for a contradiction between the two: `format_value` documents that a decimal count the CALLER
    stated is a statement of precision and must be kept, and this function then passed True
    unconditionally and threw it away. Measured — `value_ticks(ax, count=4, decimals=2)` on a 0-3
    axis wrote `0.6 1.2 1.8 2.4` where the caller had asked for `0.60 1.20 1.80 2.40`. The argument
    was supported, documented, and overridden by its own caller.
    """
    require_linear_value_axis(ax, orientation, "value_ticks")
    # SORTED. An inverted axis — depth, rank, anything read downward — returns its limits high
    # first, and `round_ticks` refused that as an empty range. The span is what is being labelled;
    # which way it runs belongs to the axis, and setting ticks does not change it.
    low, high = sorted(value_span(ax, orientation))
    positions = round_ticks(float(low), float(high), count)
    labels = [
        format_value(
            position,
            scale=scale,
            decimals=decimals,
            thousands_separator=thousands_separator,
            strip_trailing_zeros=strip_trailing_zeros,
        )
        for position in positions
    ]
    if is_vertical(orientation):
        ax.set_yticks(positions)
        ax.set_yticklabels(labels)
    else:
        ax.set_xticks(positions)
        ax.set_xticklabels(labels)
    return positions


def _lowest_tick_is_zero(ax: Axes, axis: Literal["x", "y"]) -> bool:
    """Whether the lowest tick this axis actually draws is zero.

    The lowest tick of each axis is the one at the bottom-left corner, so asking this of BOTH axes
    asks whether the corner prints zero twice. It deliberately does not also require the tick to sit
    exactly at the axis limit: a panel with any margin at all — the spectrogram's is 0.4% of the
    span — puts the tick a hair inside, and the two zeros still land in the same corner.
    """
    low, high = sorted(ax.get_xlim() if axis == "x" else ax.get_ylim())
    ticks = ax.get_xticks() if axis == "x" else ax.get_yticks()
    # SORTED, because `get_xticks` returns them in the order they were set and a caller may set
    # them in any order. Reading `inside[0]` of an unsorted list asks about the first tick WRITTEN,
    # which is not the question the name asks and is not the label in the corner.
    inside = sorted(float(tick) for tick in ticks if low <= float(tick) <= high)
    return bool(inside) and abs(inside[0]) < (high - low) * 1e-9


def settle_corner_tick(ax: Axes) -> bool:
    """Stop the two axes printing zero twice, in two spellings, in the same corner.

    THE CORNER IS A COLLISION NOBODY OWNS. A tick label is centred on its tick, so the one at the
    left end of the axis puts half its width to the LEFT of the panel — straight into the column
    where the y tick labels sit. On a panel whose axis starts exactly at its first tick, which is
    any image or mesh drawn to fill its axes, the two zeros end up on top of each other: measured on
    a spectrogram, the y axis's "0" and the x axis's "0.00" overlapped by 7 px.

    NEITHER GATE CATCHES IT, and both are right not to. `text_overlaps` is a same-ROW rule and these
    two sit diagonally — `_horizontal_gap` excludes exactly this pair on purpose, because the usual
    corner pair is diagonally apart and fine. `colliding_ink` asks about shared PIXELS, and the
    glyphs miss each other inside boxes that do overlap. So the figure is cramped, legibly wrong,
    and passes: a defect that belongs to whoever draws the panel.

    Separating them is not enough, because THE DUPLICATE IS THE DEFECT. When both axes begin at
    zero, the corner states the same origin twice and disagrees with itself about how to spell it —
    "0" against "0.00", the difference being only that the two axes carry different decimals. So the
    x axis's copy is dropped: its origin is already given by the panel's left edge, whereas 0 on the
    frequency axis is a reading (the transform includes DC) and has to stay. Every other x tick is
    untouched, so the scale is still stated.

    When the corner is NOT a doubled zero there is nothing redundant to drop, and the first label is
    merely off the panel — left-aligning it moves it fully inside and costs nothing, since the tick
    still marks the same value. Either way the ticks are FIXED first, because both the text and the
    alignment are properties of a `Text` that a later re-tick would replace; pinning the locations
    means a `tight_layout` after this cannot undo it.

    Returns whether anything changed, so a caller can tell the no-op case from the fixed one.
    """
    low, high = sorted(ax.get_xlim())
    inside = sorted(float(tick) for tick in ax.get_xticks() if low <= float(tick) <= high)
    if not inside:
        return False

    if _lowest_tick_is_zero(ax, "x") and _lowest_tick_is_zero(ax, "y"):
        texts = list(ax.xaxis.get_major_formatter().format_ticks(inside))
        texts[0] = ""
        ax.set_xticks(inside, labels=texts)
        return True

    ax.set_xticks(inside)
    labels = [label for label in ax.get_xticklabels() if label.get_text()]
    if not labels:
        return False
    labels[0].set_horizontalalignment("left")
    return True


_SI_TIERS: tuple[tuple[float, str], ...] = (
    (1e15, "P"),
    (1e12, "T"),
    (1e9, "G"),
    (1e6, "M"),
    (1e3, "k"),
)


def format_si(value: float, *, unit: str = "", decimals: int | None = None) -> str:
    """Format `value` with compact SI suffixes (`k`, `M`, `G`, `T`, `P`) and a real minus sign.

    Replaces scientific notation (`1e12`) and unwieldy four-digit prefixes (`10000G`) with compact
    stepped suffixes (`1T`, `10T`, `50k`). Zero is always unsigned (`"0"`). When `decimals` is
    omitted, trailing zeros are trimmed so ticks read `"200G"` and `"1.5k"` instead of `"200.0G"`.
    """
    require(
        decimals is None or decimals >= 0,
        f"format_si needs a non-negative decimals count, got {decimals}",
    )
    if not math.isfinite(value):
        return str(value)
    if value == 0.0:
        core = format(0.0, f".{decimals}f") if decimals is not None else "0"
        return f"{core}{unit}"

    sign = "-" if value < 0 else ""
    magnitude = abs(value)
    suffix = ""
    scaled = magnitude
    for index, (scale, prefix) in enumerate(_SI_TIERS):
        if magnitude >= scale:
            scaled = magnitude / scale
            suffix = prefix
            if decimals is not None and round(scaled, decimals) >= 1000.0 and index > 0:
                next_scale, next_prefix = _SI_TIERS[index - 1]
                scaled = magnitude / next_scale
                suffix = next_prefix
            break
    else:
        if decimals is not None and round(scaled, decimals) >= 1000.0:
            scaled = magnitude / 1e3
            suffix = "k"

    if decimals is None:
        if abs(scaled - round(scaled)) < 1e-9:
            number = str(round(scaled))
        else:
            places = 1 if scaled >= 10.0 else 2
            number = f"{scaled:.{places}f}".rstrip("0").rstrip(".")
    else:
        number = f"{scaled:.{decimals}f}"

    return typeset(f"{sign}{number}{suffix}{unit}")


def si_ticks(
    ax: Axes,
    axis: Literal["x", "y"] = "x",
    *,
    unit: str = "",
    decimals: int | None = None,
) -> None:
    """Format an axis with compact SI suffixes (`50k`, `200G`, `1T`) via `format_si`."""
    require(axis in ("x", "y"), f"axis must be 'x' or 'y', got {axis!r}")
    target = ax.xaxis if axis == "x" else ax.yaxis
    target.set_major_formatter(
        FuncFormatter(lambda value, _pos: format_si(float(value), unit=unit, decimals=decimals))
    )


def percent_ticks(
    ax: Axes,
    axis: Literal["x", "y"] = "y",
    *,
    fraction: bool = True,
    decimals: int | None = None,
) -> None:
    """Format an axis as percentages (`0.1%`, `1%`, `10%`, `100%`) instead of `1e-3`..`1e0`.

    Set `fraction=True` (default) when data live in `[0, 1]` and should print as `0%`..`100%`;
    set `fraction=False` when data are already in percentage points.
    """
    require(axis in ("x", "y"), f"axis must be 'x' or 'y', got {axis!r}")
    factor = 100.0 if fraction else 1.0
    target = ax.xaxis if axis == "x" else ax.yaxis
    target.set_major_formatter(
        FuncFormatter(
            lambda value, _pos: f"{format_value(float(value), scale=factor, decimals=decimals)}%"
        )
    )


def multiplier_ticks(
    ax: Axes,
    axis: Literal["x", "y"] = "y",
    *,
    decimals: int | None = None,
) -> None:
    """Format ratio or speedup ticks with the multiplication sign (U+00D7, e.g. 1x, 5x, 10x)."""
    require(axis in ("x", "y"), f"axis must be 'x' or 'y', got {axis!r}")
    target = ax.xaxis if axis == "x" else ax.yaxis
    target.set_major_formatter(
        FuncFormatter(lambda value, _pos: f"{format_value(float(value), decimals=decimals)}\u00d7")
    )
