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


def write_land_shapefile(directory):
    """A tiny stand-in for uk_land.shp: our island plus one far-away polygon that should be skipped."""
    import shapefile

    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "uk_land"
    with shapefile.Writer(str(path), shapeType=shapefile.POLYGON) as w:
        w.field("id", "N")
        w.poly([[(-3.01, 49.99), (-3.01, 50.01), (-2.99, 50.01), (-2.99, 49.99), (-3.01, 49.99)]])
        w.record(1)
        w.poly([[(-8.0, 58.0), (-8.0, 59.0), (-7.0, 59.0), (-7.0, 58.0), (-8.0, 58.0)]])
        w.record(2)
    return Path(str(path) + ".shp")


def test_for_region_crops_the_source_once_then_loads_from_cache(tmp_path):
    import shutil

    cache = tmp_path / "cache"
    source = write_land_shapefile(tmp_path / "osm")

    first = Coastline.for_region(BBOX, source=source, cache_dir=cache)
    assert first.bbox == BBOX                              # exactly the region asked for
    assert first.is_land(50.0, -3.0)
    assert not first.is_land(50.05, -3.05)
    assert len(list((cache / "tiles").glob("*.geojson"))) == 4   # one cached file per 1 degree tile touched

    source.with_suffix('.shp').unlink()  # the cached tiles must be enough on their own
    second = Coastline.for_region(BBOX, source=source, cache_dir=cache)
    assert second.is_land(50.0, -3.0)


def test_land_that_crosses_a_tile_edge_is_joined_back_together(tmp_path):
    cache = tmp_path / "cache"
    source = write_land_shapefile(tmp_path / "osm")                     # the island straddles the lon -3.0 tile edge
    coast = Coastline.for_region(BBOX, source=source, cache_dir=cache)
    assert coast.is_land(50.0, -3.005) and coast.is_land(50.0, -2.995)         # both sides of the edge
    assert coast.crosses_land(50.0, -3.05, 50.0, -2.95)
    assert len(coast.rings()) == 1                                             # one island, not two halves


def test_tiles_are_reused_by_later_regions(tmp_path):
    import shutil

    cache = tmp_path / "cache"
    source = write_land_shapefile(tmp_path / "osm")
    Coastline.for_region(BBOX, source=source, cache_dir=cache)
    source.with_suffix('.shp').unlink()
    smaller = Coastline.for_region((49.95, -3.05, 50.05, -2.95), source=source, cache_dir=cache)   # same tiles
    assert smaller.is_land(50.0, -3.0)
    with pytest.raises(FileNotFoundError):                 # a tile never built needs the source again
        Coastline.for_region((60.0, -8.0, 60.1, -7.9), source=source, cache_dir=cache)


def test_a_region_of_open_sea_is_valid_and_empty(tmp_path):
    cache = tmp_path / "cache"
    source = write_land_shapefile(tmp_path / "osm")
    sea = Coastline.for_region((56.0, -10.0, 56.2, -9.8), source=source, cache_dir=cache)
    assert not sea.is_land(56.1, -9.9)
    assert not sea.crosses_land(56.0, -10.0, 56.2, -9.8)
    assert sea.rings() == []
    again = Coastline.for_region((56.0, -10.0, 56.2, -9.8), source=source, cache_dir=cache)    # empty tile caches too
    assert not again.is_land(56.1, -9.9)


def test_a_region_covering_several_tiles_loads_each_tile(tmp_path):
    cache = tmp_path / "cache"
    source = write_land_shapefile(tmp_path / "osm")
    wide = Coastline.for_region((49.5, -4.5, 51.5, -1.5), source=source, cache_dir=cache)   # lat 49-51 (3 tiles) x lon -5 to -2 (4 tiles)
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


REAL_OSM = Path(__file__).resolve().parents[2] / "data" / "shoreline" / "osm" / "uk_land.shp"
DEVON = (49.9, -4.0, 50.8, -2.9)


@pytest.mark.skipif(not REAL_OSM.exists(), reason="UK land data not built: run scripts/build_uk_land.py")
def test_real_devon_coastline():
    devon = Coastline.for_region(DEVON)  # builds (or reuses) the cached tiles in data/shoreline/cache
    for name, lat, lon in [("Exeter", 50.72, -3.53), ("Torre, Torquay", 50.4735, -3.539), ("Dartmoor", 50.57, -3.9),
                           ("Berry Head", 50.40, -3.485)]:
        assert devon.is_land(lat, lon), name
    for name, lat, lon in [("Lyme Bay", 50.4, -3.0), ("English Channel", 50.0, -3.0), ("mid Tor Bay", 50.43, -3.50)]:
        assert not devon.is_land(lat, lon), name
    assert devon.crosses_land(50.4, -3.0, 50.4735, -3.539)  # from Lyme Bay into Torquay


@pytest.mark.skipif(not REAL_OSM.exists(), reason="UK land data not built: run scripts/build_uk_land.py")
def test_real_split_pieces_join_into_land_with_no_seams_in_it():
    # Exeter lies inland: wherever the source's grid cuts, the dissolved land must have no hole or line there.
    devon = Coastline.for_region(DEVON)
    assert devon.crosses_land(50.72, -3.7, 50.72, -3.3)                      # a west-east line inland is all land
    assert devon.is_land(50.72, -3.6) and devon.is_land(50.72, -3.4)
    assert devon.land.buffer(0).is_valid


def test_rings_give_land_outlines_in_lat_lon_order(island):
    rings = island.rings()
    assert len(rings) == 1
    assert sorted(set(rings[0])) == [(49.99, -3.01), (49.99, -2.99), (50.01, -3.01), (50.01, -2.99)]


def test_points_outside_the_region_raise(island):
    with pytest.raises(ValueError):
        island.is_land(50.5, -3.0)
    with pytest.raises(ValueError):
        island.crosses_land(50.0, -3.0, 50.0, -3.5)


# --- the UK limit and the source -------------------------------------------------------------

def test_tiles_are_named_for_their_source_so_old_data_is_never_reused(tmp_path):
    cache = tmp_path / "cache"
    Coastline.for_region(BBOX, source=write_land_shapefile(tmp_path / "osm"), cache_dir=cache)
    assert {f.name for f in (cache / "tiles").glob("*.geojson")} == {f"osm_{la}_{lo}.geojson" for la in (49, 50) for lo in (-4, -3)}


def test_overlapping_source_pieces_become_one_island_with_no_seam(tmp_path):
    import shapefile

    path = tmp_path / "osm" / "uk_land"
    path.parent.mkdir()
    with shapefile.Writer(str(path), shapeType=shapefile.POLYGON) as w:      # two halves that overlap slightly
        w.field("id", "N")
        w.poly([[(-3.01, 49.99), (-3.01, 50.01), (-2.995, 50.01), (-2.995, 49.99), (-3.01, 49.99)]]); w.record(1)
        w.poly([[(-3.005, 49.99), (-3.005, 50.01), (-2.99, 50.01), (-2.99, 49.99), (-3.005, 49.99)]]); w.record(2)
    coast = Coastline.for_region(BBOX, source=Path(str(path) + ".shp"), cache_dir=tmp_path / "cache")
    assert len(coast.rings()) == 1 and coast.is_land(50.0, -3.0)


def test_a_region_outside_the_uk_is_refused(tmp_path):
    source = write_land_shapefile(tmp_path / "osm")
    for bbox in [(40.0, -3.1, 40.2, -2.9), (50.0, 10.0, 50.2, 10.2), (61.5, -3.0, 61.8, -2.8)]:
        with pytest.raises(ValueError, match="outside the supported area"):
            Coastline.for_region(bbox, source=source, cache_dir=tmp_path / "cache")


def test_inside_uk_is_the_box_from_minus_11_to_2_5_and_49_to_61():
    from simulation.coastline import UK_BBOX, inside_uk

    assert UK_BBOX == (49.0, -11.0, 61.0, 2.5)
    assert inside_uk(50.4, -3.5) and inside_uk(60.5, -1.2) and inside_uk(49.0, -11.0)
    assert not inside_uk(48.9, -3.0) and not inside_uk(55.0, 2.6) and not inside_uk(55.0, -11.1)


def test_a_missing_source_file_says_how_to_build_it(tmp_path):
    with pytest.raises(FileNotFoundError, match="build_uk_land"):
        Coastline.for_region(BBOX, source=tmp_path / "nope.shp", cache_dir=tmp_path / "cache")
