import math

import numpy as np
import pytest

from simulation.controls import (bearing_to, distance_nm, get_twa, segment_distance_nm, turn_heading,
                                 update_position, wrap_angle)


@pytest.mark.parametrize("angle, expected", [
    (0, 0), (190, -170), (-190, 170), (180, -180), (360, 0), (540, -180), (-90, -90), (359, -1),
])
def test_wrap_angle_maps_to_minus_180_up_to_180(angle, expected):
    assert wrap_angle(angle) == expected


@pytest.mark.parametrize("heading, wind_from, expected", [
    (350, 10, 20),    # across the 0/360 wraparound
    (10, 350, 20),    # symmetric: port and starboard give the same angle
    (90, 0, 90),
    (0, 180, 180),
    (0, 0, 0),
    (270, 90, 180),
    (45, 0, 45),
])
def test_true_wind_angle(heading, wind_from, expected):
    assert get_twa(heading, wind_from) == expected


def test_true_wind_angle_accepts_arrays():
    assert get_twa(np.array([350.0, 90.0, 180.0]), 10).tolist() == [20.0, 80.0, 170.0]


def test_turn_heading_takes_the_short_way_round():
    assert turn_heading(359, 1, 6, 10) == 1      # 2 degrees clockwise, not 358 anticlockwise
    assert turn_heading(1, 359, 6, 10) == 359    # 2 degrees anticlockwise


def test_turn_heading_is_limited_by_turn_rate_times_time():
    assert turn_heading(350, 20, 3, 5) == 5      # wants 30 degrees, may only turn 15: 350 + 15 = 5
    assert turn_heading(10, 350, 6, 1) == 4      # wants -20, may only turn 6 anticlockwise
    assert turn_heading(0, 90, 6, 5) == 30


def test_turn_heading_stays_put_when_on_target_or_no_time_passes():
    assert turn_heading(90, 90, 6, 1) == 90
    assert turn_heading(0, 90, 6, 0) == 0


@pytest.mark.parametrize("end, expected", [
    ((51.0, -3.0), 0),      # north
    ((49.0, -3.0), 180),    # south
])
def test_bearing_to_cardinal_directions(end, expected):
    assert bearing_to(50.0, -3.0, *end) == pytest.approx(expected, abs=1e-6)


def test_bearing_east_and_west_are_near_90_and_270():
    # The initial great-circle bearing along a parallel is slightly poleward of due east or west.
    assert bearing_to(50.0, -3.0, 50.0, -2.0) == pytest.approx(90, abs=0.5)
    assert bearing_to(50.0, -3.0, 50.0, -4.0) == pytest.approx(270, abs=0.5)


def test_bearing_north_east_matches_flat_geometry():
    # 0.1 deg north = 6 nm; 0.1 deg east at 50 deg north = 6 * cos(50.05 deg) nm = about 3.86 nm.
    assert bearing_to(50.0, -3.0, 50.1, -2.9) == pytest.approx(math.degrees(math.atan2(3.857, 6)), abs=0.3)


def test_distance_is_one_nautical_mile_per_minute_of_latitude():
    assert distance_nm(50.0, -3.0, 50.0 + 1 / 60, -3.0) == pytest.approx(1.0, abs=1e-6)


def test_distance_east_west_shrinks_with_latitude():
    assert distance_nm(60.0, 0.0, 60.0, 1.0) == pytest.approx(30.0, abs=1e-6)   # cos(60 deg) = 0.5
    assert distance_nm(0.0, 0.0, 0.0, 1.0) == pytest.approx(60.0, abs=1e-6)


def test_distance_is_symmetric_and_zero_for_the_same_point():
    assert distance_nm(50, -3, 50.2, -2.9) == pytest.approx(distance_nm(50.2, -2.9, 50, -3))
    assert distance_nm(50, -3, 50, -3) == 0


def test_distance_3_4_5_triangle_near_the_equator():
    assert distance_nm(0.0, 0.0, 3 / 60, 4 / 60) == pytest.approx(5.0, abs=1e-3)


def test_update_position_due_north_for_an_hour_moves_one_degree():
    lat, lon = update_position(50.0, -3.0, 0, 60, 3600)   # 60 kn for an hour = 60 nm = 1 degree
    assert (lat, lon) == pytest.approx((51.0, -3.0), abs=1e-9)


def test_update_position_due_south_goes_the_other_way():
    lat, lon = update_position(50.0, -3.0, 180, 60, 3600)
    assert (lat, lon) == pytest.approx((49.0, -3.0), abs=1e-9)


def test_update_position_east_covers_the_right_distance_in_the_right_direction():
    lat, lon = update_position(50.0, -3.0, 90, 6, 600)     # 6 kn for 10 minutes = 1 nm
    assert lat == pytest.approx(50.0, abs=1e-12)
    assert lon > -3.0
    assert distance_nm(50.0, -3.0, lat, lon) == pytest.approx(1.0, abs=1e-6)


def test_update_position_distance_scales_with_speed_and_time():
    one = distance_nm(50, -3, *update_position(50, -3, 45, 5, 100))
    # Not exact: update_position uses the start latitude, distance_nm the mid-latitude.
    assert distance_nm(50, -3, *update_position(50, -3, 45, 10, 100)) == pytest.approx(2 * one, rel=1e-4)
    assert distance_nm(50, -3, *update_position(50, -3, 45, 5, 200)) == pytest.approx(2 * one, rel=1e-4)


def test_update_position_does_not_move_at_zero_speed():
    assert update_position(50.0, -3.0, 123, 0, 600) == (50.0, -3.0)


# --- segment_distance_nm: how close a path passes to a point ---------------------------------

def test_segment_distance_to_a_point_beside_the_middle_is_the_perpendicular_distance():
    # Segment runs 2 nm east along lat 50; the point is 1 minute of latitude (1 nm) north of its middle.
    east_2nm = 2 / (60 * math.cos(math.radians(50.0)))
    assert segment_distance_nm(50.0 + 1 / 60, -3.0 + east_2nm / 2, 50.0, -3.0, 50.0, -3.0 + east_2nm) == pytest.approx(1.0, abs=1e-3)


def test_segment_distance_past_the_end_is_the_distance_to_the_nearest_end():
    east_1nm = 1 / (60 * math.cos(math.radians(50.0)))
    # Point 3 nm beyond the east end: the distance is 3 nm to the end, not a perpendicular distance to the line.
    assert segment_distance_nm(50.0, -3.0 + 4 * east_1nm, 50.0, -3.0, 50.0, -3.0 + east_1nm) == pytest.approx(3.0, abs=1e-3)
    assert segment_distance_nm(50.0, -3.0 - 2 * east_1nm, 50.0, -3.0, 50.0, -3.0 + east_1nm) == pytest.approx(2.0, abs=1e-3)


def test_segment_distance_is_zero_for_a_point_on_the_segment():
    assert segment_distance_nm(50.0, -2.995, 50.0, -3.0, 50.0, -2.99) == pytest.approx(0.0, abs=1e-9)


def test_segment_distance_of_a_zero_length_segment_is_the_distance_to_that_point():
    assert segment_distance_nm(50.0 + 1 / 60, -3.0, 50.0, -3.0, 50.0, -3.0) == pytest.approx(1.0, abs=1e-6)
