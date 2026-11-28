"""Shared fakes and helpers for the API tests: no network, a small island, a short race in open sea."""
import pytest
from shapely.geometry import box

from simulation.coastline import Coastline
from simulation.wind import WindField

T0 = 1_700_000_000                                   # first forecast hour (epoch seconds)
ISLAND = box(-3.01, 49.99, -2.99, 50.01)             # 0.02 degree square island on (50.0, -3.0)
SEA_START, SEA_MARK = (50.05, -3.0), (50.05, -2.995)  # a short race in open sea, north of the island


class FakeData:
    """Stand-ins for the network-backed loaders, recording what they were asked for."""

    def __init__(self, wind_from=0.0, wind_kn=10.0):
        self.wind_from, self.wind_kn, self.wind_requests, self.now = wind_from, wind_kn, [], T0 + 3 * 3600

    def wind_loader(self, bbox, hours):
        self.wind_requests.append((bbox, hours))
        south, west, north, east = bbox
        speed, direction = [[self.wind_kn] * hours], [[self.wind_from] * hours]
        return WindField([(south + north) / 2], [(west + east) / 2], T0, 3600, speed, direction, speed, bbox)

    def coastline_loader(self, bbox):
        return Coastline(ISLAND, tuple(bbox))

    def tile_loader(self, lat0, lon0):
        return ISLAND.intersection(box(lon0, lat0, lon0 + 1, lat0 + 1))

    def clock(self):
        return self.now


def course(start=SEA_START, marks=(SEA_MARK,), **extra):
    return {"boat_id": "ALMYRA-EVASION-28", "start": {"lat": start[0], "lon": start[1]},
            "marks": [{"lat": m[0], "lon": m[1]} for m in marks], "opponent": False, **extra}


def new_race(client, **kwargs):
    response = client.post("/api/races", json=course(**kwargs))
    assert response.status_code == 200, response.text
    return response.json()
