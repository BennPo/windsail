import math
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "shoreline"
SOURCE = DATA_DIR / "osm" / "uk_land.shp"   # OpenStreetMap land polygons cropped to the UK by scripts/build_uk_land.py
CACHE_DIR = DATA_DIR / "cache"              # cropped 1 degree tiles live in cache/tiles
UK_BBOX = (49.0, -11.0, 61.0, 2.5)          # (south, west, north, east): the only area WindSail covers. Keep in step with frontend/src/setup/course.ts


def inside_uk(lat, lon):
    south, west, north, east = UK_BBOX
    return south <= lat <= north and west <= lon <= east


class Coastline:
    """Land for one rectangular region. Callers use (lat, lon); shapely's (lon, lat) order stays inside."""

    def __init__(self, land, bbox):
        self.land = land
        self.bbox = bbox  # (south, west, north, east)
        self._buffer_cache = {}
        shapely.prepare(self.land)

    @classmethod
    def for_region(cls, bbox, source=SOURCE, cache_dir=CACHE_DIR):
        """Land covering bbox = (south, west, north, east), which must lie inside the UK area (UK_BBOX).

        The land comes from 1 degree tiles, each cropped once from the OpenStreetMap land polygons and then cached
        as GeoJSON, so a new region costs a few seconds and a repeated one is instant. The region's data area is
        exactly bbox, so it can match the wind data's area.
        """
        south, west, north, east = bbox
        if not (inside_uk(south, west) and inside_uk(north, east)):
            raise ValueError(f"Region {tuple(bbox)} is outside the supported area (the UK: south {UK_BBOX[0]}, west {UK_BBOX[1]}, "
                             f"north {UK_BBOX[2]}, east {UK_BBOX[3]})")
        tiles = [land_tile(lat0, lon0, source, cache_dir)
                 for lat0 in range(math.floor(south), max(math.ceil(north), math.floor(south) + 1))
                 for lon0 in range(math.floor(west), max(math.ceil(east), math.floor(west) + 1))]
        land = shapely.clip_by_rect(shapely.union_all(tiles), west, south, east, north)
        return cls(land, tuple(bbox))

    def _check_inside(self, lat, lon):
        south, west, north, east = self.bbox
        if not (south <= lat <= north and west <= lon <= east):
            raise ValueError(f"Position ({lat:.3f}, {lon:.3f}) is outside the coastline data area")

    def is_land(self, lat, lon):
        self._check_inside(lat, lon)
        return bool(self.land.intersects(Point(lon, lat)))   # the shore itself counts as land

    def crosses_land(self, lat1, lon1, lat2, lon2):
        self._check_inside(lat1, lon1)
        self._check_inside(lat2, lon2)
        return bool(self.land.intersects(LineString([(lon1, lat1), (lon2, lat2)])))

    def crosses_land_many(self, lat, lon, end_lats, end_lons, clearance_nm=0.0):
        """Vectorised crosses_land from one start to many end points. Returns a bool array.

        clearance_nm > 0 treats land as that much bigger, so segments passing closer than that to the
        shore count as blocked. Segments that end outside the region count as blocked (there is no land
        or wind data there), so a lookahead near the edge never raises.
        """
        self._check_inside(lat, lon)
        end_lats, end_lons = np.asarray(end_lats, float), np.asarray(end_lons, float)
        south, west, north, east = self.bbox
        outside = (end_lats < south) | (end_lats > north) | (end_lons < west) | (end_lons > east)
        coords = np.stack([np.broadcast_to([lon, lat], (len(end_lats), 2)), np.column_stack([end_lons, end_lats])], axis=1)
        land = self._buffered(clearance_nm) if clearance_nm > 0 else self.land
        return shapely.intersects(land, shapely.linestrings(coords)) | outside

    def rings(self):
        """Outer outline of every land polygon as a list of (lat, lon) points, for drawing."""
        parts, polygons = [self.land], []
        while parts:  # flatten nested Multi*/GeometryCollections that clipping can produce
            g = parts.pop()
            if g.geom_type == "Polygon":
                polygons.append(g)
            elif hasattr(g, "geoms"):
                parts.extend(g.geoms)
        return [[(lat, lon) for lon, lat in p.exterior.coords] for p in polygons]

    def _buffered(self, clearance_nm):
        """Land grown by clearance_nm, computed once per clearance. Buffering is done with longitude scaled
        by cos(latitude) so the margin is the same distance east-west as north-south."""
        if clearance_nm not in self._buffer_cache:
            k = math.cos(math.radians((self.bbox[0] + self.bbox[2]) / 2))
            squashed = affinity.scale(self.land, xfact=k, yfact=1, origin=(0, 0))
            grown = affinity.scale(squashed.buffer(clearance_nm / 60), xfact=1 / k, yfact=1, origin=(0, 0))
            shapely.prepare(grown)
            self._buffer_cache[clearance_nm] = grown
        return self._buffer_cache[clearance_nm]


def land_tile(lat0, lon0, source=SOURCE, cache_dir=CACHE_DIR):
    """Land inside the 1 degree tile whose south-west corner is (lat0, lon0): from the cache, else cropped.

    Tiles are named for their source (osm_...), so tiles made from some other data are never mistaken for these.
    """
    source, cache_dir = Path(source), Path(cache_dir)
    tile_file = cache_dir / "tiles" / f"osm_{lat0}_{lon0}.geojson"
    if tile_file.exists():
        return shapely.from_geojson(tile_file.read_text())
    land = _crop_tile(source, lat0, lon0)
    tile_file.parent.mkdir(parents=True, exist_ok=True)
    tile_file.write_text(shapely.to_geojson(land))
    return land


@lru_cache(maxsize=4)
def _record_boxes(shp_path):
    """Bounding box (west, south, east, north) of every record in a shapefile, read straight from its files."""
    with open(shp_path, "rb") as shp, open(shp_path[:-4] + ".shx", "rb") as shx:
        shx.seek(100)
        offsets = np.frombuffer(shx.read(), dtype=">i4").reshape(-1, 2)[:, 0] * 2
        boxes = []
        for offset in offsets:
            shp.seek(int(offset) + 12)               # skip the record header and shape type
            boxes.append(struct.unpack("<4d", shp.read(32)))
    return np.array(boxes)


@lru_cache(maxsize=256)
def _record_polygon(shp_path, index):
    """One record as a shapely polygon. Cached because a piece of land often serves more than one tile."""
    import shapefile  # pyshp; only needed when a tile has to be built

    with shapefile.Reader(shp_path) as reader:
        record = reader.shape(index)
    points, starts = np.asarray(record.points), list(record.parts) + [len(record.points)]
    rings = [points[a:b] for a, b in zip(starts, starts[1:])]
    return shapely.Polygon(rings[0], rings[1:])


def _crop_tile(shp_path, lat0, lon0):
    """Land of the 1 degree tile at (lat0, lon0): only the polygons whose bounding box touches it are read."""
    if not shp_path.exists():
        raise FileNotFoundError(f"{shp_path} not found. Put the OSM land polygons in data/shoreline/osm/land_polygons/ "
                                f"and run scripts/build_uk_land.py")
    path = str(shp_path)
    boxes = _record_boxes(path)
    west, south, east, north = lon0, lat0, lon0 + 1, lat0 + 1
    hits = np.nonzero((boxes[:, 0] <= east) & (boxes[:, 2] >= west) & (boxes[:, 1] <= north) & (boxes[:, 3] >= south))[0]
    pieces = []
    for index in hits:
        polygon = _record_polygon(path, int(index))
        try:
            piece = shapely.clip_by_rect(polygon, west, south, east, north)
        except shapely.errors.GEOSException:        # an invalid source polygon: repair, then clip
            piece = shapely.clip_by_rect(shapely.make_valid(polygon), west, south, east, north)
        if not piece.is_empty:
            pieces.append(piece)
    return shapely.make_valid(shapely.union_all(pieces)) if pieces else shapely.Polygon()
