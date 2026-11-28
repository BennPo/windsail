import math

import numpy as np
import pytest

from simulation.boat import Boat, get_boat_polar, polar_speed
from simulation.controls import distance_nm

BOAT = "ALMYRA-EVASION-28"

# Expected numbers below are read by hand from boat_polars/ALMYRA-EVASION-28.csv (columns 6,8,10,12,14,16,20 kn).
# At 10 kn: beat 44.9 deg @ 4.53 kn, 52:4.99 60:5.34 75:5.63 90:5.67 110:5.49 120:5.25 135:4.81 150:4.39,
#           run 179.0 deg @ 4.06 kn.
# At 8 kn:  beat 45.5 @ 4.11, 52:4.49, 90:5.02, run 177.9 @ 3.35.   At 6 kn: beat 47.2 @ 3.52, 90:4.27.
# At 20 kn: beat 46.2 @ 5.56, 90:6.76, run 179.8 @ 6.27.


@pytest.fixture
def polar10():
    return get_boat_polar(BOAT, 10)


# --- get_boat_polar ---------------------------------------------------------------------------

def test_polar_at_a_tabulated_wind_speed_returns_the_csv_column(polar10):
    assert polar10["beat_angle"] == pytest.approx(44.9)
    assert polar10["run_angle"] == pytest.approx(179.0)
    table = polar10["polar"]
    assert table.index.tolist() == pytest.approx([44.9, 52, 60, 75, 90, 110, 120, 135, 150, 179.0])
    assert table.loc[44.9] == pytest.approx(4.53)   # beat speed sits at the beat angle
    assert table.loc[90] == pytest.approx(5.67)
    assert table.loc[150] == pytest.approx(4.39)
    assert table.loc[179.0] == pytest.approx(4.06)  # run speed sits at the run angle


def test_polar_between_wind_speeds_is_linearly_interpolated():
    polar = get_boat_polar(BOAT, 9)   # halfway between the 8 and 10 kn columns
    assert polar["beat_angle"] == pytest.approx((45.5 + 44.9) / 2)
    assert polar["run_angle"] == pytest.approx((177.9 + 179.0) / 2)
    assert polar["polar"].loc[90] == pytest.approx((5.02 + 5.67) / 2)
    assert polar["polar"].loc[52] == pytest.approx((4.49 + 4.99) / 2)
    assert polar["polar"].loc[polar["beat_angle"]] == pytest.approx((4.11 + 4.53) / 2)


def test_polar_interpolation_stays_between_neighbouring_columns():
    for wind in (6.5, 7.9, 11, 13, 15.5, 19):
        speed90 = get_boat_polar(BOAT, wind)["polar"].loc[90]
        assert 4.27 <= speed90 <= 6.76


def test_polar_above_the_table_uses_the_highest_column():
    polar = get_boat_polar(BOAT, 35)
    assert polar["beat_angle"] == pytest.approx(46.2)
    assert polar["polar"].loc[90] == pytest.approx(6.76)


def test_polar_below_the_table_fades_to_zero_speed_but_keeps_the_6_kn_angles():
    calm = get_boat_polar(BOAT, 3)   # halfway between 0 kn (no speed) and the 6 kn column
    assert calm["beat_angle"] == pytest.approx(47.2)
    assert calm["polar"].loc[90] == pytest.approx(4.27 / 2)


def test_no_wind_gives_no_speed_at_any_angle():
    assert (get_boat_polar(BOAT, 0)["polar"] == 0).all()


def test_stronger_wind_is_never_slower_on_a_beam_reach():
    speeds = [get_boat_polar(BOAT, w)["polar"].loc[90] for w in (2, 6, 8, 10, 12, 14, 16, 20)]
    assert speeds == sorted(speeds)


# --- polar_speed ------------------------------------------------------------------------------

def test_polar_speed_is_zero_in_the_no_sail_zone(polar10):
    assert polar_speed(polar10, 0) == 0
    assert polar_speed(polar10, 20) == 0
    assert polar_speed(polar10, 44) == 0          # just inside the 44.9 deg beat angle


def test_polar_speed_at_and_beyond_the_beat_angle(polar10):
    assert polar_speed(polar10, 44.9) == pytest.approx(4.53)
    assert polar_speed(polar10, 90) == pytest.approx(5.67)
    assert polar_speed(polar10, 120) == pytest.approx(5.25)


def test_polar_speed_interpolates_between_angles(polar10):
    assert polar_speed(polar10, 100) == pytest.approx((5.67 + 5.49) / 2)   # halfway between 90 and 110


def test_polar_speed_dead_downwind_uses_the_run_speed(polar10):
    assert polar_speed(polar10, 179) == pytest.approx(4.06)
    assert polar_speed(polar10, 180) == pytest.approx(4.06)


def test_polar_speed_works_on_arrays(polar10):
    speeds = polar_speed(polar10, np.array([0, 90, 120, 180]))
    assert speeds.tolist() == pytest.approx([0, 5.67, 5.25, 4.06])


# --- Boat -------------------------------------------------------------------------------------

def test_new_boat_is_at_rest_with_a_normalised_heading():
    boat = Boat(50.0, -3.0, heading=370)
    assert boat.heading == 10
    assert (boat.lat, boat.lon, boat.speed) == (50.0, -3.0, 0.0)
    assert (boat.blocked, boat.groundings) == (False, 0)


def test_boat_accelerates_along_the_exponential_response_curve(polar10):
    boat = Boat(50.0, -3.0, heading=90, tau=10.0)
    for _ in range(10):                                   # one time constant has passed
        boat.step(polar10, 0.0, 90, 1.0)                  # wind from the north: beam reach, target 5.67 kn
    assert boat.speed == pytest.approx(5.67 * (1 - math.exp(-1)), rel=1e-9)


def test_boat_speed_response_does_not_depend_on_the_step_size(polar10):
    fine, coarse = Boat(50.0, -3.0, heading=90, tau=10.0), Boat(50.0, -3.0, heading=90, tau=10.0)
    for _ in range(100):
        fine.step(polar10, 0.0, 90, 0.5)
    for _ in range(10):
        coarse.step(polar10, 0.0, 90, 5.0)
    assert fine.speed == pytest.approx(coarse.speed, rel=1e-9)


def test_boat_coasts_to_a_stop_when_pointed_into_the_wind(polar10):
    boat = Boat(50.0, -3.0, heading=0, tau=10.0)
    boat.speed = 5.0
    for _ in range(10):
        boat.step(polar10, 0.0, 0, 1.0)                   # heading 0 with wind from 0: in irons, target 0
    assert boat.speed == pytest.approx(5.0 * math.exp(-1), rel=1e-9)
    for _ in range(300):
        boat.step(polar10, 0.0, 0, 1.0)
    assert boat.speed < 0.01


def test_boat_turns_no_faster_than_its_turn_rate(polar10):
    boat = Boat(50.0, -3.0, heading=0, turn_rate=6.0)
    boat.step(polar10, 0.0, 90, 5.0)
    assert boat.heading == 30
    for _ in range(10):
        boat.step(polar10, 0.0, 90, 5.0)
    assert boat.heading == 90


def test_boat_moves_east_when_heading_east(polar10):
    boat = Boat(50.0, -3.0, heading=90, tau=1.0)
    for _ in range(3600):
        boat.step(polar10, 0.0, 90, 1.0)
    assert boat.lat == pytest.approx(50.0, abs=1e-9)
    assert boat.lon > -3.0
    # An hour at 5.67 kn is 5.67 nm, less a couple of seconds spent accelerating.
    assert 5.6 < distance_nm(50.0, -3.0, boat.lat, boat.lon) < 5.68


def test_boat_goes_equally_fast_on_port_and_starboard_tack(polar10):
    port, starboard = Boat(50.0, -3.0, heading=90, tau=5.0), Boat(50.0, -3.0, heading=270, tau=5.0)
    for _ in range(60):
        port.step(polar10, 0.0, 90, 1.0)
        starboard.step(polar10, 0.0, 270, 1.0)
    assert port.speed == pytest.approx(starboard.speed)


def test_boat_does_not_move_in_no_wind():
    calm = get_boat_polar(BOAT, 0)
    boat = Boat(50.0, -3.0, heading=90, tau=5.0)
    for _ in range(600):
        boat.step(calm, 0.0, 90, 1.0)
    assert boat.speed == 0
    assert (boat.lat, boat.lon) == (50.0, -3.0)


def test_boat_without_a_coastline_ignores_land_logic(polar10):
    boat = Boat(50.0, -3.0, heading=90, tau=5.0)
    for _ in range(60):
        boat.step(polar10, 0.0, 90, 1.0, coastline=None)
    assert not boat.blocked and boat.groundings == 0
