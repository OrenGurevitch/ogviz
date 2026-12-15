"""Tests for continuous uncertainty-ribbon traces (`ogviz.panels.bands`)."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from ogviz.layout.finish import finish
from ogviz.layout.write import settle
from ogviz.panels.bands import Band, Phase, band_panel, label_band_ends
from ogviz.qc import audit
from ogviz.theme import SERIES

pytestmark = pytest.mark.usefixtures("pinned_font")


def _sample_series() -> list[Band]:
    t = np.linspace(0.0, 120.0, 61)
    y_a = 68.0 + 9.0 * np.exp(-(((t - 55.0) / 18.0) ** 2))
    ci_a = 1.8 + 0.6 * np.sin(t / 30.0) ** 2
    y_b = 71.0 + 4.5 * np.exp(-(((t - 62.0) / 22.0) ** 2))
    ci_b = 2.0 + 0.5 * np.cos(t / 30.0) ** 2
    return [
        Band("Baseline group", t, y_a, y_a - ci_a, y_a + ci_a, SERIES[0]),
        Band("Comparison group", t, y_b, y_b - ci_b, y_b + ci_b, SERIES[1]),
    ]


def test_band_panel_with_phases_and_legend_passes_full_audit() -> None:
    fig, ax = plt.subplots(figsize=(8.6, 5.4))
    phases = [
        Phase(0.0, 30.0, "Rest", color="#F3F2EC"),
        Phase(30.0, 75.0, "Challenge", color="#EAE6D8"),
        Phase(75.0, 120.0, "Recovery", color="#F3F2EC"),
    ]
    band_panel(
        ax,
        _sample_series(),
        phases=phases,
        legend=True,
        legend_below=True,
    )
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Response (bpm)")
    finish(fig, "Continuous response across epochs", subtitle="Mean and 95% confidence band")
    settle(fig)
    assert audit(fig, thorough=True) == []
    plt.close(fig)


def test_band_panel_with_direct_end_labels_and_reference_passes_audit() -> None:
    fig, ax = plt.subplots(figsize=(9.2, 5.2))
    series = _sample_series()
    band_panel(ax, series, reference=(63.0, "floor"), legend=False)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Response (bpm)")
    fig.subplots_adjust(left=0.12, right=0.74, top=0.84, bottom=0.18)
    label_band_ends(ax, series)
    settle(fig)
    assert audit(fig) == []
    plt.close(fig)


def test_band_panel_handles_nan_gaps_cleanly() -> None:
    t = np.linspace(0.0, 10.0, 21)
    y = np.sin(t) + 2.0
    low = y - 0.3
    high = y + 0.3
    y[10] = np.nan
    low[10] = np.nan
    high[10] = np.nan
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    band_panel(ax, [Band("Series A", t, y, low, high, SERIES[0])], legend=False)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Signal")
    fig.subplots_adjust(left=0.14, right=0.96, top=0.92, bottom=0.18)
    settle(fig)
    assert audit(fig) == []
    plt.close(fig)


def test_band_panel_validates_inputs() -> None:
    fig, ax = plt.subplots()
    with pytest.raises(AssertionError, match="at least one Band"):
        band_panel(ax, [])
    with pytest.raises(AssertionError, match="lower band bound exceeds upper"):
        band_panel(ax, [Band("Bad", [0, 1], [1, 2], [2, 3], [0, 1], SERIES[0])])
    with pytest.raises(AssertionError, match=r"ends .* before it starts"):
        band_panel(
            ax,
            [Band("Good", [0, 1], [1, 2], [0.5, 1.5], [1.5, 2.5], SERIES[0])],
            phases=[Phase(5.0, 2.0, "Backwards")],
        )
    plt.close(fig)
