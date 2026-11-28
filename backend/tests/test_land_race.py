import pytest
from shapely.geometry import box

from simulation.boat import Boat, get_boat_polar
from simulation.coastline import Coastline

BBOX = (49.9, -3.1, 50.1, -2.9)
WIND_FROM_NORTH = 0.0


@pytest.fixture
def island():
    return Coastline(box(-3.01, 49.99, -2.99, 50.01), BBOX)  # 0.02 deg square centred on (50.0, -3.0)


@pytest.fixture
def polar():
    return get_boat_polar("ALMYRA-EVASION-28", 10)


def test_boat_sailing_at_island_is_blocked_then_can_steer_off(island, polar):
    boat = Boat(50.0, -3.05, heading=90)  # beam reach east, straight at the island
    for _ in range(3600):
        boat.step(polar, WIND_FROM_NORTH, 90, 1.0, coastline=island)
    assert boat.lon < -3.01, "boat must never be on or past the shore"
    assert boat.speed == 0
    assert boat.groundings == 1

    stuck_at = boat.lon
    for _ in range(600):  # 30 s to turn round, then accelerate from rest with the speed lag
        boat.step(polar, WIND_FROM_NORTH, 270, 1.0, coastline=island)
    assert boat.lon < stuck_at - 0.01, "after turning away the boat sails off again (0.01 deg is ~0.4 nm)"
    assert boat.groundings == 1


def test_autopilot_sails_round_an_island_on_the_direct_line(island):
    from simulation.simulator import run_race
    from simulation.wind import constant_wind

    # Finish is due east, directly behind the island; wind from the north makes it a beam reach.
    result = run_race((50.0, -3.05), (50.0, -2.95), constant_wind(WIND_FROM_NORTH, 10), coastline=island)
    assert result["finish_time"]["computer"] is not None
    assert result["groundings"]["computer"] == 0


def test_race_starting_on_land_is_rejected(island):
    from simulation.simulator import run_race
    from simulation.wind import constant_wind

    with pytest.raises(ValueError, match="on land"):
        run_race((50.0, -3.0), (50.0, -2.95), constant_wind(WIND_FROM_NORTH, 10), coastline=island)
