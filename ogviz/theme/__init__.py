"""The house look: canvas, ink, type, grid, and the guard that stops a figure shipping broken.

One `use_house_style()` call sets every rcParam a figure should not restate. Everything a
project varies — group colours, series colours — is a value here, not a decision re-made in
each builder.

Font stacks hold only families that register a real regular AND bold face. macOS ships Avenir
Next and Helvetica Neue as `.ttc` collections from which matplotlib resolves a single weight
(Avenir Next resolves to 700), so choosing them renders every string bold and erases the weight
contrast the style is built on. `DejaVu` closes each stack because matplotlib bundles it — the
figures render the same on a machine with no system fonts.
"""

from __future__ import annotations

import colorsys
import threading
import warnings
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Literal

import matplotlib as mpl

from ogviz.require import require

if TYPE_CHECKING:
    from collections.abc import Iterator

WARM_CANVAS = "#FCFCFA"  # the house page: less glare, and saturated marks sit forward on it
PAPER_WHITE = "#FFFFFF"  # for manuscript submission only — see `use_house_style`
CANVAS = WARM_CANVAS
INK = "#141413"
MUTED_INK = "#5C5B57"
GRID = "#E7E5DD"
PANEL_FILL = "#F3F2EC"

# Dark imaging plate palette, reserved for grayscale tomographic or microscopy slices whose black
# air background matches a dark slate plate instead of punching a dark rectangle into white paper.
DARK_CANVAS = "#111317"
DARK_INK = "#EDEFF2"
DARK_MUTED_INK = "#A7B0BC"
DARK_BORDER = "#444B56"
ORIENT_ACCENT = "#D8C27A"

DISPLAY_FONTS: tuple[str, ...] = ("Arial", "Verdana", "DejaVu Sans")
SERIF_FONTS: tuple[str, ...] = ("Georgia", "DejaVu Serif")

TITLE_SIZE = 27
PANEL_TITLE_SIZE = 20
SUBTITLE_SIZE = 19
AXIS_LABEL_SIZE = 18
TICK_SIZE = 16
VALUE_LABEL_SIZE = 17  # value labels printed against a bar
# The printed mean under a violin IS the number the panel exists to report, so it is set larger
# than a label that merely annotates a mark.
MEAN_LABEL_SIZE = 20
STAR_SIZE = 22
# "n.s." is a WORD where "***" is three glyphs, and a word set at glyph size reads as roughly twice
# the mark: same point size, several times the ink. Sized down so the two carry equal weight on a
# panel where some comparisons clear the threshold and some do not.
WORD_LABEL_SIZE = 13
# Padding around a value label's opaque knockout box. matplotlib measures a boxstyle `pad` in
# FONT-SIZE units, not points: 1.5 here meant 1.5 x 17 pt of padding on every side, a rectangle
# large enough to erase the tick labels below the axes and punch holes in the spine.
KNOCKOUT_PAD = 0.18

# Categorical series with no intrinsic meaning. Ordered for maximum separation at n=2 and n=3.
# The fifth is a plum rather than the violet it used to be: violet and the first blue read as
# distinct here and land 0.10 apart under deuteranopia, which is a single colour to a reader.
# Checked by `ogviz.color.indistinguishable_series`, which found it.
SERIES: tuple[str, ...] = ("#2E7CE0", "#EFA607", "#14A97C", "#ED6B3B", "#9B3B8F")
REFERENCE = "#9BA3AE"  # a de-emphasised cool slate neutral that stays solid on warm paper


def identity_colors(
    count: int, *, saturation: float = 0.42, value: float = 0.93
) -> tuple[str, ...]:
    """`count` colours around the hue wheel, for marks that carry an IDENTITY rather than a meaning.

    The case is a repeated-measures panel: the same subject appears in every violin, and giving each
    one a colour lets a reader follow a single subject across the conditions. That is a different
    job from `SERIES`, which names a handful of things a legend will list, and it wants the opposite
    properties — dozens of colours, none of them meaning anything, none of them ever looked up.

    So this is NOT checked with `indistinguishable_series` and must not be. Two of forty hues being
    confusable costs a reader nothing, because no dot is ever identified by its colour alone; the
    colour says only "these two dots are the same subject", and that reading survives a pair of
    neighbouring hues. Run that check on anything a legend names, including a subset of these if a
    figure ever calls one out by name.

    Pastel by default — `saturation` low and `value` high — because these sit ON a violin body and
    over its central marks. At full saturation forty dots out-shout the distribution they are drawn
    to describe, which is the wrong way round: the cloud is the texture, the violin is the claim.
    """
    # AT LEAST ONE, as `series_colors` requires. `count >= 0` let zero through and returned `()`,
    # which reads as a palette rather than as a mistake: a caller looping over the result draws
    # nothing at all and nothing says why. The two functions answer the same shape of question and
    # disagreed about the empty case.
    require(count > 0, f"identity_colors needs a count of at least one, got {count}")
    hues = (index / count for index in range(count))  # endpoint excluded: hue 1.0 IS hue 0.0
    return tuple(
        "#{:02X}{:02X}{:02X}".format(*(round(channel * 255) for channel in rgb))
        for rgb in (colorsys.hsv_to_rgb(hue, saturation, value) for hue in hues)
    )


# The line panel's own order, which leads WARM rather than with the blue: a benchmark chart is read
# as "this one, against those", and the leading series should arrive first. Three of the first five
# are shared with `SERIES` above; the two that differ are the first two.
#
# Here rather than as a literal inside `panels.lines.series_colors`, which is where it lived. A
# package whose stated rule is that colour is a `theme` decision had one of its two palettes in a
# function body, out of reach of the note above recording that `indistinguishable_series` was run
# against the other one.
#
# THE LAST THREE ARE DARK TWINS OF HUES ALREADY IN USE, and that is a finding rather than a
# compromise. Extended from five because `series_colors` used to index this modulo its length, so a
# sixth series silently repeated the first — two lines a reader takes for one, on a figure the whole
# gate passes, because `indistinguishable_series` skips pairs that are already close and identical
# is the limit of that.
#
# Searched 4320 candidates for the additions, requiring every new pair to clear 0.216 — the tightest
# pair the five already had, which is stricter than the 0.18 the check enforces — against normal
# vision AND all three simulated deficiencies. 1019 cleared it, and NONE of them is a new hue
# family: every rose, indigo and moss green that reads as a distinct colour to normal vision
# collapses onto one of the five under some deficiency. Twelve hand-picked ones were tried first and
# all twelve failed, the roses onto the teal under tritanopia and the greens onto the orange-red
# under deuteranopia. What survives is darker, duller versions of hues already here — which is the
# paired-palette pattern, and is what the constraint permits.
#
# So five is near the practical ceiling for a categorical palette that must survive three
# deficiencies, and eight is the honest maximum. The floor across all eight is 0.216, unchanged.
#
# FIVE of the new pairs are bound by TRITANOPIA, tightest at 0.224 — and `ogviz.color` simulates
# tritanopia with a single-matrix construction the literature reserves for the red-green
# deficiencies. If that is ever corrected to Brettel's two half-planes, these are the pairs to
# re-measure first.
LINE_SERIES: tuple[str, ...] = (
    "#E8552D",  # warm lead
    "#F0A800",  # amber
    "#2E7CE0",  # blue
    "#9B3B8F",  # plum
    "#14A97C",  # teal
    "#1D3DBF",  # deep navy
    "#8C1515",  # oxblood
    "#BFBF56",  # khaki
)


# A conditions table wants a tick and a cross, and the display stack cannot draw them. Verified
# against the font `findfont` actually returns on this machine: Arial has NO U+2713 ✓, U+2717 ✗,
# U+25C6 ◆ or U+2605 ★, and matplotlib renders a missing glyph as a tofu box. Present and safe in
# Arial: U+00D7 multiply, U+25CF/U+25CB circles, U+25A0/U+25A1 squares, U+25B2/U+25BC triangles,
# U+2212 minus, U+2022 bullet, U+2020 dagger, U+2014 em dash.
#
# The answer is not "use a filled circle instead", which is what a project reduced to when it hit
# this — ●/○ is strictly worse at saying has/lacks than ✓/✗. It is to draw those two characters in a
# font that has them. `DejaVu Sans` is the one font this package can promise, because matplotlib
# BUNDLES it, so it is on every machine that can run any of this.
YES = "✓"  # ✓
NO = "✗"  # ✗
GLYPH_FAMILY = "DejaVu Sans"  # matplotlib bundles it; unlike the display stack it has the marks
# Semantic, not raw colour: a caller says what a cell MEANS and the palette stays this package's
# decision. Both are dark enough to read as ink on the page rather than as highlighting.
GOOD = "#2E7D4F"
BAD = "#B3261E"


@lru_cache(maxsize=8)
def _face_at(path: str):
    """An opened font face, cached by path.

    BOUNDED, where this was a bare module-level dict that only ever grew. A process resolves a
    handful of font paths, so the growth was never the real problem — the problem was that nothing
    said what the ceiling was, and an unbounded cache keyed by a string is the shape that becomes
    one. Eight is well past what any run needs and is a number rather than a hope.
    """
    from matplotlib.ft2font import FT2Font

    return FT2Font(path)


def _display_face():
    """The font file the display stack actually resolves to, opened once.

    The PATH is re-resolved every call and only the opened face is cached, which is deliberate:
    `font.sans-serif` is an rcParam and `use_house_style(...)` or a test's `pinned_font` can change
    it mid-process. Caching the resolution would answer for the style that was in force at the
    first call.
    """
    from matplotlib.font_manager import FontProperties, findfont

    return _face_at(findfont(FontProperties(family=list(mpl.rcParams["font.sans-serif"]))))


def family_for(text: str) -> str | None:
    """The family `text` has to be set in, or None when the display font can draw it all.

    The PROACTIVE half of `glyphs_must_render`, which only fails at save time — by then the figure
    is built and the caller is reading an assertion instead of getting a readable mark. Asked
    through matplotlib's own `FT2Font.get_char_index`, which returns 0 for a character the face has
    no glyph for, so it needs no dependency this package does not already have.

    Returns a family rather than a boolean because the useful answer is what to do about it.
    """
    face = _display_face()
    if all(face.get_char_index(ord(character)) for character in text):  # type: ignore[attr-defined]
        return None
    return GLYPH_FAMILY


def page_color() -> str:
    """The page colour in force RIGHT NOW, read from rcParams rather than the constant.

    Halos and the median dot are the page showing through, so they have to follow
    `use_house_style(canvas=...)`. Reading a module constant would freeze them at import and
    leave white marks on a coloured page.
    """
    # Indexed, not `.get(..., CANVAS)`: `figure.facecolor` is always present in rcParams, so the
    # default could never fire, and if it ever could this would quietly return a colour that
    # disagrees with the figure instead of saying so.
    return str(mpl.rcParams["figure.facecolor"])


def knockout_bbox(
    *,
    facecolor: str | None = None,
    pad: float = KNOCKOUT_PAD,
    boxstyle: str = "square",
) -> dict[str, Any]:
    """Opaque page-coloured `bbox` dict for direct labels crossing gridlines or reference lines.

    Pass the returned dict straight to `ax.text(..., bbox=knockout_bbox())`. Defaults to the active
    `page_color()` so light, paper-white, and dark canvases match automatically.
    """
    return {
        "facecolor": page_color() if facecolor is None else facecolor,
        "edgecolor": "none",
        "pad": pad,
        "boxstyle": boxstyle,
    }


def is_dark_color(color: object) -> bool:
    """Whether `color` has low enough luminance to need light ink on top of it."""
    from matplotlib.colors import to_rgba

    red, green, blue, _alpha = to_rgba(color)  # type: ignore[arg-type]
    return (0.2126 * red + 0.7152 * green + 0.0722 * blue) < 0.30


SVG_SALT = "ogviz"  # the default id salt; any fixed string gives reproducible bytes


def use_reproducible_svg(salt: str = SVG_SALT) -> None:
    """Make an SVG re-render the same bytes: fix the salt matplotlib randomises its ids with.

    Its own call rather than a line inside one of the halves. It landed in `use_house_ink`, which is
    a colour decision, and the project most likely to need it is the one that takes ink ALONE
    because it must pin its own font to matplotlib's bundled DejaVu — for byte-identical SVGs across
    machines, which is this same requirement, one layer up. A project that pins its own COLOURS and
    takes the house type got nothing, and had no way to find out why its gallery still churned.

    Both halves call it, so `use_house_style()` and either half on its own all still set it.

    `salt` is the string the ids are derived from. Any fixed one makes the bytes reproducible; a
    project whose SVGs are already committed under its own salt passes that one, since changing the
    salt rewrites every id in every file. Every style function takes it as `svg_salt=` and hands it
    through — projects were setting `svg.hashsalt` again after each call, which the next call to a
    half silently undid.
    """
    # A fixed salt makes matplotlib's clip-path ids a function of the figure instead of the run, so
    # re-rendering an unchanged figure rewrites the same bytes and `git diff` on a committed gallery
    # shows only what actually changed. `save` drops the date stamp, which is the other half.
    mpl.rcParams["svg.hashsalt"] = salt
    # And text stays TEXT rather than being traced into outlines. This sat in `use_house_type` until
    # 2026-08-07, which was the same misfiling the salt had: it is a SERIALISATION decision, not a
    # typographic one, and the project most likely to need it is the one that calls neither type
    # function because it pins its own family for byte-identical output. That project got
    # matplotlib's default instead — every glyph in every SVG traced to a `<path>`, not one `<text>`
    # element in the figure set — and with it a whole class of verification that silently passes:
    # diffing the text of two SVGs to see what a bump changed compares nothing against nothing.
    mpl.rcParams["svg.fonttype"] = "none"
    # Embed TrueType fonts in PDF and PostScript vector exports (type 42 instead of matplotlib's
    # default type 3 bitmap outlines) so manuscript PDFs keep selectable, crisp text at every zoom.
    mpl.rcParams["pdf.fonttype"] = 42
    mpl.rcParams["ps.fonttype"] = 42


StyleScale = Literal["plate", "slide", "compact", "paper"]

STYLE_SCALES: dict[str, float] = {
    "plate": 1.0,
    "slide": 0.80,
    "compact": 0.68,
    "paper": 0.50,
}


def _resolve_scale(scale: float | StyleScale) -> float:
    if isinstance(scale, str):
        require(
            scale in STYLE_SCALES,
            f"unknown typography scale {scale!r}; choose one of {tuple(STYLE_SCALES)} or a float",
        )
        return STYLE_SCALES[scale]
    require(
        not isinstance(scale, bool) and scale > 0.0,
        f"typography scale must be positive, got {scale!r}",
    )
    return float(scale)


def use_house_type(*, svg_salt: str = SVG_SALT, scale: float | StyleScale = 1.0) -> None:
    """Set the TYPOGRAPHY every house figure shares: families, sizes, weight.

    Separate from the ink because a project can be unable to take it. One that stacks its
    significance brackets by measuring rendered ink extents is calibrated against a particular
    font's metrics — change the family and its stars collide — and one that needs byte-identical
    SVGs across machines must resolve to matplotlib's bundled DejaVu rather than to a font that may
    or may not be installed. Either has to pin its own family.

    Pass `scale="slide"` (0.80x), `scale="compact"` (0.68x), `scale="paper"` (0.50x, for 1:1
    manuscript column-width authoring), or a positive float to scale the house font sizes uniformly
    without manually overriding each rcParam.

    Bundled with the colours, that meant such a project could call NOTHING, and one did: it
    hand-rolled the ink instead, in one of its two renderers, so its two-panel figures used the
    house near-black and its condition grids inherited matplotlib's pure #000000. Two blacks in one
    paper, side by side, undetected for months because each renderer was internally consistent.

    `svg.fonttype` used to be set here, and moved to `use_reproducible_svg` on 2026-08-07 — see
    there for why keeping it with the type was exactly backwards.
    """
    factor = _resolve_scale(scale)
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": list(DISPLAY_FONTS),
            "font.serif": list(SERIF_FONTS),
            "axes.labelsize": AXIS_LABEL_SIZE * factor,
            "axes.labelweight": "bold",
            "axes.titlesize": PANEL_TITLE_SIZE * factor,
            "axes.titleweight": "bold",
            "figure.titlesize": TITLE_SIZE * factor,
            "figure.titleweight": "bold",
            "xtick.labelsize": TICK_SIZE * factor,
            "ytick.labelsize": TICK_SIZE * factor,
            "legend.fontsize": TICK_SIZE * factor,
        }
    )
    use_reproducible_svg(svg_salt)


def use_house_ink(canvas: str = CANVAS, *, svg_salt: str = SVG_SALT) -> None:
    """Set the COLOURS and the weights every house figure shares — everything but the type.

    `canvas` defaults to the warm page, which is what these figures are read on: it cuts glare and
    keeps saturated marks forward. Pass `PAPER_WHITE` when exporting for a manuscript — a journal
    typesets on white, and there the warm page becomes a visible grey rectangle.

    Which colour is right depends on the destination; what matters is that ONE call decides it for
    every figure in a project, since three projects each picking their own is how a set of figures
    stops looking like a set. That argument is the reason this half is callable on its own: a
    project pinning its own font still gets one source of truth for ink instead of five hex values
    copied into its own module.
    """
    mpl.rcParams.update(
        {
            "figure.facecolor": canvas,
            "savefig.facecolor": canvas,
            "axes.facecolor": canvas,
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.edgecolor": INK,
            "axes.linewidth": 1.6,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": INK,
            "ytick.color": INK,
            "xtick.major.size": 0.0,
            "ytick.major.size": 4.0,
            "ytick.major.width": 1.2,
            "grid.color": GRID,
            "grid.linewidth": 1.0,
            "legend.frameon": False,
        }
    )
    use_reproducible_svg(svg_salt)


def use_house_style(
    canvas: str = CANVAS,
    *,
    svg_salt: str = SVG_SALT,
    scale: float | StyleScale = 1.0,
) -> None:
    """Both halves, which is what a project with no constraint on its font wants. Call once.

    Unchanged in what it sets — `use_house_ink` plus `use_house_type` is exactly the set this always
    wrote, and a test holds that so the split cannot drift into a difference.
    """
    use_house_ink(canvas, svg_salt=svg_salt)
    use_house_type(svg_salt=svg_salt, scale=scale)


@contextmanager
def house_style(
    canvas: str = CANVAS,
    *,
    svg_salt: str = SVG_SALT,
    scale: float | StyleScale = 1.0,
) -> Iterator[None]:
    """`use_house_style()` for the duration of a `with` block, then put rcParams back.

    `use_house_style()` writes global state, so a process that renders one figure in this style
    and another in a project's own cannot use it twice. This scopes it.
    """
    with mpl.rc_context():
        use_house_style(canvas, svg_salt=svg_salt, scale=scale)
        yield


def use_dark_style(
    canvas: str = DARK_CANVAS,
    *,
    svg_salt: str = SVG_SALT,
    scale: float | StyleScale = 1.0,
) -> None:
    """House typography paired with the dark imaging-plate palette (`DARK_CANVAS` / `DARK_INK`).

    Intended for grayscale image slices and quantitative overlays whose air background is dark.
    Standard charts stay on the light page via `use_house_style`.
    """
    use_house_type(svg_salt=svg_salt, scale=scale)
    mpl.rcParams.update(
        {
            "figure.facecolor": canvas,
            "savefig.facecolor": canvas,
            "axes.facecolor": canvas,
            "text.color": DARK_INK,
            "axes.labelcolor": DARK_INK,
            "axes.edgecolor": DARK_BORDER,
            "axes.linewidth": 1.0,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": DARK_INK,
            "ytick.color": DARK_INK,
            "xtick.major.size": 3.0,
            "ytick.major.size": 3.0,
            "grid.color": DARK_BORDER,
            "grid.linewidth": 0.8,
            "legend.frameon": False,
        }
    )


@contextmanager
def dark_style(
    canvas: str = DARK_CANVAS,
    *,
    svg_salt: str = SVG_SALT,
    scale: float | StyleScale = 1.0,
) -> Iterator[None]:
    """`use_dark_style()` scoped to a `with` block, restoring prior rcParams on exit."""
    with mpl.rc_context():
        use_dark_style(canvas, svg_salt=svg_salt, scale=scale)
        yield


_GLYPH_CAPTURE: ContextVar[list[str] | None] = ContextVar("glyph_capture", default=None)
_GLYPH_LOCK = threading.RLock()
_GLYPH_DEPTH = 0
_PRIOR_SHOWWARNING: Any = None
_ADDED_GLYPH_FILTER: Any = None


def _dispatch_glyph_warning(
    message: Warning | str,
    category: type[Warning],
    filename: str,
    lineno: int,
    file: Any = None,
    line: str | None = None,
) -> None:
    text = str(message)
    bucket = _GLYPH_CAPTURE.get()
    if bucket is not None and "missing from font" in text:
        bucket.append(text)
        return
    if _PRIOR_SHOWWARNING is not None:
        _PRIOR_SHOWWARNING(message, category, filename, lineno, file=file, line=line)


@contextmanager
def glyphs_must_render() -> Iterator[None]:
    """Turn matplotlib's missing-glyph warning into a failure for the wrapped save.

    A character absent from the resolved font is drawn as a tofu box and the figure ships
    looking broken - "R2* (s⁻¹)" did, because Arial has no U+207B. Matplotlib only warns, and a
    warning in a figure build scrolls past. Write the exponent as mathtext instead.

    Thread-safe and context-isolated via a ContextVar bucket and lock-guarded hook refcount, so
    concurrent renders in a web server cannot attribute one thread's missing glyph to another or
    clobber each other's warning filters, while leaving unrelated filters (such as
    `-W error::DeprecationWarning`) untouched.
    """
    global _GLYPH_DEPTH, _PRIOR_SHOWWARNING, _ADDED_GLYPH_FILTER

    bucket: list[str] = []
    token = _GLYPH_CAPTURE.set(bucket)
    with _GLYPH_LOCK:
        if _GLYPH_DEPTH == 0:
            _PRIOR_SHOWWARNING = warnings.showwarning
            warnings.showwarning = _dispatch_glyph_warning
            warnings.filterwarnings("always", message=".*missing from font.*")
            _ADDED_GLYPH_FILTER = warnings.filters[0]
        _GLYPH_DEPTH += 1
    try:
        yield
    finally:
        _GLYPH_CAPTURE.reset(token)
        with _GLYPH_LOCK:
            _GLYPH_DEPTH -= 1
            if _GLYPH_DEPTH == 0:
                if isinstance(warnings.filters, list) and _ADDED_GLYPH_FILTER in warnings.filters:
                    warnings.filters.remove(_ADDED_GLYPH_FILTER)
                    mutated = getattr(warnings, "_filters_mutated", None)
                    if callable(mutated):
                        mutated()
                _ADDED_GLYPH_FILTER = None
                if _PRIOR_SHOWWARNING is not None:
                    warnings.showwarning = _PRIOR_SHOWWARNING
                    _PRIOR_SHOWWARNING = None
    missing = sorted(set(bucket))
    if missing:
        # Raised, not asserted: `python -O` deletes an `assert` and would let the tofu through.
        raise AssertionError("figure text has no glyph in the house font: " + "; ".join(missing))
