from pathlib import Path

import pytest
from shapely.geometry import box

from simulation.coastline import Coastline

# A 0.02 degree square island centred on (50.0, -3.0), inside a 0.2 degree region.
BBOX = (49.9, -3.1, 50.1, -2.9)  # south, west, north, east


@pytest.fixture
def island():
    return Coastline(box(-3.01, 49.99, -2.99, 50.01), BBOX)  # shapely box(minx=lon, miny=lat, maxx, maxy)


def test_is_land_inside_island_and_not_in_open_water(island):
    assert island.is_land(50.0, -3.0)
    assert not island.is_land(50.05, -3.05)


def test_a_point_exactly_on_the_shore_counts_as_land(island):
    assert island.is_land(50.0, -2.99)       # on the east edge of the island
    assert island.is_land(49.99, -3.01)      # on a corner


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
    assert first.bbox == BBOX                              # exactly the region asked for
    assert first.is_land(50.0, -3.0)
    assert not first.is_land(50.05, -3.05)
    assert len(list((cache / "tiles").glob("*.geojson"))) == 4   # one cached file per 1 degree tile touched

    shutil.rmtree(source)  # the cached tiles must be enough on their own
    second = Coastline.for_region(BBOX, source_dir=source, cache_dir=cache)
    assert second.is_land(50.0, -3.0)


def test_land_that_crosses_a_tile_edge_is_joined_back_together(tmp_path):
    source, cache = tmp_path / "gshhg", tmp_path / "cache"
    write_gshhg_like_shapefile(source)                     # the island straddles the lon -3.0 tile edge
    coast = Coastline.for_region(BBOX, source_dir=source, cache_dir=cache)
    assert coast.is_land(50.0, -3.005) and coast.is_land(50.0, -2.995)         # both sides of the edge
    assert coast.crosses_land(50.0, -3.05, 50.0, -2.95)
    assert len(coast.rings()) == 1                                             # one island, not two halves


def test_tiles_are_reused_by_later_regions(tmp_path):
    import shutil

    source, cache = tmp_path / "gshhg", tmp_path / "cache"
    write_gshhg_like_shapefile(source)
    Coastline.for_region(BBOX, source_dir=source, cache_dir=cache)
    shutil.rmtree(source)
    smaller = Coastline.for_region((49.95, -3.05, 50.05, -2.95), source_dir=source, cache_dir=cache)   # same tiles
    assert smaller.is_land(50.0, -3.0)
    with pytest.raises(FileNotFoundError):                 # a tile never built needs the source again
        Coastline.for_region((60.0, 10.0, 60.1, 10.1), source_dir=source, cache_dir=cache)


def test_a_region_of_open_sea_is_valid_and_empty(tmp_path):
    source, cache = tmp_path / "gshhg", tmp_path / "cache"
    write_gshhg_like_shapefile(source)
    sea = Coastline.for_region((40.0, -20.0, 40.2, -19.8), source_dir=source, cache_dir=cache)
    assert not sea.is_land(40.1, -19.9)
    assert not sea.crosses_land(40.0, -20.0, 40.2, -19.8)
    assert sea.rings() == []
    again = Coastline.for_region((40.0, -20.0, 40.2, -19.8), source_dir=source, cache_dir=cache)    # empty tile caches too
    assert not again.is_land(40.1, -19.9)


def test_a_region_covering_several_tiles_loads_each_tile(tmp_path):
    source, cache = tmp_path / "gshhg", tmp_path / "cache"
    write_gshhg_like_shapefile(source)
    wide = Coastline.for_region((49.5, -4.5, 51.5, -1.5), source_dir=source, cache_dir=cache)   # lat 49-51 (3 tiles) x lon -5 to -2 (4 tiles)
    assert wide.is_land(50.0, -3.0)
    assert len(list((cache / "tiles").glob("*.geojson"))) == 12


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
