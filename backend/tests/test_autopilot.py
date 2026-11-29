import math

import numpy as np
import pytest
from shapely.geometry import box

from simulation import autopilot as ap_module
from simulation.autopilot import Autopilot, score_headings
from simulation.boat import Boat, get_boat_polar
from simulation.controls import get_twa
from simulation.coastline import Coastline

BOAT = "ALMYRA-EVASION-28"
WIND_FROM_NORTH = 0.0
BBOX = (49.9, -3.1, 50.1, -2.9)


@pytest.fixture
def polar10():
    return get_boat_polar(BOAT, 10)   # beat angle 44.9 deg @ 4.53 kn, beam reach 5.67 kn


@pytest.fixture
def island():
    return Coastline(box(-3.01, 49.99, -2.99, 50.01), BBOX)   # 0.02 deg square centred on (50.0, -3.0)


def best_heading(headings, vmg):
    return headings[int(np.argmax(vmg))]


# --- score_headings ---------------------------------------------------------------------------

def test_crosswind_target_scores_best_on_a_beam_reach(polar10):
    headings, vmg = score_headings(polar10, WIND_FROM_NORTH, target_bearing=90)
    assert best_heading(headings, vmg) == 90
    assert vmg.max() == pytest.approx(5.67)


def test_headings_in_the_no_sail_zone_are_never_chosen(polar10):
    headings, vmg = score_headings(polar10, WIND_FROM_NORTH, target_bearing=0)
    in_irons = get_twa(headings, WIND_FROM_NORTH) < polar10["beat_angle"] - 1e-6   # tolerance for rounding
    assert in_irons.any()
    assert np.all(np.isneginf(vmg[in_irons]))


def test_upwind_target_scores_best_at_exactly_the_beat_angle_on_either_tack(polar10):
    headings, vmg = score_headings(polar10, WIND_FROM_NORTH, target_bearing=0)
    expected = 4.53 * math.cos(math.radians(44.9))     # beat speed x cos of the angle off the target
    assert vmg.max() == pytest.approx(expected, rel=1e-3)
    assert sorted(round(h, 1) for h in headings[np.isclose(vmg, vmg.max(), rtol=1e-6)]) == [44.9, 315.1]


def test_candidates_include_the_exact_beat_and_run_angles(polar10):
    headings, _ = score_headings(polar10, 100.0, target_bearing=0)
    assert any(np.isclose(headings, (100.0 + 44.9) % 360))
    assert any(np.isclose(headings, (100.0 - 44.9) % 360))
    assert any(np.isclose(headings, (100.0 + 179.0) % 360))


def test_heading_straight_at_the_target_scores_full_boat_speed(polar10):
    headings, vmg = score_headings(polar10, WIND_FROM_NORTH, target_bearing=90)
    assert vmg[headings == 90][0] == pytest.approx(5.67)     # cos(0) = 1
    assert vmg[headings == 270][0] == pytest.approx(-5.67)   # sailing directly away


def test_headings_towards_nearby_land_are_blocked_and_headings_away_are_not(polar10, island):
    lat, lon = 50.0, -3.0125     # about 0.1 nm west of the island's shore
    headings, vmg = score_headings(polar10, WIND_FROM_NORTH, 90, island, lat, lon, heading=270)
    assert np.isneginf(vmg[headings == 90][0])        # straight at the island
    assert np.isfinite(vmg[headings == 270][0])       # straight away from it


def nm_east(lon, nm, lat=50.0):
    return lon + nm / (60 * math.cos(math.radians(lat)))


def test_land_beyond_a_nearby_buoy_does_not_block_the_heading_straight_at_it(polar10):
    # Buoy 0.03 nm due east of the boat; a quay starts 0.1 nm past the buoy, inside the 2 minute lookahead.
    lat, lon = 50.0, -3.05
    quay = Coastline(box(nm_east(lon, 0.13), 49.95, -2.9, 50.05), BBOX)
    headings, vmg = score_headings(polar10, WIND_FROM_NORTH, 90, quay, lat, lon, heading=90, target_nm=0.03)
    assert np.isfinite(vmg[headings == 90][0])
    headings, vmg = score_headings(polar10, WIND_FROM_NORTH, 90, quay, lat, lon, heading=90)
    assert np.isneginf(vmg[headings == 90][0])        # without the buoy's distance the lookahead runs into the quay


def test_a_boat_in_irons_by_a_quay_still_has_headings_to_sail_on(polar10):
    # Mid-tack (heading 308.9, wind from the west) 0.033 nm off a quay to the west, next to a buoy by that quay.
    # Turning either way passes through a blocked direction, but holding a heading inside the no-sail zone
    # would leave the boat stopped there for good.
    quay_edge = -3.0
    quay = Coastline(box(-3.1, 49.97, quay_edge, 50.03), BBOX)
    lat, lon = 50.01529, nm_east(quay_edge, 0.0334)
    headings, vmg = score_headings(polar10, 270.0, 217.6, quay, lat, lon, heading=308.9, target_nm=0.022,
                                   clearance_nm=0.01)
    assert np.isfinite(vmg).any()


def test_a_boat_can_beat_up_a_channel_narrower_than_its_two_minute_lookahead(polar10):
    # A channel 0.25 nm wide, the boat in the middle, the buoy 1.2 nm dead upwind. Two minutes on either beat
    # would take it within the clearance of a quay, so it looks less far ahead and beats on.
    lat, west = 50.015, -3.0 - 0.125 / (60 * math.cos(math.radians(50.0)))
    channel = Coastline(box(-3.1, 49.97, west, 50.03).union(box(nm_east(west, 0.25), 49.97, -2.9, 50.03)), BBOX)
    headings, vmg = score_headings(polar10, 180.0, 180.0, channel, lat, -3.0, heading=135.1, target_nm=1.2)
    beats = np.isclose(headings, 135.1) | np.isclose(headings, 224.9)
    assert np.all(np.isfinite(vmg[beats]))


def test_autopilot_sails_straight_at_a_buoy_close_to_a_quay(polar10):
    # Buoy 0.03 nm due east, a quay 0.05 nm past it: closer to the buoy than the usual clearance from land.
    lat, lon = 50.0, -3.05
    buoy = (lat, nm_east(lon, 0.03))
    quay = Coastline(box(nm_east(lon, 0.08), 49.95, -2.9, 50.05), BBOX)
    pilot = Autopilot((lat, nm_east(lon, -0.2)), buoy)
    heading = pilot.choose_heading(Boat(lat, lon, heading=90), polar10, WIND_FROM_NORTH, 0, quay)
    assert heading == 90 and not pilot.stuck


def test_autopilot_keeps_the_full_clearance_on_a_leg_to_a_buoy_in_open_water(polar10):
    # 0.07 nm off a quay, for a buoy 3 nm away (bearing 10) far from land: the 2 minute path straight at the
    # buoy ends about 0.037 nm off the quay, inside the usual clearance, so the autopilot does not take it.
    lat, lon = 50.0, -3.05
    quay = Coastline(box(nm_east(lon, 0.07), 49.95, -2.9, 50.01), BBOX)
    buoy = (lat + 3 * math.cos(math.radians(10)) / 60, nm_east(lon, 3 * math.sin(math.radians(10))))
    pilot = Autopilot((49.99, lon), buoy)
    heading = pilot.choose_heading(Boat(lat, lon, heading=10), polar10, 100.0, 0, quay)   # beam reach
    assert heading != 10 and not pilot.stuck


# --- Autopilot.choose_heading -----------------------------------------------------------------

def test_cross_track_distance_is_signed_and_measured_from_the_start_finish_line():
    pilot = Autopilot((50.0, -3.0), (50.1, -3.0))             # line runs due north
    expected = 0.01 * 60 * math.cos(math.radians(50.0))       # 0.01 deg of longitude in nautical miles
    assert pilot.cross_track_nm(50.05, -3.01) == pytest.approx(expected, rel=1e-3)    # west = left = positive
    assert pilot.cross_track_nm(50.05, -2.99) == pytest.approx(-expected, rel=1e-3)   # east = right = negative
    assert pilot.cross_track_nm(50.05, -3.0) == pytest.approx(0.0, abs=1e-9)
    assert pilot.cross_track_nm(50.0, -3.0) == pytest.approx(0.0, abs=1e-9)


def test_first_choice_upwind_is_one_of_the_two_beating_headings(polar10):
    pilot = Autopilot((50.0, -3.0), (50.2, -3.0))
    boat = Boat(50.0, -3.0, heading=0)
    heading = pilot.choose_heading(boat, polar10, WIND_FROM_NORTH, now=0)
    assert round(heading, 1) in (44.9, 315.1)
    assert pilot.tack_count == 0 and not pilot.stuck


def test_choosing_twice_without_moving_does_not_tack(polar10):
    pilot = Autopilot((50.0, -3.0), (50.2, -3.0))
    boat = Boat(50.0, -3.0, heading=0)
    first = pilot.choose_heading(boat, polar10, WIND_FROM_NORTH, now=0)
    assert pilot.choose_heading(boat, polar10, WIND_FROM_NORTH, now=1) == first
    assert pilot.tack_count == 0


def sail(pilot, polar, finish_leg, seconds, wind_from=WIND_FROM_NORTH, boat=None, coastline=None):
    """Sail the autopilot for a while. Returns the boat and a list of (time, heading, cross_track) samples."""
    boat = boat or Boat(*finish_leg, heading=0)
    samples, tack_times = [], []
    for t in range(seconds):
        before = pilot.tack_count
        target = pilot.choose_heading(boat, polar, wind_from, t, coastline)
        boat.step(polar, wind_from, target, 1.0, coastline)
        if pilot.tack_count > before:
            tack_times.append(t)
        samples.append((t, boat.heading, pilot.cross_track_nm(boat.lat, boat.lon)))
    return boat, samples, tack_times


def test_beam_reach_course_is_held_without_any_tacks(polar10):
    pilot = Autopilot((50.0, -3.0), (50.0, -2.85))             # due east, wind from the north
    boat, samples, _ = sail(pilot, polar10, (50.0, -3.0), 1200, boat=Boat(50.0, -3.0, heading=90))
    assert pilot.tack_count == 0
    assert all(abs(h - 90) <= 5 for _, h, _ in samples)


def test_beating_sails_at_the_beat_angle_and_stays_near_the_course(polar10):
    pilot = Autopilot((50.0, -3.0), (50.2, -3.0))              # due north, straight into the wind
    boat, samples, tack_times = sail(pilot, polar10, (50.0, -3.0), 7200)
    assert pilot.tack_count >= 2, "a long beat needs several tacks"
    on_the_wind = [abs(get_twa(h, WIND_FROM_NORTH) - 44.9) <= 1.0 for t, h, _ in samples if t > 300]
    assert sum(on_the_wind) / len(on_the_wind) > 0.8, "should mostly sail close-hauled"
    assert max(abs(x) for _, _, x in samples) < ap_module.CORRIDOR_NM + 0.5, "stays near the start-finish line"
    assert boat.lat > 50.0, "makes progress to windward"


def test_tacks_are_never_closer_together_than_the_hold_time(polar10):
    pilot = Autopilot((50.0, -3.0), (50.2, -3.0))
    _, _, tack_times = sail(pilot, polar10, (50.0, -3.0), 7200)
    gaps = np.diff(tack_times)
    assert len(gaps) >= 1 and gaps.min() >= ap_module.TACK_HOLD


def test_autopilot_reaches_a_downwind_finish(polar10):
    from simulation.simulator import run_race
    from simulation.wind import constant_wind
    result = run_race((50.1, -3.0), (50.0, -3.0), constant_wind(WIND_FROM_NORTH, 10))
    assert result["finish_time"]["computer"] is not None


# --- Autopilot with land ----------------------------------------------------------------------

def test_a_boat_boxed_in_by_land_is_reported_stuck_and_keeps_its_heading(polar10):
    # A 0.001 degree pocket of water inside a large block of land: every lookahead path hits land.
    land = box(-3.1, 49.9, -2.9, 50.1).difference(box(-3.0005, 49.9995, -2.9995, 50.0005))
    pocket = Coastline(land, BBOX)
    pilot = Autopilot((50.0, -3.0), (50.0, -2.95))
    boat = Boat(50.0, -3.0, heading=123)
    assert pilot.choose_heading(boat, polar10, WIND_FROM_NORTH, 0, pocket) == 123
    assert pilot.stuck


def test_a_boat_pointing_at_nearby_land_is_given_a_heading_that_turns_it_away(polar10, island):
    pilot = Autopilot((50.0, -3.05), (50.0, -2.95))
    boat = Boat(50.0, -3.0, heading=90)
    boat.lat, boat.lon = 50.0, -3.0125                    # about 0.1 nm from the shore, bow on to the island
    heading = pilot.choose_heading(boat, polar10, WIND_FROM_NORTH, 0, island)
    assert not pilot.stuck
    assert heading != 90


@pytest.mark.parametrize("lon", [-3.0125, -3.0115, -3.0105])
def test_a_boat_heading_for_land_at_close_range_sails_away_without_grounding(polar10, island, lon):
    pilot = Autopilot((50.0, -3.05), (50.0, -2.95))
    boat = Boat(50.0, lon, heading=90, tau=5.0)
    boat.speed = 4.0
    sail(pilot, polar10, None, 300, boat=boat, coastline=island)
    assert boat.groundings == 0


def test_autopilot_never_asks_for_a_heading_inside_the_no_sail_zone(polar10):
    pilot = Autopilot((50.0, -3.0), (50.2, -3.0))
    boat = Boat(50.0, -3.0, heading=0)
    _, samples, _ = sail(pilot, polar10, (50.0, -3.0), 1800, boat=boat)
    # Allow the brief swing through the wind while a tack is in progress: it must stay a small share of the time.
    in_irons = [get_twa(h, WIND_FROM_NORTH) < 44.0 for _, h, _ in samples]
    assert sum(in_irons) / len(in_irons) < 0.1
