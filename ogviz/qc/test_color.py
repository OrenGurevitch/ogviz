"""`series_confusable_under_cvd`: which legends it reads, and what it will not crash on."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ogviz import legend_pill
from ogviz.qc.color import series_confusable_under_cvd

# A pair that separates for normal vision and merges under deuteranopia (the failure mode this check
# exists to catch).
CONFUSABLE = ("#D62728", "#2CA02C")


def _two_series(ax) -> None:
    for color, label in zip(CONFUSABLE, ("alpha", "beta"), strict=True):
        ax.plot([0, 1], [0, 1], color=color, label=label)


def test_a_confusable_pair_is_reported_in_an_axes_legend() -> None:
    """The premise for the figure-legend test below: this pair really is reported somewhere."""
    fig, ax = plt.subplots()
    _two_series(ax)
    legend_pill(ax)
    fig.canvas.draw()
    assert series_confusable_under_cvd(fig), "the pair is confusable at all"
    plt.close(fig)


def test_a_confusable_pair_is_reported_in_a_figure_level_legend() -> None:
    """A legend attached to the figure lives in `fig.legends`; `ax.get_legend()` never returns it.

    `legend_pill` accepts a Figure, so the supported way of giving a grid one shared legend produced
    exactly the legend this check could not see, and the pair passed clean.
    """
    fig, ax = plt.subplots()
    _two_series(ax)
    legend_pill(fig)
    fig.canvas.draw()
    assert ax.get_legend() is None, "the premise: this legend belongs to the figure, not the axes"
    assert fig.legends, "and the figure really carries one"
    assert series_confusable_under_cvd(fig), "a figure legend is read like an axes legend"
    plt.close(fig)


def test_both_kinds_of_legend_on_one_figure_are_read() -> None:
    """A grid with a shared figure legend AND a panel that names its own series."""
    fig, axes = plt.subplots(1, 2)
    _two_series(axes[0])
    _two_series(axes[1])
    legend_pill(axes[1])
    legend_pill(fig)
    fig.canvas.draw()
    found = series_confusable_under_cvd(fig)
    assert len(found) == 2, "one complaint per legend, not one per figure"
    plt.close(fig)


def test_a_legend_of_one_series_says_nothing() -> None:
    """There is no pair to confuse, and a one-entry legend is common on a reference line."""
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1], color=CONFUSABLE[0], label="only")
    legend_pill(ax)
    fig.canvas.draw()
    assert not series_confusable_under_cvd(fig)
    plt.close(fig)


def test_the_set_comes_off_the_figure_so_a_caller_never_assembles_it() -> None:
    """The end-to-end path: a rendered figure in, a colour safe against it out.

    Assembling the set by hand is the failure this pair exists to prevent — too small and the
    winner collides with something the palette constant does not contain, too large and nothing
    clears the threshold at all.
    """
    import matplotlib.pyplot as plt

    from ogviz.color import separated_from, worst_separation
    from ogviz.qc import legend_colors, series_confusable_under_cvd

    fig, ax = plt.subplots()
    for color, label in (("#2E7CE0", "control"), ("#EFA607", "treated")):
        ax.plot([0.0, 1.0], [0.0, 1.0], color=color, label=label)
    ax.legend()
    fig.canvas.draw()

    taken = legend_colors(fig)
    assert set(taken) == {"control", "treated"}, taken

    picked = separated_from(taken.values())
    assert worst_separation(picked, taken.values()) >= 0.18

    ax.plot([0.0, 1.0], [1.0, 0.0], color=picked, label="third")
    ax.legend()
    fig.canvas.draw()
    assert series_confusable_under_cvd(fig) == [], "the check that named the set now passes it"
    plt.close(fig)


def test_a_figure_level_legend_is_read_too() -> None:
    """`ax.get_legend()` never returns one, which is how the check missed them for a while."""
    import matplotlib.pyplot as plt

    from ogviz.qc import legend_colors

    fig, ax = plt.subplots()
    for color, label in (("#2E7CE0", "a"), ("#EFA607", "b")):
        ax.plot([0.0, 1.0], [0.0, 1.0], color=color, label=label)
    fig.legend()
    fig.canvas.draw()
    assert set(legend_colors(fig)) == {"a", "b"}
    plt.close(fig)


def test_a_legend_on_a_subfigure_is_read() -> None:
    """`subfig.legend(...)` lives in that subfigure's `legends`, not the root figure's.

    The same gap as the figure-level legend above, one level down: a confusable pair in a legend
    attached to a subfigure was never compared.
    """
    from ogviz.qc.color import legend_colors

    fig = plt.figure(figsize=(8.0, 4.0))
    left = fig.subfigures(1, 2)[0]
    ax = left.subplots()
    _two_series(ax)
    left.legend()
    fig.canvas.draw()
    assert not fig.legends and ax.get_legend() is None, "premise: only the subfigure has one"

    assert set(legend_colors(fig)) == {"alpha", "beta"}
    assert series_confusable_under_cvd(fig)
    plt.close(fig)


def test_ambiguous_legend_distinguishes_scatter_markers_custom_dashes_and_hollow_markers() -> None:
    """Distinct scatter shapes, custom dash tuples, and filled vs hollow markers are unambiguous."""
    from ogviz.qc.color import ambiguous_legend

    fig, (sc, ds, hl) = plt.subplots(1, 3, figsize=(12.0, 4.0))
    sc.scatter([0, 1], [1, 2], color="#2E7CE0", marker="o", label="Circles")
    sc.scatter([0, 1], [2, 1], color="#2E7CE0", marker="^", label="Triangles")
    sc.legend()

    ds.plot([0, 1], [0, 1], color="#2E7CE0", ls=(0, (1, 1)), label="Tight")
    ds.plot([0, 1], [1, 0], color="#2E7CE0", ls=(0, (6, 2)), label="Wide")
    ds.legend()

    hl.plot([0, 1], [0, 1], color="#2E7CE0", marker="o", mfc="#2E7CE0", label="Filled")
    hl.plot([0, 1], [1, 0], color="#2E7CE0", marker="o", mfc="none", label="Hollow")
    hl.legend()

    fig.canvas.draw()
    assert ambiguous_legend(fig) == []
    plt.close(fig)


def test_handle_color_reads_marker_and_edge_colours_when_primary_is_none() -> None:
    """Marker-only `Line2D(color='none', mfc=...)` and hollow `scatter(facecolors='none')`
    must still be checked for CVD confusion instead of resolving to `#000000` or `None`."""
    from matplotlib.lines import Line2D

    fig, (markers, hollow) = plt.subplots(1, 2, figsize=(9.0, 4.0))
    markers.legend(
        handles=[
            Line2D([0], [0], color="none", marker="o", mfc="#D62728", label="red"),
            Line2D([0], [0], color="none", marker="o", mfc="#2CA02C", label="green"),
        ]
    )
    hollow.scatter([0, 1], [1, 2], facecolors="none", edgecolors="#D62728", label="red")
    hollow.scatter([0, 1], [2, 1], facecolors="none", edgecolors="#2CA02C", label="green")
    hollow.legend()
    fig.canvas.draw()
    found = series_confusable_under_cvd(fig)
    assert len(found) == 2, found
    plt.close(fig)


def test_shared_colorbar_catches_multilayer_colormap_and_norm_mismatches() -> None:
    """Multi-layer imaging panels (gray underlay + overlay) and norm type/centre drift."""
    import numpy as np
    from matplotlib.colors import LogNorm, TwoSlopeNorm

    from ogviz.qc.color import shared_colorbar_scale_mismatch

    data = np.linspace(1.0, 100.0, 16).reshape(4, 4)

    # Gray underlay + mismatched plasma overlay under sole RdBu_r colorbar.
    fig1, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.0, 3.5))
    ax1.imshow(data, cmap="gray")
    im1 = ax1.imshow(data - 50.0, cmap="RdBu_r", vmin=-50, vmax=50, alpha=0.8)
    ax2.imshow(data, cmap="gray")
    ax2.imshow(data - 50.0, cmap="plasma", vmin=-50, vmax=50, alpha=0.8)
    fig1.colorbar(im1, ax=[ax1, ax2])
    fig1.canvas.draw()
    hits1 = shared_colorbar_scale_mismatch(fig1)
    assert hits1 and "plasma" in hits1[0], hits1
    plt.close(fig1)

    # LogNorm vs Normalize and shifted TwoSlopeNorm center with matching vmin/vmax.
    fig2, (b1, b2) = plt.subplots(1, 2, figsize=(8.0, 3.5))
    im_log = b1.imshow(data, cmap="viridis", norm=LogNorm(vmin=1.0, vmax=100.0))
    b2.imshow(data, cmap="viridis", vmin=1.0, vmax=100.0)
    fig2.colorbar(im_log, ax=[b1, b2])
    fig2.canvas.draw()
    hits2 = shared_colorbar_scale_mismatch(fig2)
    assert hits2 and "LogNorm" in hits2[0], hits2
    plt.close(fig2)

    fig3, (c1, c2) = plt.subplots(1, 2, figsize=(8.0, 3.5))
    im_c1 = c1.imshow(data - 50.0, cmap="RdBu_r", norm=TwoSlopeNorm(0.0, -50.0, 50.0))
    c2.imshow(data - 50.0, cmap="RdBu_r", norm=TwoSlopeNorm(15.0, -50.0, 50.0))
    fig3.colorbar(im_c1, ax=[c1, c2])
    fig3.canvas.draw()
    hits3 = shared_colorbar_scale_mismatch(fig3)
    assert hits3 and "centre 15" in hits3[0], hits3
    plt.close(fig3)
