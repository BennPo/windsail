"""Build data/shoreline/overview_land.geojson: a small, simplified UK land layer for the setup map's wide view.

Source: data/shoreline/osm/uk_land.shp (run scripts/build_uk_land.py first). Specks smaller than MIN_AREA_DEG2 are dropped and
the rest are simplified to about 200 m, which is fine for a country-wide picture; the race map and the zoomed-in setup map
use the accurate 1 degree tiles instead (simulation/coastline.py).

Run from the project root:  .venv/Scripts/python.exe scripts/build_overview_land.py
"""
import sys
from pathlib import Path

import numpy as np
import shapefile
import shapely
from shapely.geometry import MultiPolygon

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "shoreline" / "osm" / "uk_land.shp"
OUTPUT = ROOT / "data" / "shoreline" / "overview_land.geojson"
MIN_AREA_DEG2 = 0.0001   # about 0.4 square km: drops specks, keeps small islands
SIMPLIFY_DEG = 0.002     # about 200 m


def main():
    if not SOURCE.exists():
        sys.exit(f"{SOURCE} not found: run scripts/build_uk_land.py first")
    pieces = []
    with shapefile.Reader(str(SOURCE)) as reader:
        for record in reader.iterShapes():
            points, starts = record.points, list(record.parts) + [len(record.points)]
            rings = [points[a:b] for a, b in zip(starts, starts[1:])]
            pieces.append(shapely.Polygon(rings[0], rings[1:]))
    # The source is split into overlapping pieces: join them first (so no seams show, and a thin piece of a big
    # landmass is not mistaken for a speck), then drop specks and simplify.
    land = shapely.union_all(shapely.make_valid(pieces))
    polygons = [q for p in getattr(land, "geoms", [land]) if p.area >= MIN_AREA_DEG2
                for q in getattr(p.simplify(SIMPLIFY_DEG), "geoms", [p.simplify(SIMPLIFY_DEG)])
                if q.geom_type == "Polygon" and not q.is_empty]
    land = shapely.transform(MultiPolygon(polygons), lambda coords: np.round(coords, 3))   # about 100 m: a smaller file
    OUTPUT.write_text(shapely.to_geojson(land))
    print(f"{len(land.geoms)} polygons, {OUTPUT.stat().st_size / 1e6:.1f} MB -> {OUTPUT}")


if __name__ == "__main__":
    main()
