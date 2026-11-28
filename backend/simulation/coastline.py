import math
from pathlib import Path

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import unary_union

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "shoreline"
GSHHG_DIR = DATA_DIR / "gshhg"   # raw GSHHG shapefiles (gitignored)
CACHE_DIR = DATA_DIR / "cache"   # small cropped regions (committed)


class Coastline:
    """Land for one rectangular region. Callers use (lat, lon); shapely's (lon, lat) order stays inside."""

    def __init__(self, land, bbox):
        self.land = land
        self.bbox = bbox  # (south, west, north, east)
        self._buffer_cache = {}
        shapely.prepare(self.land)

    @classmethod
    def for_region(cls, bbox, resolution="f", source_dir=GSHHG_DIR, cache_dir=CACHE_DIR):
        """Land covering bbox. Crops the global GSHHG file on first use and caches the crop as GeoJSON."""
        south, west = (math.floor(round(v * 10, 6)) / 10 for v in bbox[:2])
        north, east = (math.ceil(round(v * 10, 6)) / 10 for v in bbox[2:])
        region = (south, west, north, east)
        cache_file = Path(cache_dir) / f"gshhg_{resolution}_{south:.1f}_{west:.1f}_{north:.1f}_{east:.1f}.geojson"
        if cache_file.exists():
            return cls(shapely.from_geojson(cache_file.read_text()), region)

        land = _crop_gshhg(Path(source_dir) / resolution / f"GSHHS_{resolution}_L1.shp", region)
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(shapely.to_geojson(land))
        return cls(land, region)

    def _check_inside(self, lat, lon):
        south, west, north, east = self.bbox
        if not (south <= lat <= north and west <= lon <= east):
            raise ValueError(f"Position ({lat:.3f}, {lon:.3f}) is outside the coastline data area")

    def is_land(self, lat, lon):
        self._check_inside(lat, lon)
        return bool(self.land.contains(Point(lon, lat)))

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


def _crop_gshhg(shp_path, region):
    """Scan the global shapefile, keep only polygons whose bounding box touches region, clip them to it."""
    import shapefile  # pyshp; only needed when building a new crop

    if not shp_path.exists():
        raise FileNotFoundError(f"{shp_path} not found. Download GSHHG shapefiles into data/shoreline/gshhg/")
    south, west, north, east = region
    clip = box(west, south, east, north)
    pieces = []
    with shapefile.Reader(str(shp_path)) as reader:
        for s in reader.iterShapes():
            x0, y0, x1, y1 = s.bbox
            if x0 > east or x1 < west or y0 > north or y1 < south:
                continue
            pieces.append(shapely.make_valid(shape(s.__geo_interface__)).intersection(clip))
    return unary_union(pieces)
