"""Run the checks on EVERY figure that gets saved, whoever saved it.

`ogviz.save` has always audited what it writes. The gap is that a caller has to find `ogviz.save`
first, and the thing they reach for is `fig.savefig`, which is matplotlib's and knows nothing about
any of this. Three separate projects hit that: they found the panel they wanted, hand-rolled the
save, and shipped figures with defects the gate would have named.

`guard()` closes it by wrapping `Figure.savefig` itself, so the checks run on the way to disk no
matter which door the figure leaves by — including `plt.savefig`, a notebook, or a third-party
helper that saves for you.

    import ogviz
    ogviz.guard()          # from here on, every savefig is audited

or, with no code change at all (and no `import ogviz`), set `OGVIZ_GUARD=1` in the environment:
the installed `ogviz_guard.pth` startup hook loads `ogviz` and turns the guard on before the script
runs, while leaving interpreter startup untouched when `OGVIZ_GUARD` is unset. That is the form for
CI and for a paper build, where the point is that nobody has to remember.

WHY IT IS NOT ON FOR A BARE IMPORT. A library that silently changes matplotlib's behaviour the
moment it is imported is a bad neighbour: it would fail saves in code that never asked for it, break
a notebook mid-exploration, and make "why did my savefig raise" a puzzle whose answer is an import
three files away. Deliberately choosing it is one line; having it chosen for you is an unexpected
side effect. The environment variable exists so a project can make that choice once, in the place
where such choices belong.

MODES. `"raise"` refuses to write a figure that fails — the same contract `save` has. `"warn"`
writes it and reports, which is what an existing project wants on the day it turns this on, before
it has fixed anything. `"repair"` applies the fixes that have one obvious answer, re-checks, and
then behaves like `"warn"` about whatever is left.
"""

from __future__ import annotations

import functools
import os
import warnings
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Literal

from matplotlib.figure import Figure

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

Mode = Literal["raise", "warn", "repair"]
ENV_VAR = "OGVIZ_GUARD"
# The `savefig` the guard calls through to and `unguard` puts back: whatever was in place when
# `guard()` last installed over something that was not its own. It was captured once, AT IMPORT, so
# a library that wrapped `savefig` after ogviz was imported was bypassed by every guarded save, and
# `unguard` then restored the import-time method and dropped that library's wrapper for good.
_UNDERNEATH = Figure.savefig

# Set while the guard is working, so the save it performs at the end does not re-enter the wrapper
# and audit the same figure again.
#
# A `ContextVar` rather than a module-level bool, and the difference is the whole point: a plain
# global is shared by every thread, so two threads saving at once meant one set the flag and the
# other saw it set and skipped its audit ENTIRELY — writing a figure the gate never looked at, which
# is the one outcome this module exists to prevent. Each thread gets its own context, so each gets
# its own flag. `layout.render` uses the same construction for the same reason.
# NOT `ogviz_`-prefixed: that prefix is the tag vocabulary, for what a MARK means, and this is a
# scope flag. `test_tags.py` enforces it.
_AUDITING: ContextVar[bool] = ContextVar("guard_auditing", default=False)
_INSTALLED = None  # the wrapper this module put on `Figure.savefig`, if any


class FigureQuality(UserWarning):
    """What the checks found on a figure that was written anyway."""


class FigureRejectedError(AssertionError):
    """A figure failed the checks on its way to disk."""


def _complaints(
    fig: Figure,
    *,
    mode: Mode,
    min_gap: float,
    advise: bool,
    skip: frozenset[str],
    extra_checks: tuple[Callable[..., list[str]], ...] = (),
) -> list[str]:
    from ogviz.qc import complaints_by_check
    from ogviz.qc.repair import repair

    if mode == "repair":
        repair(fig)
    by_check = complaints_by_check(fig, min_gap=min_gap, skip=skip, extra_checks=extra_checks)
    found = [f"[{name}] {note}" for name, notes in by_check.items() for note in notes]
    if advise:
        from ogviz.qc import ADVISORY_CHECKS

        # Advisory, and kept separate on purpose: a deliberately airy figure is a real choice and a
        # panel holding room for a bracket is not wasting it. These never decide whether a figure is
        # written — the shipped gallery carries 76 of them and is correct.
        #
        # `type_too_small` is here rather than in `CHECKS` for the same reason and one of its own:
        # the figure it was written for and the densest figure this package ships are 1.3x apart on
        # the measurement, which is not a margin to fail a build on. See its own note.
        notes = [
            f"(advisory) [{check.__name__}] {note}"
            for check in ADVISORY_CHECKS
            if check.__name__ not in skip
            for note in check(fig)
        ]
        found = found + notes
    return found


def _missing_glyphs(figure: Figure) -> list[str]:
    """Render the figure, and report any character with no glyph in the resolved font.

    THE RENDER IS THE MEASUREMENT, which is why this replaces the guard's plain `ensure_rendered`
    rather than wrapping the write. A missing glyph is a warning matplotlib emits while laying text
    out, so it is not a property of the finished artists and no check in `CHECKS` can read it — and
    matplotlib does not necessarily emit it twice for the same text, so a wrapper around the write
    finds nothing once the figure has already been drawn. Whoever performs the FIRST render is the
    only one in a position to see it, and inside the guard that is this call.

    Returned as complaints rather than raised, so a missing glyph flows through the same `mode`
    logic as everything else: refused under `raise`, reported under `warn`.
    """
    from ogviz.layout.render import ensure_rendered
    from ogviz.theme import glyphs_must_render

    try:
        with glyphs_must_render():
            ensure_rendered(figure)
    except AssertionError as missing:
        return [str(missing)]
    return []


def guard(
    *,
    mode: Mode = "raise",
    min_gap: float | None = None,
    advise: bool = False,
    skip: str | Iterable[str] | None = None,
    extra_checks: Iterable[Callable[..., list[str]]] = (),
) -> None:
    """Audit every figure on its way to disk, whatever saved it. Idempotent.

    `min_gap` is the breathing room two labels on one row must have; leaving it out uses the house
    default, which catches labels that have run together rather than a figure that is merely tight.
    `advise=True` adds the dead-space notes, which never fail anything. `skip` waives checks by
    name for every figure the guard sees — a project-wide waiver, where `save(skip=...)` is one
    figure's — and an unknown name is refused here, when the guard is installed, not at the first
    save.

    THE TOFU CHECK IS PART OF THIS, and was not until 2026-08-12. `save` refuses a figure whose text
    has no glyph in the resolved font; the checks in `CHECKS` cannot see it, because a missing glyph
    is a warning matplotlib emits while RENDERING rather than a property of the finished artists. So
    for as long as the guard wrapped only the checks, the one protection `save` had that the checks
    do not was exactly the one a project lost by moving from `save` to `guard()` — which the README
    encourages. A figure shipped with a tofu box where a tick should be, and nothing said so.

    It honours `mode` like everything else here: a missing glyph raises under `raise` and warns
    under `warn`. That is the whole reason it is not simply `with glyphs_must_render():` around the
    write — that context manager only raises, and a guard installed to warn must keep warning.

    PROCESS-WIDE, not per thread. `mode`, `min_gap` and `advise` are closed over in the one
    `Figure.savefig` this installs, and `guarded()` swaps that class attribute for every thread at
    once. What IS per thread is the re-entry flag (`_AUDITING`), so two threads saving concurrently
    are both audited; a `with guarded(mode="warn")` in one thread changes the mode for the other
    for as long as the block lasts. A project saving from several threads under different settings
    wants `save`, which takes its settings per call.
    """
    from ogviz.layout.overlap import DEFAULT_MIN_GAP

    global _INSTALLED, _UNDERNEATH
    from ogviz.qc import skipped_names

    floor = DEFAULT_MIN_GAP if min_gap is None else min_gap
    extras = tuple(extra_checks)
    waived = skipped_names(skip, extra_names=(check.__name__ for check in extras))
    # What is in place NOW, unless it is this module's own wrapper — capturing that would make a
    # second `guard()` audit every figure twice and leave `unguard` restoring a wrapper.
    if not is_guarded():
        _UNDERNEATH = Figure.savefig
    underneath = _UNDERNEATH

    def savefig(self: Figure, *args: object, **kwargs: object) -> object:
        if _AUDITING.get():
            return underneath(self, *args, **kwargs)  # type: ignore[arg-type]
        token = _AUDITING.set(True)
        try:
            found = _missing_glyphs(self) + _complaints(
                self, mode=mode, min_gap=floor, advise=advise, skip=waived, extra_checks=extras
            )
            hard = [note for note in found if not note.startswith("(advisory)")]
            if hard and mode == "raise":
                where = args[0] if args else kwargs.get("fname", "a figure")
                # The REASONS, and only those: the advisory notes never decide anything, and listed
                # among the grounds for a refusal they read as though they had.
                raise FigureRejectedError(
                    f"ogviz.guard refused to write {where}:\n  - " + "\n  - ".join(hard)
                )
            if found:
                warnings.warn("ogviz.guard: " + "; ".join(found), FigureQuality, stacklevel=2)
            return underneath(self, *args, **kwargs)  # type: ignore[arg-type]
        finally:
            _AUDITING.reset(token)

    # The whole signature's worth of metadata, not `__doc__` alone: `help(fig.savefig)` and
    # `inspect.signature` should show matplotlib's, since the wrapper's point is to be invisible.
    functools.update_wrapper(savefig, underneath)
    _INSTALLED = savefig
    Figure.savefig = savefig  # type: ignore[method-assign, assignment]


def unguard() -> None:
    """Put back the `savefig` that `guard()` found — if what is there is ours.

    Only when `is_guarded()`: this assigned matplotlib's original unconditionally, so a call from a
    project that never guarded, or one sharing the process with another library's `savefig`
    wrapper, silently removed a wrapper this module did not install. And what goes back is what
    `guard()` wrapped, not what was there at import, for the same reason one step later.
    """
    global _INSTALLED
    if is_guarded():
        Figure.savefig = _UNDERNEATH  # type: ignore[method-assign]
    _INSTALLED = None


@contextmanager
def gate_already_run() -> Iterator[None]:
    """Saves inside this block pass the guard untouched, because the caller has run the gate.

    For `ogviz.save`, which runs `assert_clean` itself and then writes: under `guard()` the write
    was audited a second time, and — the defect this exists for — a `save(check_overlap=False)` on
    a panel whose text legitimately abuts was refused by the guard anyway, so the documented escape
    and the documented guard could not be used together. Same flag the wrapper uses to stop its own
    audit from recursing, so a save that is already inside an audit is unaffected.
    """
    token = _AUDITING.set(True)
    try:
        yield
    finally:
        _AUDITING.reset(token)


def is_guarded() -> bool:
    """Whether the `savefig` in place is the one this module installed.

    By identity rather than by an attribute on the function: `ogviz_` names belong to the tag
    vocabulary, which is about what a MARK means, and a wrapper is not a mark.
    """
    return _INSTALLED is not None and Figure.savefig is _INSTALLED


@contextmanager
def guarded(**settings: object) -> Iterator[None]:
    """`guard()` for the duration of a block, then put `savefig` back as it was.

    For a process that renders some figures under the house rules and others under a project's own,
    and for tests, which must not leave a patched `savefig` behind them.

    `_INSTALLED` is restored along with the method, and that is not bookkeeping. It is what
    `is_guarded()` compares against, and leaving it pointing at the wrapper this block installed
    made that function LIE: measured, after `guard()` and then a `with guarded(...)` block,
    `is_guarded()` returned False while `savefig` was still patched. A project that checks before
    saving was told the gate was off when it was on.
    """
    global _INSTALLED
    was, was_installed = Figure.savefig, _INSTALLED
    guard(**settings)  # type: ignore[arg-type]
    try:
        yield
    finally:
        Figure.savefig = was  # type: ignore[method-assign]
        _INSTALLED = was_installed


def guard_from_environment() -> bool:
    """Turn the guard on if `OGVIZ_GUARD` asks for it. Called once, at import.

    `OGVIZ_GUARD=1` (or `raise`/`warn`/`repair` to pick the mode, and `+advise` to add the
    dead-space notes) is how a project makes this choice once, in its environment, rather than in
    every script that draws something.
    """
    setting = os.environ.get(ENV_VAR, "").strip().lower()
    if not setting or setting in ("0", "false", "off", "no"):
        return False
    advise = "+advise" in setting
    mode = setting.replace("+advise", "").strip(" +") or "raise"
    if mode in ("1", "true", "on", "yes"):
        mode = "raise"
    # LOUD at import, deliberately. The alternative — warn and install nothing — leaves a build
    # that believes it is guarded running unguarded, which is the one outcome worse than a failed
    # import. A misspelled setting is a configuration error and is reported as one.
    if mode not in ("raise", "warn", "repair"):
        raise ValueError(
            f"{ENV_VAR}={setting!r} is not a mode; use raise, warn or repair, optionally +advise"
        )
    guard(mode=mode, advise=advise)  # type: ignore[arg-type]
    return True
