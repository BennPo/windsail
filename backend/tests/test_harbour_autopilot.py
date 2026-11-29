"""The computer boat in a harbour: a channel between two quays with buoys close to the quays."""
import math

import pytest
from shapely.geometry import box

from simulation.coastline import Coastline
from simulation.race import Race
from simulation.wind import constant_wind


def lon_nm(nm, lat=50.0):
    """nm east-west as degrees of longitude at lat."""
    return nm / 60 / math.cos(math.radians(lat))


def harbour(width_nm, buoy_gap_nm, wind_from, kn=10, seconds=3 * 3600):
    """Race the computer boat down a north-south channel width_nm wide between two quays (open at both ends).

    It starts near the east quay, rounds a buoy buoy_gap_nm off the west quay, one in mid-channel, then one
    buoy_gap_nm off the east quay. Returns the computer boat's results.
    """
    centre = -3.0
    west, east = centre - lon_nm(width_nm / 2), centre + lon_nm(width_nm / 2)
    land = box(-3.1, 49.97, west, 50.03).union(box(east, 49.97, -2.9, 50.03))
    coastline = Coastline(land, (49.95, -3.1, 50.05, -2.9))
    gap = lon_nm(buoy_gap_nm)
    start = (50.025, east - lon_nm(0.04))
    marks = [(50.015, west + gap), (49.995, centre), (50.0, east - gap)]
    race = Race(start, marks, constant_wind(wind_from, kn), coastline=coastline, player=False)
    race.advance(seconds)
    return race.results()["computer"]


@pytest.mark.parametrize("wind_from", [0, 90, 180, 270])
@pytest.mark.parametrize("buoy_gap_nm", [0.02, 0.04, 0.08])
@pytest.mark.parametrize("width_nm", [0.15, 0.25, 0.4])
def test_computer_rounds_every_buoy_in_a_harbour_without_grounding(width_nm, buoy_gap_nm, wind_from):
    result = harbour(width_nm, buoy_gap_nm, wind_from)
    assert (result["status"], result["marks_rounded"], result["groundings"]) == ("finished", 3, 0)
