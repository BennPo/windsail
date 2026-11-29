"""Gusts in a race: one shared field, felt by both boats, advanced in the fixed one-second step."""
import json

from simulation.gusts import GustField
from simulation.race import Race

START, MARK = (50.05, -3.0), (50.05, -2.9)     # a 3.9 nm run east
BBOX = (49.9, -3.2, 50.2, -2.7)


def gusty_wind(epoch, lat, lon):
    return 270.0, 10.0, 20.0


def race(seed=3, density=1.0, **kwargs):
    gusts = GustField(gusty_wind, BBOX, seed, start_epoch=0.0, density_per_nm2=density)
    return Race(START, [MARK], gusty_wind, gusts=gusts, **kwargs)


def test_without_gusts_the_snapshot_has_an_empty_gust_list():
    assert Race(START, [MARK], gusty_wind).snapshot()["gusts"] == []


def test_the_snapshot_lists_the_live_gusts():
    snap = race().snapshot()
    assert len(snap["gusts"]) > 100
    assert set(snap["gusts"][0]) == {"lat", "lon", "radius_nm", "kn"}
    json.dumps(snap)                    # still plain JSON


def test_both_boats_in_the_same_patch_feel_the_same_extra_wind():
    r = race(density=200.0)             # gusts everywhere, so the start is inside one
    r.advance(1)
    boats = r.snapshot()["boats"]
    assert boats["player"]["tws"] == boats["computer"]["tws"] > 10.0


def test_the_boats_feel_gusts_through_their_speed():
    calm, gusty = Race(START, [MARK], gusty_wind, opponent=False), race(density=50.0, opponent=False)
    calm.advance(1800)
    gusty.advance(1800)
    assert gusty.results()["player"]["distance_nm"] > calm.results()["player"]["distance_nm"]


def test_time_acceleration_changes_nothing_with_gusts_on():
    slow, fast = race(), race()
    for _ in range(300):
        slow.advance(1)
    fast.advance(300)
    assert slow.snapshot() == fast.snapshot()


def test_a_race_with_the_same_seed_is_repeated_exactly_and_another_seed_differs():
    a, b, c = race(seed=5), race(seed=5), race(seed=6)
    for r in (a, b, c):
        r.advance(600)
    assert a.snapshot() == b.snapshot() and a.results() == b.results()
    assert a.snapshot()["gusts"] != c.snapshot()["gusts"]


def test_the_gusts_do_not_depend_on_which_boats_are_racing():
    both, alone = race(), race(opponent=False)
    both.advance(300)
    alone.advance(300)
    assert both.snapshot()["gusts"] == alone.snapshot()["gusts"]
