"""`finish` and `settle`: the one-call forms of sequences projects kept copying out."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pytest

import ogviz
from ogviz import Series, assert_clean, bar_panel, finish, reference_line, save, settle
from ogviz.tags import marked

pytestmark = pytest.mark.usefixtures("pinned_font")


def _bars():
    fig, ax = plt.subplots(figsize=(8.0, 6.0))
    bar_panel(ax, [Series("Score", [0.42, 0.61, 0.55], "#7C9A6E")], ["North", "South", "West"])
    ogviz.style_axis_text(ax, "Region")
    return fig, ax


def test_finish_leaves_a_figure_the_gate_accepts(tmp_path) -> None:
    fig, _ax = _bars()
    undone = finish(
        fig,
        "Scores by region",
        subtitle="invented numbers",
        note="Source: nothing. Every value here is invented to exercise the layout.",
    )
    assert undone == [], undone
    written = save(fig, tmp_path, "finished", formats=("png",))
    assert written[0].exists()


def test_finish_puts_the_panels_under_the_header_and_the_note_under_the_panels() -> None:
    fig, ax = _bars()
    finish(fig, "Scores by region", subtitle="invented numbers", note="Source: nothing.")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    title, subtitle, note = (
        next(t for t in fig.texts if t.get_text() == wanted)
        for wanted in ("Scores by region", "invented numbers", "Source: nothing.")
    )
    # The x axis with its tick labels and title, which is what hangs lowest; the axes' own tight
    # box also takes in unclipped decorations and is not where the panel ends.
    lowest = ax.xaxis.get_tightbbox(renderer).y0
    assert title.get_window_extent(renderer).y0 > subtitle.get_window_extent(renderer).y1 - 1
    assert subtitle.get_window_extent(renderer).y0 > ax.get_window_extent(renderer).y1
    assert note.get_window_extent(renderer).y1 < lowest


def test_finish_without_a_note_adds_none() -> None:
    fig, _ax = _bars()
    assert finish(fig, "Scores by region") == []
    assert [t.get_text() for t in fig.texts] == ["Scores by region"]


def test_settle_is_what_save_runs_and_settles_once(tmp_path) -> None:
    """A second call moves nothing, so settling by hand before `save` costs no pixels."""
    fig, ax = _bars()
    ax.set_ylabel("Score (units)")
    finish(fig, "Scores by region", align="left")
    settle(fig)
    assert settle(fig) == []
    assert_clean(fig)
    seen: list[str] = []
    save(fig, tmp_path, "settled", formats=("png",), settled=seen.append)
    assert seen == []


def test_a_reference_line_may_go_unlabelled_and_is_still_a_reference() -> None:
    _fig, ax = _bars()
    before = len(ax.lines)
    assert reference_line(ax, 0.5) is None
    assert len(ax.texts) == sum(1 for t in ax.texts if t.get_text() != "")  # no empty label added
    (line,) = ax.lines[before:]
    assert marked(line, "reference")
    assert reference_line(ax, 0.3, "floor").get_text() == "floor"
