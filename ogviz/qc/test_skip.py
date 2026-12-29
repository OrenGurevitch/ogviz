"""Waiving one check by name: `skip=` on `audit`, `assert_clean`, `save`, the guard and the CLI."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pytest

from ogviz import guarded, save
from ogviz.guard import FigureRejectedError
from ogviz.qc import (
    CHECKS,
    assert_clean,
    audit,
    check_names,
    complaints_by_check,
    text_overlaps,
)
from ogviz.qc.__main__ import main

pytestmark = pytest.mark.usefixtures("pinned_font")


def _two_faults():
    """Two labels printed on each other, AND a thousand with no separator: two checks, two names."""
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.set_axis_off()
    ax.text(0.5, 0.5, "the first label", transform=ax.transAxes)
    ax.text(0.5, 0.5, "a second label", transform=ax.transAxes)
    ax.text(0.1, 0.9, "n = 12500", transform=ax.transAxes)
    return fig


def test_the_figure_really_fails_two_separate_checks() -> None:
    """The premise of every test below, asserted rather than assumed under the autouse style."""
    found = complaints_by_check(_two_faults())
    assert "ungrouped_thousands" in found, found
    assert len(found) >= 2, found


def test_a_skipped_check_is_silent_and_the_others_still_speak() -> None:
    fig = _two_faults()
    everything = complaints_by_check(fig)
    without = complaints_by_check(fig, skip="ungrouped_thousands")
    assert "ungrouped_thousands" not in without
    assert without == {k: v for k, v in everything.items() if k != "ungrouped_thousands"}


def test_audit_is_the_flattened_form_in_the_same_order() -> None:
    fig = _two_faults()
    grouped = complaints_by_check(fig)
    assert audit(fig) == [line for lines in grouped.values() for line in lines]


def test_a_name_a_function_and_a_list_are_all_accepted() -> None:
    fig = _two_faults()
    by_name = audit(fig, skip="text_overlaps")
    assert audit(fig, skip=text_overlaps) == by_name
    assert audit(fig, skip=["text_overlaps"]) == by_name
    assert audit(fig, skip=(text_overlaps,)) == by_name


def test_an_unknown_name_is_refused_and_the_real_names_are_listed() -> None:
    """A waiver for a renamed check must not silently waive nothing."""
    with pytest.raises(AssertionError, match="skip names no check: 'colliding_inc'") as refused:
        audit(_two_faults(), skip=["colliding_inc"])
    assert "colliding_ink" in str(refused.value)


def test_every_check_has_a_distinct_name() -> None:
    """The name is the id `skip` takes, so two checks sharing one could not be told apart."""
    names = check_names()
    assert len(set(names)) == len(names)
    assert set(names) >= {check.__name__ for check in CHECKS}


def test_the_refusal_names_the_checks_that_complained() -> None:
    with pytest.raises(AssertionError) as refused:
        assert_clean(_two_faults())
    message = str(refused.value)
    assert message.startswith("figure QC:\n  - [")
    assert "[ungrouped_thousands]" in message
    assert "raised by:" in message and "ungrouped_thousands" in message.split("raised by:")[1]


def test_skipping_every_complaining_check_passes_the_gate() -> None:
    fig = _two_faults()
    assert_clean(fig, skip=list(complaints_by_check(fig)))


def test_save_takes_the_waiver_and_still_runs_the_rest(tmp_path) -> None:
    fig = _two_faults()
    names = list(complaints_by_check(fig))
    with pytest.raises(AssertionError, match="figure QC"):
        save(fig, tmp_path, "partly", skip=names[:1])
    assert not list(tmp_path.iterdir()), "a refused figure was written"
    written = save(fig, tmp_path, "waived", skip=names, formats=("png",))
    assert [path.exists() for path in written] == [True]


def test_the_guard_takes_the_waiver(tmp_path) -> None:
    names = list(complaints_by_check(_two_faults()))
    with guarded(), pytest.raises(FigureRejectedError):
        _two_faults().savefig(tmp_path / "refused.png")
    with guarded(skip=names):
        _two_faults().savefig(tmp_path / "waived.png")
    assert (tmp_path / "waived.png").exists()
    with pytest.raises(AssertionError, match="skip names no check"), guarded(skip=["no_such"]):
        pass


def test_the_command_line_takes_the_waiver(tmp_path, capsys) -> None:
    script = tmp_path / "draws.py"
    script.write_text(
        "import matplotlib.pyplot as plt\n"
        "fig, ax = plt.subplots()\n"
        "ax.set_axis_off()\n"
        "ax.text(0.1, 0.9, 'n = 12500', transform=ax.transAxes)\n"
    )
    assert main([str(script)]) == 1
    assert main([str(script), "--skip", "ungrouped_thousands"]) == 0
    capsys.readouterr()


def _plain_counts():
    """A figure this package did not draw: matplotlib's own ticks, running past a thousand."""
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0, 1, 2], [16000, 20000, 24000])
    fig.canvas.draw()
    return fig, ax


def test_a_generated_tick_label_is_told_how_to_group_itself() -> None:
    from ogviz.qc import ungrouped_thousands

    fig, ax = _plain_counts()
    complaints = ungrouped_thousands(fig)
    assert complaints, "the premise: default ticks past a thousand are reported"
    assert all("`grouped_ticks(ax, 'y')`" in line for line in complaints), complaints
    ax.yaxis.set_major_formatter(lambda value, _position: f"{value:.0f}")
    fig.canvas.draw()
    own = ungrouped_thousands(fig)
    assert own and not any("grouped_ticks" in line for line in own), own


def test_repair_groups_default_ticks_and_leaves_a_callers_format_alone() -> None:
    from ogviz.qc import repair, ungrouped_thousands

    fig, ax = _plain_counts()
    assert "grouped the thousands on the y tick labels" in repair(fig)
    assert ungrouped_thousands(fig) == []
    assert "20,000" in [label.get_text() for label in ax.get_yticklabels()]

    fig, ax = _plain_counts()
    ax.yaxis.set_major_formatter(lambda value, _position: f"{value:.0f}")
    fig.canvas.draw()
    assert not any("grouped" in line for line in repair(fig))
    assert ungrouped_thousands(fig), "a caller's own format is a decision, and is still reported"
