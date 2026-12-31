"""How the figure's numbers are set: one minus sign, grouped thousands, readable type.

These are the checks that read WORDS rather than geometry, and two of the three are in `CHECKS`, so
a gap here is a gate that quietly passes. Writing this module found one: `one_minus_sign` walked
the axes by hand where its two neighbours use the shared `figure_text`, and so could not see a sign
in a figure-level subtitle or a legend entry.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from ogviz.qc.typography import (
    JOURNAL_MINIMUM_PT,
    one_minus_sign,
    type_too_small,
    ungrouped_thousands,
)

pytestmark = pytest.mark.usefixtures("pinned_font")


def _with_minus_ticks(**kwargs):
    """A panel whose tick labels matplotlib typesets with U+2212."""
    fig, ax = plt.subplots(figsize=(6.0, 4.0), **kwargs)
    ax.plot([0.0, 1.0], [-2.0, 3.0])
    fig.canvas.draw()
    return fig, ax


def test_a_clean_figure_says_nothing() -> None:
    """The premise every test below rests on."""
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    fig.canvas.draw()
    assert one_minus_sign(fig) == []
    assert ungrouped_thousands(fig) == []
    plt.close(fig)


def test_a_hyphen_beside_matplotlibs_own_minus_is_reported() -> None:
    fig, ax = _with_minus_ticks()
    ax.text(0.5, 0.0, "change of -3.5 units")
    fig.canvas.draw()
    (found,) = one_minus_sign(fig)
    assert "two different minus signs" in found
    plt.close(fig)


def test_the_sign_is_found_in_a_figure_level_label() -> None:
    """A subtitle is not on any axes, and this walked the axes only."""
    fig, _ax = _with_minus_ticks()
    fig.text(0.5, 0.95, "change of -3.5 units", ha="center")
    fig.canvas.draw()
    assert one_minus_sign(fig), "a hyphen in a subtitle is still a hyphen"
    plt.close(fig)


def test_the_sign_is_found_in_a_legend_entry() -> None:
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [-2.0, 3.0], label="drop of -3.5")
    ax.legend()
    fig.canvas.draw()
    assert one_minus_sign(fig)
    plt.close(fig)


def test_both_glyphs_inside_one_label_is_the_case_that_reported_nothing() -> None:
    """Classified as an either/or, a single mixed string landed only in the hyphen set.

    So the figure whose mixture is inside ONE label — the tightest possible case — was the one that
    drew no complaint.
    """
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.set_xticks([])
    ax.set_yticks([])
    ax.text(0.5, 0.5, "\u22123.5 to -1.2")  # escaped: ruff flags a bare U+2212
    fig.canvas.draw()
    assert one_minus_sign(fig)
    plt.close(fig)


def test_a_figure_using_only_hyphens_is_left_alone() -> None:
    """The rule is CONSISTENCY, not a preferred glyph — one sign throughout is fine."""
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.set_xticks([])
    ax.set_yticks([])
    ax.text(0.5, 0.5, "-3.5")
    ax.text(0.5, 0.7, "-1.2")
    fig.canvas.draw()
    assert one_minus_sign(fig) == []
    plt.close(fig)


def test_a_dash_between_words_is_not_a_minus_sign() -> None:
    """`CANDIDATE_MINUS` requires a digit after it and a boundary before it."""
    fig, ax = _with_minus_ticks()
    ax.text(0.5, 0.0, "pre-test 4 of 5")
    fig.canvas.draw()
    assert one_minus_sign(fig) == []
    plt.close(fig)


def test_an_ungrouped_thousand_is_reported_wherever_it_is_printed() -> None:
    for place in ("axes", "figure", "legend"):
        fig, ax = plt.subplots(figsize=(6.0, 4.0))
        if place == "axes":
            ax.text(0.5, 0.5, "12000 samples")
        elif place == "figure":
            fig.text(0.5, 0.95, "12000 samples", ha="center")
        else:
            ax.plot([0.0, 1.0], [0.0, 1.0], label="12000 samples")
            ax.legend()
        fig.canvas.draw()
        assert ungrouped_thousands(fig), f"missed one printed in the {place}"
        plt.close(fig)


def test_a_grouped_thousand_is_left_alone() -> None:
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.text(0.5, 0.5, "12,000 samples")
    fig.canvas.draw()
    assert ungrouped_thousands(fig) == []
    plt.close(fig)


def test_a_year_is_an_identifier_and_not_a_quantity() -> None:
    """No figure carries the fact of which it is, so a four-digit year is left alone."""
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.text(0.5, 0.5, "collected in 2019")
    ax.text(0.5, 0.7, "of 2600 items")
    fig.canvas.draw()
    found = ungrouped_thousands(fig)
    assert len(found) == 1 and "2600" in found[0], found
    plt.close(fig)


def test_type_too_small_is_advisory_and_answers_the_journal_question_when_asked() -> None:
    """Without a width it reports a RATIO; told the placed width it reports points.

    The ratio is a property of the figure alone, which is what makes it answerable with no
    argument — and it can only ever stand in for legibility, which is decided by how far the figure
    is scaled when it is placed.
    """
    fig, ax = plt.subplots(figsize=(12.0, 8.0))
    ax.text(0.5, 0.5, "a note set very small indeed", fontsize=3.0)
    fig.canvas.draw()
    placed = type_too_small(fig, column_width=3.0)
    assert placed, "3 pt type scaled down to a 3-inch column is under every journal floor"
    assert f"{JOURNAL_MINIMUM_PT:g}" in placed[0]
    plt.close(fig)


def test_type_too_small_is_silent_on_type_that_clears_the_floor() -> None:
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.text(0.5, 0.5, "a comfortable note", fontsize=14.0)
    fig.canvas.draw()
    assert type_too_small(fig, column_width=6.0) == []
    plt.close(fig)


def test_the_advisory_ratio_branch_reports_without_being_given_a_width() -> None:
    """The no-argument branch had no test at all: every case passed `column_width`.

    So the wording of the ratio complaint, the `CRAMPED_SHARE` comparison and the "would stack N
    times" arithmetic were reached only through `audit`, where nothing states what they say. The
    branch is the DEFAULT — it is what a caller who asks nothing gets.
    """
    from ogviz.qc.typography import CRAMPED_SHARE, type_too_small

    fig, ax = plt.subplots(figsize=(12.0, 8.0))
    ax.text(0.5, 0.5, "a note set very small indeed", fontsize=3.0)
    fig.canvas.draw()

    said = type_too_small(fig)
    assert said, f"3 pt on an 8 in short side is under {CRAMPED_SHARE:.1%} of it"
    assert "would stack" in said[0]
    assert "column_width" in said[0], "the note has to point at the sharper question"
    plt.close(fig)


def test_the_advisory_branch_is_silent_on_comfortable_type() -> None:
    """The other side of the same branch, which nothing exercised either."""
    from ogviz.qc.typography import type_too_small

    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.text(0.5, 0.5, "a comfortable note", fontsize=14.0)
    fig.canvas.draw()
    assert type_too_small(fig) == []
    plt.close(fig)


def _small_type_that_is_not_short(kind: str):
    """3 pt type whose BOX is taller than the tick labels: turned on its side, or many lines."""
    fig, ax = plt.subplots(figsize=(12.0, 8.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    if kind == "rotated":
        note = ax.text(0.5, 0.2, "a note set very small indeed", fontsize=3.0, rotation=90)
    else:
        note = ax.text(0.5, 0.2, "\n".join(["a small line"] * 12), fontsize=3.0)
    fig.canvas.draw()
    tick = ax.get_yticklabels()[0]
    assert note.get_window_extent().height > tick.get_window_extent().height, (
        "premise: by box height the tick label is the smaller"
    )
    assert note.get_fontsize() < tick.get_fontsize()
    return fig, note


@pytest.mark.parametrize("kind", ["rotated", "multi-line"])
def test_the_smallest_type_is_the_smallest_point_size_not_the_shortest_box(kind: str) -> None:
    """Ranked by box HEIGHT, a rotated label counted its length and a multi-line one every line.

    Either way 3 pt type lost to 16 pt tick labels, and the check reported on type that was fine
    or on nothing at all. Both branches are asked: the journal question names the point size, and
    the ratio one measures ONE line of the small type, not its whole box.
    """
    fig, note = _small_type_that_is_not_short(kind)
    placed = type_too_small(fig, column_width=6.0)
    assert placed and "3 pt" in placed[0], placed
    said = type_too_small(fig)
    assert said and note.get_text()[:10] in said[0], said
    plt.close(fig)


def test_a_single_string_mixing_minus_signs_says_so_without_comparing_it_to_itself() -> None:
    """One note holding both `-` and U+2212 used to compare the string against itself."""
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    ax.text(0.5, 0.5, "change -0.04 to \u22120.11")
    fig.canvas.draw()
    (found,) = one_minus_sign(fig)
    assert found.startswith("two different minus signs in one figure: ")
    assert "mixes a hyphen and \u2212" in found
    plt.close(fig)


def test_coarse_numeric_formatter_collapsing_adjacent_ticks_is_caught() -> None:
    """A `"%.0f"` formatter over `0..1.2` prints `0, 0, 1, 1` at distinct positions."""
    from matplotlib.ticker import FormatStrFormatter

    from ogviz.qc.typography import duplicate_tick_labels
    from ogviz.tags import mark

    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.2], [0.0, 1.2])
    ax.set_yticks([0.0, 0.4, 0.8, 1.2])
    fig.canvas.draw()
    assert duplicate_tick_labels(fig) == [], "premise: distinct decimals are clean"

    ax.yaxis.set_major_formatter(FormatStrFormatter("%.0f"))
    fig.canvas.draw()
    (complaint,) = duplicate_tick_labels(fig)
    assert "prints '0' at two distinct ticks" in complaint
    plt.close(fig)

    # Mirrored diverging ticks (`20, 10, 0, 10, 20`) are NON-adjacent and stay quiet; so does a
    # category axis where repeated group names are categories rather than collapsed decimals.
    fig2, (diverging, categorical) = plt.subplots(1, 2, figsize=(9.0, 4.0))
    diverging.set_xlim(-20.0, 20.0)
    diverging.set_xticks([-20.0, -10.0, 0.0, 10.0, 20.0], ["20", "10", "0", "10", "20"])
    categorical.set_xlim(-0.5, 2.5)
    categorical.set_xticks([0.0, 1.0], ["Same", "Same"])
    mark(categorical, "category_axis")
    fig2.canvas.draw()
    assert duplicate_tick_labels(fig2) == []
    plt.close(fig2)


def test_duplicate_tick_labels_catches_right_axis_and_si_suffix_duplicates() -> None:
    """A twin/right axis prints its ticks on `label2`, and SI ticks can also collapse."""
    from matplotlib.ticker import FormatStrFormatter

    from ogviz.layout.ticks import si_ticks
    from ogviz.qc.typography import duplicate_tick_labels

    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    twin = ax.twinx()
    twin.plot([0.0, 1.0], [0.0, 1.2])
    twin.set_yticks([0.0, 0.4, 0.8, 1.2])
    twin.yaxis.set_major_formatter(FormatStrFormatter("%.0f"))
    fig.canvas.draw()
    complaints = duplicate_tick_labels(fig)
    assert any("prints '0' at two distinct ticks" in msg for msg in complaints), complaints
    plt.close(fig)

    fig2, ax2 = plt.subplots(figsize=(6.0, 4.0))
    ax2.plot([0.0, 1.0], [0.0, 2000.0])
    ax2.set_yticks([1000.0, 1400.0, 2000.0])
    si_ticks(ax2, axis="y", decimals=0)
    fig2.canvas.draw()
    complaints2 = duplicate_tick_labels(fig2)
    assert any("prints '1k' at two distinct ticks" in msg for msg in complaints2), complaints2
    plt.close(fig2)


def test_type_too_small_respects_custom_min_pt() -> None:
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.text(0.5, 0.5, "moderate label", fontsize=7.5)
    fig.canvas.draw()
    assert type_too_small(fig, column_width=6.0) == []
    strict = type_too_small(fig, column_width=6.0, min_pt=9.0)
    assert strict and "9 pt floor" in strict[0]
    with pytest.raises(AssertionError, match="minimum printed type size"):
        type_too_small(fig, column_width=6.0, min_pt=0.0)
    plt.close(fig)


def test_hairline_stroke_catches_unprintable_lines_and_scales_with_column_width() -> None:
    from ogviz.qc import ADVISORY_CHECKS, CHECKS, hairline_stroke
    from ogviz.tags import mark

    assert hairline_stroke in ADVISORY_CHECKS
    assert hairline_stroke not in CHECKS

    # At 1:1, a 0.12 pt line fails the 0.25 pt floor; thickening or marking backdrop clears it.
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    (thin,) = ax.plot([0.0, 1.0], [0.0, 1.0], lw=0.12)
    fig.canvas.draw()
    hits = hairline_stroke(fig)
    assert hits and "0.25 pt print floor" in hits[0], hits

    mark(thin, "backdrop")
    assert hairline_stroke(fig) == []
    plt.close(fig)

    # A 0.6 pt line on an 18 in canvas passes at 1:1, fails when shrunk to 6 in (0.20 pt),
    # and passes at 12 in (0.40 pt).
    fig2, ax2 = plt.subplots(figsize=(18.0, 6.0))
    ax2.plot([0.0, 1.0], [0.0, 1.0], lw=0.6)
    fig2.canvas.draw()
    assert hairline_stroke(fig2) == []
    shrunk = hairline_stroke(fig2, column_width=6.0)
    assert shrunk and "scales to 0.20 pt" in shrunk[0], shrunk
    assert hairline_stroke(fig2, column_width=12.0) == []
    plt.close(fig2)


def test_figure_number_in_title_is_advisory_and_enforced_on_print_venues(tmp_path) -> None:
    from ogviz import save, titled, venue_style
    from ogviz.qc import ADVISORY_CHECKS, CHECKS, figure_number_in_title

    assert figure_number_in_title in ADVISORY_CHECKS
    assert figure_number_in_title not in CHECKS

    for bad in ("Figure 3: Accuracy across methods", "Fig. 2 - Summary", "Supplementary Fig. S1"):
        fig, ax = plt.subplots(figsize=(6.0, 4.0))
        ax.plot([0.0, 1.0], [0.0, 1.0])
        fig.suptitle(bad)
        hits = figure_number_in_title(fig)
        assert hits and "figure number" in hits[0], (bad, hits)
        plt.close(fig)

    for ok in ("Accuracy across methods", "Figures agree across cohorts"):
        fig, ax = plt.subplots(figsize=(6.0, 4.0))
        ax.plot([0.0, 1.0], [0.0, 1.0])
        fig.suptitle(ok)
        assert figure_number_in_title(fig) == []
        plt.close(fig)

    with venue_style("nature_double") as chosen:
        fig_j, ax_j = plt.subplots(figsize=chosen.figsize())
        ax_j.plot([0.0, 1.0], [0.0, 1.0])
        ax_j.set_xlabel("Time (s)")
        ax_j.set_ylabel("Signal (mV)")
        titled(fig_j, "Figure 1: Effect size", size=10.0)
        fig_j.subplots_adjust(left=0.16, bottom=0.20, top=0.80, right=0.96)
        with pytest.raises(AssertionError, match="figure_number_in_title"):
            save(fig_j, tmp_path, "journal_bad", venue=chosen, formats=("svg",))
        plt.close(fig_j)

    with venue_style("slide") as slide_v:
        fig_s, ax_s = plt.subplots(figsize=slide_v.figsize())
        ax_s.plot([0.0, 1.0], [0.0, 1.0])
        ax_s.set_xlabel("Time (s)")
        ax_s.set_ylabel("Signal (mV)")
        titled(fig_s, "Figure 1: Effect size", size=20.0)
        fig_s.subplots_adjust(left=0.12, bottom=0.16, top=0.82, right=0.96)
        save(fig_s, tmp_path, "slide_ok", venue=slide_v, formats=("svg",))
        plt.close(fig_s)


def test_undersized_title_catches_panel_and_figure_titles_smaller_than_axes() -> None:
    from ogviz.qc import CHECKS, undersized_title

    assert undersized_title in CHECKS

    # Panel title smaller than y-axis title fails; raising it above the axis title passes.
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    ax.set_ylabel("Signal (%)", fontsize=16)
    ax.set_xlabel("Method", fontsize=16)
    ax.set_title("Signal by method", fontsize=11)
    fig.canvas.draw()
    hits = undersized_title(fig)
    assert hits and "11 pt" in hits[0] and "16 pt" in hits[0], hits

    ax.set_title("Signal by method", fontsize=18, fontweight="bold")
    fig.canvas.draw()
    assert undersized_title(fig) == []
    plt.close(fig)

    # Figure suptitle smaller than panel titles fails; raising it passes.
    fig2, ax2 = plt.subplots(figsize=(6.0, 4.0))
    ax2.plot([0.0, 1.0], [0.0, 1.0])
    ax2.set_title("Panel A", fontsize=16, fontweight="bold")
    fig2.suptitle("Main heading", fontsize=12)
    fig2.canvas.draw()
    hits2 = undersized_title(fig2)
    assert hits2 and "figure title" in hits2[0] and "12 pt" in hits2[0], hits2

    fig2.suptitle("Main heading", fontsize=20, fontweight="bold")
    fig2.canvas.draw()
    assert undersized_title(fig2) == []
    plt.close(fig2)


def test_title_checks_ignore_hidden_titles_corner_badges_and_bottom_captions() -> None:
    """Hidden titles, top-right corner badges, and bottom notes do not trigger false alarms."""
    from ogviz import caption
    from ogviz.qc import figure_number_in_title, undersized_title

    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot([0.0, 1.0], [0.0, 1.0])
    hidden = ax.set_title("Figure 1: hidden", fontsize=8.0)
    hidden.set_visible(False)
    fig.text(0.96, 0.96, "n = 48", fontsize=10.0, ha="right")
    caption(fig, note="Fig. 2 shows the validation cohort.")
    fig.canvas.draw()

    assert undersized_title(fig) == []
    assert figure_number_in_title(fig) == []
    plt.close(fig)
