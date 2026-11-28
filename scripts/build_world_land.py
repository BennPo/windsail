"""Build data/shoreline/world_land.geojson: a small, simplified world land layer for the setup map's overview.

Source: GSHHG high resolution, level 1 (continents and ocean islands; Antarctica is not in level 1).
Polygons smaller than MIN_AREA_DEG2 are dropped and the rest are simplified to about 2 km, which is fine for a
world-scale picture; the race map uses the accurate full-resolution tiles instead (simulation/coastline.py).

Run from the project root:  .venv\\Scripts\\python.exe scripts\\build_world_land.py
"""
import sys
from pathlib import Path

import numpy as np
import shapefile
import shapely
from shapely.geometry import MultiPolygon

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "shoreline" / "gshhg" / "h" / "GSHHS_h_L1.shp"
OUTPUT = ROOT / "data" / "shoreline" / "world_land.geojson"
MIN_AREA_DEG2 = 0.002    # drops specks, keeps small islands
SIMPLIFY_DEG = 0.02      # about 2 km


def main():
    if not SOURCE.exists():
        sys.exit(f"{SOURCE} not found: download the GSHHG shapefiles into data/shoreline/gshhg/ first")
    polygons = []
    with shapefile.Reader(str(SOURCE)) as reader:
        for record in reader.iterShapes():
            points, starts = record.points, list(record.parts) + [len(record.points)]
            rings = [points[a:b] for a, b in zip(starts, starts[1:])]
            polygon = shapely.Polygon(rings[0], rings[1:])
            if polygon.area >= MIN_AREA_DEG2:
                polygons.append(polygon)
    land = MultiPolygon([p for polygon in polygons for p in getattr(polygon.simplify(SIMPLIFY_DEG), "geoms", [polygon.simplify(SIMPLIFY_DEG)])
                         if not p.is_empty and p.geom_type == "Polygon"])
    land = shapely.transform(land, lambda coords: np.round(coords, 3))   # about 100 m: a smaller file
    OUTPUT.write_text(shapely.to_geojson(land))
    print(f"{len(land.geoms)} polygons, {OUTPUT.stat().st_size / 1e6:.1f} MB -> {OUTPUT}")


if __name__ == "__main__":
    main()
