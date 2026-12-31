"""Millimeter-accurate FigureCanvas placement, asymmetric rows/columns, and venue gating."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import pytest

from ogviz import FigureCanvas, audit, venue_style
from ogviz.layout.canvas import MM_PER_INCH
from ogviz.tags import marked

pytestmark = pytest.mark.usefixtures("pinned_font")


def test_top_left_mm_coordinates_round_trip_exact_geometry() -> None:
    """`ax(x, y, w, h)` maps top-left millimeters to exact figure fractions and back."""
    cv = FigureCanvas(180.0, 120.0)
    try:
        assert marked(cv.fig, "layout_pinned")
        assert cv.fig.get_figwidth() == pytest.approx(180.0 / MM_PER_INCH, rel=1e-5)
        assert cv.fig.get_figheight() == pytest.approx(120.0 / MM_PER_INCH, rel=1e-5)

        panel = cv.ax(15.0, 12.0, 80.0, 45.0)
        box = panel.get_position()
        assert box.x0 == pytest.approx(15.0 / 180.0, abs=1e-6)
        assert box.y0 == pytest.approx((120.0 - 57.0) / 120.0, abs=1e-6)
        assert box.width == pytest.approx(80.0 / 180.0, abs=1e-6)
        assert box.height == pytest.approx(45.0 / 120.0, abs=1e-6)

        rx, ry, rw, rh = cv.rect_mm(panel)
        assert (rx, ry, rw, rh) == pytest.approx((15.0, 12.0, 80.0, 45.0), abs=1e-5)
        assert cv.panels == [panel]

        cbar = cv.cax(rx + rw + 3.0, ry, 4.0, rh)
        assert cv.panels == [panel], "cax must stay unregistered for panel_letters"
        assert cv.rect_mm(cbar) == pytest.approx((98.0, 12.0, 4.0, 45.0), abs=1e-5)
    finally:
        cv.close()


def test_asymmetric_2_plus_3_magazine_row_splits_and_column_sidebar() -> None:
    """`row(ratios=...)`, `row(count=...)`, and `column(count=...)` preserve exact mm spans."""
    cv = FigureCanvas(183.0, 120.0, left=14.0, right=6.0, top=10.0, bottom=12.0)
    try:
        top_l, top_r = cv.row(10.0, 44.0, ratios=(0.62, 0.38), gap=13.0)
        bot = cv.row(68.0, 40.0, count=3, gap=12.0)
        assert len(cv.panels) == 5

        usable = 183.0 - 14.0 - 6.0 - 13.0
        assert cv.rect_mm(top_l) == pytest.approx((14.0, 10.0, usable * 0.62, 44.0), abs=1e-5)
        assert cv.rect_mm(top_r)[0] == pytest.approx(14.0 + usable * 0.62 + 13.0, abs=1e-5)
        assert cv.rect_mm(top_r)[2] == pytest.approx(usable * 0.38, abs=1e-5)
        assert cv.rect_mm(top_r)[0] + cv.rect_mm(top_r)[2] == pytest.approx(177.0, abs=1e-5)

        each = (183.0 - 14.0 - 6.0 - 24.0) / 3.0
        for idx, ax in enumerate(bot):
            x, y, w, h = cv.rect_mm(ax)
            assert (x, y, w, h) == pytest.approx(
                (14.0 + idx * (each + 12.0), 68.0, each, 40.0), abs=1e-5
            )
    finally:
        cv.close()

    cv2 = FigureCanvas(183.0, 120.0, left=14.0, right=6.0, top=10.0, bottom=12.0)
    try:
        hero = cv2.ax(14.0, 10.0, 96.0, 98.0)
        side = cv2.column(124.0, 53.0, top=10.0, height=98.0, count=3, gap=10.0)
        assert len(cv2.panels) == 4
        assert cv2.rect_mm(hero) == pytest.approx((14.0, 10.0, 96.0, 98.0), abs=1e-5)
        side_h = (98.0 - 20.0) / 3.0
        for idx, ax in enumerate(side):
            assert cv2.rect_mm(ax) == pytest.approx(
                (124.0, 10.0 + idx * (side_h + 10.0), 53.0, side_h), abs=1e-5
            )
    finally:
        cv2.close()


def test_out_of_bounds_and_invalid_partition_are_refused() -> None:
    """Typos that push an axes past the millimeter page fail at construction time."""
    cv = FigureCanvas(100.0, 80.0)
    try:
        with pytest.raises(AssertionError, match="exceeds canvas width"):
            cv.ax(60.0, 10.0, 45.0, 20.0)
        with pytest.raises(AssertionError, match="exceeds canvas height"):
            cv.ax(10.0, 60.0, 20.0, 25.0)
        with pytest.raises(AssertionError, match="exactly one"):
            cv.row(10.0, 20.0, count=2, ratios=(0.5, 0.5))
        with pytest.raises(AssertionError, match="leave no room"):
            cv.row(10.0, 20.0, count=3, gap=60.0)
    finally:
        cv.close()


def test_for_venue_preserves_exact_dimensions_and_passes_gate(tmp_path) -> None:
    """A `nature_double` canvas writes exact 183 mm dimensions, lowercase letters, and passes QC."""
    with venue_style("nature_double") as v:
        cv = FigureCanvas.for_venue(v, height_mm=105.0, left=16.0, right=5.0, top=10.0, bottom=13.0)
        try:
            assert cv.width_mm == pytest.approx(183.0, abs=0.1)
            top_l, top_r = cv.row(10.0, 36.0, ratios=(0.6, 0.4), gap=16.0)
            bot_l, bot_r = cv.row(58.0, 34.0, ratios=(0.45, 0.55), gap=16.0)
            for idx, ax in enumerate((top_l, top_r, bot_l, bot_r)):
                ax.plot([0, 1, 2, 3], [idx, idx + 1.2, idx + 0.8, idx + 2.1], color="#2E7CE0")
                ax.set_xlabel("Time (s)")
                ax.set_ylabel("Signal")
            cv.panel_letters()
            letters = [t.get_text() for ax in cv.panels for t in ax.texts]
            assert letters == ["a", "b", "c", "d"], "Nature preset defaults to lowercase letters"
            assert audit(cv.fig) == []
            written = cv.save(tmp_path, "nature_plate", formats=("svg",), close=False)
            assert written[0].exists()
            svg_text = written[0].read_text()
            # 183 mm = 7.205 in = 518.76 pt; uncropped save keeps exact physical width.
            assert 'width="518.' in svg_text or 'width="518pt"' in svg_text
        finally:
            cv.close()


def test_for_venue_accepts_exact_floor_type_and_stroke_and_dark_panel_letters(tmp_path) -> None:
    """Exact-floor 5.0 pt text and 0.25 pt strokes pass `for_venue`, and dark letters stay light."""
    from ogviz import DARK_CANVAS, DARK_INK
    from ogviz.qc.color import low_text_contrast

    with venue_style("nature_double") as v:
        cv = FigureCanvas.for_venue(v, height_mm=80.0, left=16.0, right=6.0, top=10.0, bottom=14.0)
        try:
            ax = cv.ax(16.0, 10.0, 150.0, 50.0)
            ax.plot([0.0, 1.0], [0.0, 1.0], lw=v.min_stroke_pt)
            ax.set_xlabel("Time (s)", fontsize=v.min_pt)
            ax.set_ylabel("Signal", fontsize=v.min_pt)
            ax.tick_params(labelsize=v.min_pt)
            cv.save(tmp_path, "exact_floor", formats=("svg",), close=False)
        finally:
            cv.close()

    cv_dark = FigureCanvas(120.0, 70.0, facecolor=DARK_CANVAS)
    try:
        ax_d = cv_dark.ax(16.0, 12.0, 90.0, 44.0, facecolor=DARK_CANVAS)
        ax_d.plot([0, 1], [0, 1], color="#38BDF8")
        ax_d.tick_params(colors=DARK_INK)
        for spine in ax_d.spines.values():
            spine.set_color(DARK_INK)
        cv_dark.panel_letters()
        letter = ax_d.texts[0]
        assert letter.get_color() == DARK_INK
        assert low_text_contrast(cv_dark.fig) == []
    finally:
        cv_dark.close()
