import json

import pytest

from simulation.controls import distance_nm
from simulation.race import Race
from simulation.wind import constant_wind

START = (50.0, -3.0)
EAST_MARK = (50.0, -2.85)               # 5.8 nm due east of the start
WIND_FROM_NORTH = constant_wind(0.0, 10.0)


def east_race(**kwargs):
    kwargs.setdefault("opponent", False)
    return Race(START, [EAST_MARK], WIND_FROM_NORTH, **kwargs)


# --- Slice 1: clock, snapshot, one mark -------------------------------------------------------

def test_a_new_race_is_at_time_zero_with_the_player_at_rest_on_the_start():
    race = east_race(start_epoch=1000)
    snap = race.snapshot()
    player = snap["boats"]["player"]
    assert (snap["t"], snap["epoch"], snap["done"]) == (0, 1000, False)
    assert (player["lat"], player["lon"], player["speed"]) == (50.0, -3.0, 0.0)
    assert player["status"] == "sailing"
    assert player["heading"] == pytest.approx(90, abs=0.5)         # starts pointing at the first mark
    assert player["next_mark"] == 0
    assert player["dist_to_mark_nm"] == pytest.approx(distance_nm(*START, *EAST_MARK), rel=1e-6)


def test_advancing_moves_the_clock_and_sails_the_boat():
    race = east_race(start_epoch=1000)
    race.advance(60)
    snap = race.snapshot()
    assert (snap["t"], snap["epoch"]) == (60, 1060)
    player = snap["boats"]["player"]
    assert player["lon"] > -3.0 and player["speed"] > 0


def test_the_snapshot_reports_the_wind_at_the_boat():
    race = east_race()
    race.advance(10)
    player = race.snapshot()["boats"]["player"]
    assert (player["twd"], player["tws"]) == (0.0, 10.0)
    assert player["twa"] == pytest.approx(90, abs=0.5)
    assert player["beat_angle"] == pytest.approx(44.9)


def test_the_snapshot_is_plain_json():
    race = east_race()
    race.advance(30)
    json.dumps(race.snapshot())       # raises on numpy types or NaN-unfriendly objects


def test_rounding_the_last_mark_finishes_the_race():
    race = east_race()
    race.advance(6 * 3600)
    snap = race.snapshot()
    assert race.done and snap["done"]
    assert snap["boats"]["player"]["status"] == "finished"
    # 5.8 nm at 5.67 kn is about an hour: stops within the mark's radius, plus acceleration time.
    assert 3300 < snap["t"] < 3800


def test_advancing_a_finished_race_changes_nothing():
    race = east_race()
    race.advance(6 * 3600)
    before = race.snapshot()
    race.advance(600)
    assert race.snapshot() == before


def test_results_report_time_distance_and_status_per_boat():
    race = east_race()
    race.advance(6 * 3600)
    result = race.results()["player"]
    assert result["status"] == "finished"
    assert result["elapsed_s"] == pytest.approx(race.snapshot()["t"])
    assert result["distance_nm"] == pytest.approx(distance_nm(*START, *EAST_MARK), abs=0.15)   # near-straight path
    assert (result["tacks"], result["groundings"]) == (0, 0)


def test_whole_seconds_are_the_physics_step_so_time_acceleration_changes_nothing():
    slow, fast = east_race(), east_race()
    for _ in range(300):
        slow.advance(1)
    fast.advance(300)
    assert slow.snapshot() == fast.snapshot()


def test_fractions_of_a_second_carry_over_to_the_next_advance():
    race = east_race()
    for _ in range(5):
        race.advance(0.4)               # 2 seconds in total
    assert race.snapshot()["t"] == 2


# --- Slice 2: several marks, segment rounding, the computer boat ------------------------------

WEST_WIND = constant_wind(270.0, 10.0)   # from the west: the leg east is a run, the leg north a beam reach


def sail_player_to_next_mark(race, index):
    """Steer the player straight at its next mark until that mark is rounded."""
    for _ in range(3000):
        boat = race.snapshot()["boats"]["player"]
        if boat["next_mark"] > index:
            return
        race.set_player_heading(boat["bearing_to_mark"])
        race.advance(10)
    raise AssertionError("mark was never rounded")


def test_marks_are_rounded_in_order_and_the_last_one_finishes():
    marks = [(50.0, -2.9), (50.05, -2.9)]
    race = Race(START, marks, WEST_WIND, opponent=False)
    sail_player_to_next_mark(race, 0)
    assert race.snapshot()["boats"]["player"]["status"] == "sailing"
    assert race.snapshot()["boats"]["player"]["next_mark"] == 1
    sail_player_to_next_mark(race, 1)
    result = race.results()["player"]
    assert result["status"] == "finished" and result["marks_rounded"] == 2
    first, second = result["mark_times"]
    assert 0 < first < second == result["elapsed_s"]


def test_passing_a_later_mark_early_does_not_round_it():
    near_then_far = [(50.0, -2.85), (50.0, -2.95)]        # the second mark lies on the way to the first
    race = Race(START, near_then_far, WEST_WIND, opponent=False)
    race.advance(6 * 3600)                                 # straight east: passes the second mark, then the first
    result = race.results()["player"]
    assert result["marks_rounded"] == 1 and result["status"] == "sailing"


def test_a_fast_pass_is_caught_by_the_path_not_just_the_end_points():
    # Sail a reference race to find two consecutive positions, then put a mark exactly between them with a
    # radius smaller than half a step: neither end point is within the radius, but the path goes through it.
    reference = east_race(track_every=1)
    reference.set_player_heading(90)                      # both races steer due east, so they sail the same path
    reference.advance(1200)
    track = reference.track_since("player", 0)
    (lat1, lon1), (lat2, lon2) = track[1000], track[1001]
    step_nm = distance_nm(lat1, lon1, lat2, lon2)
    mark = ((lat1 + lat2) / 2, (lon1 + lon2) / 2)
    race = Race(START, [mark], WIND_FROM_NORTH, opponent=False, round_radius_nm=step_nm / 4)
    race.set_player_heading(90)
    race.advance(1200)
    assert race.results()["player"]["status"] == "finished"
    assert race.results()["player"]["elapsed_s"] == 1001


def test_a_race_can_include_a_computer_boat():
    assert list(Race(START, [EAST_MARK], WIND_FROM_NORTH, opponent=True).snapshot()["boats"]) == ["player", "computer"]
    assert list(Race(START, [EAST_MARK], WIND_FROM_NORTH, opponent=False).snapshot()["boats"]) == ["player"]


def test_the_computer_beats_to_windward_while_an_unsteered_player_stalls_in_irons():
    mark = (50.1, -3.0)                                    # 6 nm dead upwind
    race = Race(START, [mark], WIND_FROM_NORTH)
    race.advance(4 * 3600)
    results = race.results()
    assert results["computer"]["status"] == "finished"
    assert results["computer"]["tacks"] >= 2
    assert results["player"]["status"] == "sailing" and results["player"]["distance_nm"] < 1.0
    assert not race.done                                    # the player is still out there


def test_the_computer_sails_every_leg_in_turn():
    marks = [(50.0, -2.9), (50.05, -2.9), (50.05, -3.0)]
    race = Race(START, marks, WEST_WIND)
    race.advance(5 * 3600)
    computer = race.results()["computer"]
    assert computer["status"] == "finished" and computer["marks_rounded"] == 3
    assert computer["mark_times"] == sorted(computer["mark_times"])
    assert computer["groundings"] == 0


def test_a_race_is_done_when_every_boat_has_finished():
    race = Race(START, [EAST_MARK], WIND_FROM_NORTH)
    for _ in range(600):
        race.set_player_heading(race.snapshot()["boats"]["player"]["bearing_to_mark"])
        race.advance(10)
        if race.done:
            break
    assert race.done
    assert {b["status"] for b in race.snapshot()["boats"].values()} == {"finished"}


# --- Slice 3: ending, edges of the data, land, validation, tacks, tracks -----------------------

from shapely.geometry import box

from simulation.coastline import Coastline

ISLAND = Coastline(box(-3.01, 49.99, -2.99, 50.01), (49.9, -3.1, 50.1, -2.9))   # 0.02 deg square on (50.0, -3.0)


def test_ending_a_race_stops_the_boats_still_sailing():
    race = Race(START, [EAST_MARK], WIND_FROM_NORTH)
    race.advance(30)
    race.end()
    assert race.done
    assert {b["status"] for b in race.snapshot()["boats"].values()} == {"ended"}
    before = race.snapshot()
    race.advance(60)
    assert race.snapshot() == before


def test_ending_a_race_leaves_a_boat_that_already_finished_finished():
    race = Race(START, [EAST_MARK], WIND_FROM_NORTH)
    race.advance(6 * 3600)                                 # the computer reaches the mark; the player may too
    finished_before = {n for n, r in race.results().items() if r["status"] == "finished"}
    race.end()
    assert {n for n, r in race.results().items() if r["status"] == "finished"} == finished_before


def test_a_boat_that_leaves_the_wind_data_stops_with_the_reason():
    def provider(epoch, lat, lon):
        if lon > -2.95:
            raise ValueError("Position is outside the wind data area")
        return 0.0, 10.0, 10.0

    race = Race(START, [EAST_MARK], provider, opponent=False)
    race.advance(6 * 3600)
    player = race.snapshot()["boats"]["player"]
    assert player["status"] == "out_of_area"
    assert "outside the wind data area" in player["reason"]
    assert race.done


def test_a_snapshot_before_any_wind_is_available_still_works():
    def no_wind(epoch, lat, lon):
        raise ValueError("no wind")

    player = Race(START, [EAST_MARK], no_wind, opponent=False).snapshot()["boats"]["player"]
    assert player["tws"] is None and player["twa"] is None


def test_a_player_sailing_into_land_runs_aground_and_stays_out_of_it():
    race = Race((50.0, -3.05), [(50.0, -2.95)], WIND_FROM_NORTH, opponent=False, coastline=ISLAND)
    race.advance(1800)
    player = race.snapshot()["boats"]["player"]
    assert player["groundings"] == 1 and player["blocked"]
    assert player["status"] == "sailing"
    assert not ISLAND.is_land(player["lat"], player["lon"])


def test_the_computer_sails_round_land_that_blocks_the_direct_line():
    race = Race((50.0, -3.05), [(50.0, -2.95)], WIND_FROM_NORTH, coastline=ISLAND)
    race.advance(4 * 3600)
    computer = race.results()["computer"]
    assert computer["status"] == "finished" and computer["groundings"] == 0


@pytest.mark.parametrize("start, marks, message", [
    ((50.0, -3.0), [(50.0, -2.95)], "Start.*on land"),            # start inside the island
    ((50.0, -3.05), [(50.0, -3.0)], "Finish.*on land"),           # the only mark (the finish) on the island
    ((50.0, -3.05), [(50.0, -2.95), (50.0, -3.0)], "Finish.*on land"),
    ((50.0, -3.05), [(50.0, -3.0), (50.0, -2.95)], "Mark 1.*on land"),   # a middle mark on the island
])
def test_courses_with_a_point_on_land_are_rejected(start, marks, message):
    with pytest.raises(ValueError, match=message):
        Race(start, marks, WIND_FROM_NORTH, coastline=ISLAND)


def test_a_course_needs_at_least_one_mark():
    with pytest.raises(ValueError, match="at least one mark"):
        Race(START, [], WIND_FROM_NORTH)


def test_successive_course_points_must_differ():
    with pytest.raises(ValueError, match="same point"):
        Race(START, [START], WIND_FROM_NORTH)
    with pytest.raises(ValueError, match="same point"):
        Race(START, [EAST_MARK, EAST_MARK], WIND_FROM_NORTH)


def test_the_player_boat_turns_at_the_boats_turn_rate():
    race = east_race()
    race.set_player_heading(180)
    race.advance(5)
    assert race.snapshot()["boats"]["player"]["heading"] == pytest.approx(90 + 30, abs=0.5)    # 6 deg/s for 5 s


def test_crossing_the_wind_counts_as_a_tack_and_holding_a_course_does_not():
    race = Race(START, [(50.1, -3.0)], WIND_FROM_NORTH, opponent=False)    # wind from the north
    race.set_player_heading(60)                                             # starboard side
    race.advance(120)
    assert race.results()["player"]["tacks"] == 0
    race.set_player_heading(300)                                            # swing through the wind: a tack
    race.advance(120)
    assert race.results()["player"]["tacks"] == 1
    race.set_player_heading(60)
    race.advance(120)
    assert race.results()["player"]["tacks"] == 2


def test_the_distance_sailed_follows_the_path_not_the_straight_line():
    race = Race(START, [(50.1, -3.0)], WIND_FROM_NORTH, opponent=False)
    race.set_player_heading(60)
    race.advance(600)
    assert race.results()["player"]["distance_nm"] == pytest.approx(distance_nm(*START, race.snapshot()["boats"]["player"]["lat"], race.snapshot()["boats"]["player"]["lon"]), abs=0.05)
    race.set_player_heading(300)
    race.advance(900)
    boat = race.snapshot()["boats"]["player"]
    assert race.results()["player"]["distance_nm"] > distance_nm(*START, boat["lat"], boat["lon"]) + 0.5   # zig-zag


def test_track_points_are_sampled_and_can_be_read_from_an_index():
    race = east_race(track_every=5)
    race.advance(60)
    track = race.track_since("player", 0)
    assert len(track) == 1 + 12                           # the start plus one point every 5 s
    assert track[0] == [50.0, -3.0]
    assert race.track_since("player", 10) == track[10:]
    assert race.track_since("player", 13) == []
    json.dumps(track)


def test_a_race_can_have_only_the_computer_boat():
    race = Race(START, [EAST_MARK], WIND_FROM_NORTH, player=False)
    assert list(race.snapshot()["boats"]) == ["computer"]
    race.advance(6 * 3600)
    assert race.done and race.results()["computer"]["status"] == "finished"


def test_a_race_needs_at_least_one_boat():
    with pytest.raises(ValueError, match="at least one boat"):
        Race(START, [EAST_MARK], WIND_FROM_NORTH, player=False, opponent=False)


# --- T6: a small rounding zone ------------------------------------------------------------------

from simulation.race import ROUND_RADIUS_NM


def test_a_buoy_is_rounded_by_passing_within_about_thirty_metres():
    assert 0.01 <= ROUND_RADIUS_NM <= 0.02
    assert east_race().round_radius_nm == ROUND_RADIUS_NM


def test_a_pass_just_outside_the_zone_does_not_round_the_buoy():
    # Sail due east past a mark that lies north of the track by twice the zone: it must not count.
    offset_deg = 2 * ROUND_RADIUS_NM / 60
    mark = (50.0 + offset_deg, -2.9)
    race = Race(START, [mark], WIND_FROM_NORTH, opponent=False)
    race.set_player_heading(90)
    race.advance(3600)
    assert race.snapshot()["boats"]["player"]["lon"] > -2.9              # sailed right past it
    assert race.results()["player"]["marks_rounded"] == 0


def test_a_pass_just_inside_the_zone_rounds_the_buoy():
    offset_deg = 0.5 * ROUND_RADIUS_NM / 60
    race = Race(START, [(50.0 + offset_deg, -2.9)], WIND_FROM_NORTH, opponent=False)
    race.set_player_heading(90)
    race.advance(3600)
    assert race.results()["player"]["status"] == "finished"


def test_a_leg_shorter_than_a_few_zones_is_refused():
    too_short = (50.0, -3.0 + 2 * ROUND_RADIUS_NM / 60 / 0.64)           # about two zone radii away
    with pytest.raises(ValueError, match="too short"):
        Race(START, [too_short], WIND_FROM_NORTH, opponent=False)
    with pytest.raises(ValueError, match="Mark 2 .*too short"):
        Race(START, [(50.1, -3.0), (50.1, -3.0 + 2 * ROUND_RADIUS_NM / 60 / 0.64), (50.2, -3.0)],
             WIND_FROM_NORTH, opponent=False)


def test_the_computer_still_rounds_every_buoy_with_the_small_zone_even_beating_to_windward():
    marks = [(50.05, -3.0), (50.05, -2.95)]                              # first leg is dead upwind
    race = Race(START, marks, WIND_FROM_NORTH, opponent=True)
    race.advance(6 * 3600)
    computer = race.results()["computer"]
    assert computer["status"] == "finished" and computer["marks_rounded"] == 2
