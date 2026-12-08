import math

import pytest

from hologram.pyramid import orientation_hint, plan


def test_base_side_respects_screen_constraints():
    p = plan(240, 160)
    assert p.base_side == pytest.approx(80.0)
    assert p.base_side <= 240          # ميتعداش عرض الشاشة
    assert p.view_height * 2 <= 160 / 2 + 0.001 or p.base_side <= 160 / 2


def test_apex_height_is_half_the_base_for_45_degree_faces():
    p = plan(300, 200)
    assert p.face_tilt_deg == 45.0
    assert p.apex_height == pytest.approx(p.base_side / 2, rel=1e-6)


def test_slant_and_apex_angle_match_a_right_isosceles_triangle():
    p = plan(300, 200)
    assert p.face_slant == pytest.approx(p.base_side / math.sqrt(2), rel=1e-3)
    assert p.apex_angle_deg == 90.0


def test_view_rectangle_has_two_to_one_aspect():
    p = plan(240, 160)
    assert p.view_width == pytest.approx(2 * p.view_height, rel=1e-6)


def test_sheet_fits_four_triangles_plus_margin():
    p = plan(240, 160, base_margin=5)
    assert p.sheet_width == pytest.approx(2 * p.base_side + 10)
    assert p.sheet_height == pytest.approx(p.base_side + 10)


def test_pixel_view_size_scales_with_screen():
    p = plan(240, 160, px_width=1920, px_height=1200)
    assert p.view_width_px == pytest.approx(1920 * p.view_width / 240, rel=1e-2)
    assert p.view_height_px == pytest.approx(1200 * p.view_height / 160, rel=1e-2)


def test_orientation_hint_prefers_the_bigger_pyramid():
    assert "بالطول" in orientation_hint(240, 160)
    assert "بالعرض" in orientation_hint(160, 240)


@pytest.mark.parametrize("w,h", [(0, 100), (100, 0), (-5, 10)])
def test_bad_screen_size_raises(w, h):
    with pytest.raises(ValueError):
        plan(w, h)
