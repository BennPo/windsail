from pathlib import Path

import pytest
from shapely.geometry import box

from coastline import Coastline

# A 0.02 degree square island centred on (50.0, -3.0), inside a 0.2 degree region.
BBOX = (49.9, -3.1, 50.1, -2.9)  # south, west, north, east


@pytest.fixture
def island():
    return Coastline(box(-3.01, 49.99, -2.99, 50.01), BBOX)  # shapely box(minx=lon, miny=lat, maxx, maxy)


def test_is_land_inside_island_and_not_in_open_water(island):
    assert island.is_land(50.0, -3.0)
    assert not island.is_land(50.05, -3.05)


def test_segment_through_island_crosses_land_but_one_beside_it_does_not(island):
    assert island.crosses_land(50.0, -3.05, 50.0, -2.95)        # west to east straight through
    assert not island.crosses_land(50.02, -3.05, 50.02, -2.95)  # same line, 0.01 deg north of the shore


def test_segment_ending_on_the_island_crosses_land(island):
    assert island.crosses_land(50.05, -3.0, 50.0, -3.0)


def write_gshhg_like_shapefile(source_dir):
    """A tiny stand-in for GSHHS_f_L1.shp: our island plus one far-away polygon that should be skipped."""
    import shapefile

    (source_dir / "f").mkdir(parents=True)
    with shapefile.Writer(str(source_dir / "f" / "GSHHS_f_L1"), shapeType=shapefile.POLYGON) as w:
        w.field("id", "N")
        w.poly([[(-3.01, 49.99), (-3.01, 50.01), (-2.99, 50.01), (-2.99, 49.99), (-3.01, 49.99)]])
        w.record(1)
        w.poly([[(10.0, 10.0), (10.0, 11.0), (11.0, 11.0), (11.0, 10.0), (10.0, 10.0)]])
        w.record(2)


def test_for_region_crops_the_source_once_then_loads_from_cache(tmp_path):
    import shutil

    source, cache = tmp_path / "gshhg", tmp_path / "cache"
    write_gshhg_like_shapefile(source)

    first = Coastline.for_region(BBOX, source_dir=source, cache_dir=cache)
    assert first.is_land(50.0, -3.0)
    assert not first.is_land(50.05, -3.05)
    assert len(list(cache.glob("*.geojson"))) == 1

    shutil.rmtree(source)  # the cached crop must be enough on its own
    second = Coastline.for_region(BBOX, source_dir=source, cache_dir=cache)
    assert second.is_land(50.0, -3.0)


def test_crosses_land_many_checks_several_segments_from_one_start(island):
    # From open water west of the island: east (through it), north, south, west (all clear).
    blocked = island.crosses_land_many(50.0, -3.05, [50.0, 50.05, 49.95, 50.0], [-2.95, -3.05, -3.05, -3.09])
    assert blocked.tolist() == [True, False, False, False]


def test_clearance_blocks_segments_that_pass_too_close_to_shore(island):
    # A west-east line 0.002 deg (~0.12 nm) north of the island's north shore.
    ends = ([50.012], [-2.95])
    assert island.crosses_land_many(50.012, -3.05, *ends).tolist() == [False]
    assert island.crosses_land_many(50.012, -3.05, *ends, clearance_nm=0.2).tolist() == [True]
    assert island.crosses_land_many(50.012, -3.05, *ends, clearance_nm=0.05).tolist() == [False]


REAL_GSHHG = Path(__file__).resolve().parents[2] / "data" / "shoreline" / "gshhg" / "f" / "GSHHS_f_L1.shp"
DEVON = (49.9, -4.0, 50.8, -2.9)


@pytest.mark.skipif(not REAL_GSHHG.exists(), reason="GSHHG full-resolution data not downloaded")
def test_real_devon_coastline():
    devon = Coastline.for_region(DEVON)  # builds (or reuses) the committed cache crop in data/shoreline/cache
    for name, lat, lon in [("Exeter", 50.72, -3.53), ("Torquay", 50.46, -3.53), ("Dartmoor", 50.57, -3.9)]:
        assert devon.is_land(lat, lon), name
    for name, lat, lon in [("Lyme Bay", 50.4, -3.0), ("English Channel", 50.0, -3.0)]:
        assert not devon.is_land(lat, lon), name
    assert devon.crosses_land(50.4, -3.0, 50.46, -3.53)  # from Lyme Bay into Torquay


def test_rings_give_land_outlines_in_lat_lon_order(island):
    rings = island.rings()
    assert len(rings) == 1
    assert sorted(set(rings[0])) == [(49.99, -3.01), (49.99, -2.99), (50.01, -3.01), (50.01, -2.99)]


def test_points_outside_the_region_raise(island):
    with pytest.raises(ValueError):
        island.is_land(50.5, -3.0)
    with pytest.raises(ValueError):
        island.crosses_land(50.0, -3.0, 50.0, -3.5)
