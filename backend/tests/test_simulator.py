import pytest
from shapely.geometry import box

from simulation.coastline import Coastline
from simulation.controls import distance_nm
from simulation.race import ROUND_RADIUS_NM
from simulation.simulator import polar_for, run_race
from simulation.wind import WindField, constant_wind

BOAT = "ALMYRA-EVASION-28"
WIND_FROM_NORTH = 0.0


# --- polar_for --------------------------------------------------------------------------------

def test_polar_for_reuses_the_polar_for_winds_within_a_quarter_knot_step():
    assert polar_for(BOAT, 10.0) is polar_for(BOAT, 10.05)      # both round to 10.00 kn
    assert polar_for(BOAT, 10.0) is not polar_for(BOAT, 10.3)   # rounds to 10.25 kn


def test_polar_for_matches_the_rounded_wind_speed():
    polar = polar_for(BOAT, 9.9)                                 # rounds to 10.0 kn
    assert polar["beat_angle"] == pytest.approx(44.9)
    assert polar["polar"].loc[90] == pytest.approx(5.67)


# --- run_race: who sails ----------------------------------------------------------------------

def test_only_the_computer_boat_sails_unless_a_player_heading_is_given():
    result = run_race((50.0, -3.0), (50.0, -2.95), constant_wind(WIND_FROM_NORTH, 10))
    assert list(result["finish_time"]) == ["computer"]
    assert list(result["tracks"]) == ["computer"]
    assert list(result["groundings"]) == ["computer"]


def test_a_player_boat_is_added_when_a_heading_is_supplied():
    result = run_race((50.0, -3.0), (50.0, -2.95), constant_wind(WIND_FROM_NORTH, 10), player_heading=90)
    assert sorted(result["finish_time"]) == ["computer", "player"]


def test_tracks_start_at_the_start_and_grow_every_tick():
    result = run_race((50.0, -3.0), (50.0, -2.95), constant_wind(WIND_FROM_NORTH, 10))
    track = result["tracks"]["computer"]
    assert track[0] == (50.0, -3.0)
    assert len(track) == result["finish_time"]["computer"] + 1   # the start, then one point per second sailed


# --- run_race: sailing ------------------------------------------------------------------------

def test_beam_reach_race_takes_about_distance_over_speed():
    start, finish = (50.0, -3.0), (50.0, -2.85)
    result = run_race(start, finish, constant_wind(WIND_FROM_NORTH, 10))
    sailed_nm = distance_nm(*start, *finish) - ROUND_RADIUS_NM   # finishes on entering the rounding circle
    steady_seconds = sailed_nm / 5.67 * 3600                # steady 5.67 kn beam reach
    elapsed = result["finish_time"]["computer"]
    assert steady_seconds < elapsed < steady_seconds + 150  # plus time spent accelerating and turning
    assert result["tacks"] == 0
    assert result["groundings"] == {"computer": 0}
    assert result["stopped"] == {}


def test_computer_and_player_on_the_same_reach_finish_at_about_the_same_time():
    result = run_race((50.0, -3.0), (50.0, -2.85), constant_wind(WIND_FROM_NORTH, 10), player_heading=90)
    times = result["finish_time"]
    assert times["computer"] == pytest.approx(times["player"], abs=60)


def test_a_beat_needs_tacking_and_a_boat_pointed_straight_at_the_finish_never_arrives():
    start, finish = (50.0, -3.0), (50.15, -3.0)             # 9 nm dead upwind
    result = run_race(start, finish, constant_wind(WIND_FROM_NORTH, 10), player_heading=0)
    vmg_max = 4.53 * 0.7096                                 # beat speed x cos(44.9 deg) = 3.21 kn
    best_possible = (distance_nm(*start, *finish) - ROUND_RADIUS_NM) / vmg_max * 3600
    assert result["finish_time"]["player"] is None
    assert best_possible < result["finish_time"]["computer"] < 1.25 * best_possible
    assert result["tacks"] >= 2
    player_end = result["tracks"]["player"][-1]
    assert distance_nm(*player_end, *finish) > 8             # stalled head to wind barely moved


def test_max_seconds_ends_the_race_before_the_finish():
    result = run_race((50.0, -3.0), (50.0, -2.85), constant_wind(WIND_FROM_NORTH, 10), max_seconds=60)
    assert result["finish_time"]["computer"] is None
    assert len(result["tracks"]["computer"]) == 61
    assert result["stopped"] == {}


def test_a_finish_almost_on_top_of_the_start_is_refused():
    with pytest.raises(ValueError, match="too short"):
        run_race((50.0, -3.0), (50.0, -3.0005), constant_wind(WIND_FROM_NORTH, 10))   # about 0.02 nm away


def test_a_race_that_starts_just_outside_the_short_leg_limit_finishes_quickly():
    result = run_race((50.0, -3.0), (50.0, -3.0025), constant_wind(WIND_FROM_NORTH, 10))   # about 0.1 nm away
    assert 0 < result["finish_time"]["computer"] < 120


def test_identical_start_and_finish_is_rejected_with_a_clear_error():
    with pytest.raises(ValueError, match="same point"):
        run_race((50.0, -3.0), (50.0, -3.0), constant_wind(WIND_FROM_NORTH, 10))


def test_a_calm_never_gets_the_boat_to_the_finish():
    result = run_race((50.0, -3.0), (50.0, -2.95), constant_wind(WIND_FROM_NORTH, 0), max_seconds=1800)
    assert result["finish_time"]["computer"] is None
    assert distance_nm(*result["tracks"]["computer"][-1], 50.0, -3.0) == 0


# --- run_race: wind provider ------------------------------------------------------------------

def test_the_wind_is_read_at_the_boats_position_and_the_simulated_time():
    calls = []

    def provider(epoch, lat, lon):
        calls.append((epoch, lat, lon))
        return WIND_FROM_NORTH, 10.0, 10.0

    run_race((50.0, -3.0), (50.0, -2.95), provider, start_epoch=500, max_seconds=3)
    assert calls[0] == (500, 50.0, -3.0)                   # first tick: start time, start position
    assert [c[0] for c in calls] == [500, 501, 502]        # one lookup per tick
    assert calls[1][2] > -3.0                              # the boat has moved east by the second tick


def test_wind_changing_over_space_changes_the_race():
    """Stronger wind in the east half of the box: the same leg is faster there than in uniform 6 kn."""
    bbox = (49.9, -3.1, 50.1, -2.8)
    gradient = WindField([50.0, 50.0], [-3.1, -2.8], 0, 3600, [[6.0] * 3, [16.0] * 3], [[0.0] * 3] * 2, [[6.0] * 3, [16.0] * 3], bbox)
    start, finish = (50.0, -3.05), (50.0, -2.85)
    graded = run_race(start, finish, gradient.at)["finish_time"]["computer"]
    light = run_race(start, finish, constant_wind(WIND_FROM_NORTH, 6))["finish_time"]["computer"]
    strong = run_race(start, finish, constant_wind(WIND_FROM_NORTH, 16))["finish_time"]["computer"]
    assert strong < graded < light


def test_a_boat_that_leaves_the_wind_data_stops_with_a_reason():
    bbox = (49.99, -3.01, 50.01, -2.99)
    small = WindField([50.0], [-3.0], 0, 3600, [[10.0] * 3], [[0.0] * 3], [[10.0] * 3], bbox)
    result = run_race((50.0, -3.0), (50.0, -2.9), small.at)
    assert "outside the wind data area" in result["stopped"]["computer"]
    assert result["finish_time"]["computer"] is None
    assert 1 < len(result["tracks"]["computer"]) < 3600     # sailed a while, then stopped at the edge


def test_a_race_starting_outside_the_wind_time_range_stops_at_once():
    field = WindField([50.0], [-3.0], 1000, 3600, [[10.0] * 3], [[0.0] * 3], [[10.0] * 3], (49.9, -3.1, 50.1, -2.9))
    result = run_race((50.0, -3.0), (50.0, -2.95), field.at, start_epoch=0)
    assert "Time is outside" in result["stopped"]["computer"]
    assert result["tracks"]["computer"] == [(50.0, -3.0)]
    ok = run_race((50.0, -3.0), (50.0, -2.95), field.at, start_epoch=1000, max_seconds=10)
    assert ok["stopped"] == {}


# --- run_race: land ---------------------------------------------------------------------------

@pytest.fixture
def island():
    return Coastline(box(-3.01, 49.99, -2.99, 50.01), (49.9, -3.1, 50.1, -2.9))


def test_a_finish_on_land_is_rejected(island):
    with pytest.raises(ValueError, match="Finish.*on land"):
        run_race((50.0, -3.05), (50.0, -3.0), constant_wind(WIND_FROM_NORTH, 10), coastline=island)


def test_a_start_on_land_is_rejected(island):
    with pytest.raises(ValueError, match="Start.*on land"):
        run_race((50.0, -3.0), (50.0, -2.95), constant_wind(WIND_FROM_NORTH, 10), coastline=island)


def test_a_boat_sailing_straight_into_land_is_counted_as_grounded_and_stays_out_of_the_island(island):
    result = run_race((50.0, -3.05), (50.0, -2.95), constant_wind(WIND_FROM_NORTH, 10), coastline=island,
                      player_heading=90, max_seconds=1800)
    assert result["groundings"]["player"] == 1
    assert result["finish_time"]["player"] is None
    assert all(not island.is_land(*p) for p in result["tracks"]["player"])
    assert result["groundings"]["computer"] == 0
    assert result["autopilot_stuck_s"] == 0
