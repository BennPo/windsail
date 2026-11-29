"""Build data/shoreline/osm/uk_land.shp: the OpenStreetMap land polygons cropped to the UK area.

Source: the "split, WGS84" land polygons from https://osmdata.openstreetmap.de/data/land-polygons.html, unzipped to
data/shoreline/osm/land_polygons/. Every polygon whose bounding box touches UK_BBOX is kept whole (the race code clips
to its own area), which makes a file about 3% the size of the worldwide one. After this runs the worldwide folder is no
longer needed and can be deleted.

Run from the project root:  .venv/Scripts/python.exe scripts/build_uk_land.py
"""
import sys
from pathlib import Path

import shapefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from simulation.coastline import UK_BBOX  # noqa: E402

SOURCE = ROOT / "data" / "shoreline" / "osm" / "land_polygons" / "land_polygons.shp"
OUTPUT = ROOT / "data" / "shoreline" / "osm" / "uk_land"


def main():
    if not SOURCE.exists():
        sys.exit(f"{SOURCE} not found: download the OSM land polygons (split, WGS84) and unzip them into "
                 f"data/shoreline/osm/land_polygons/ first")
    south, west, north, east = UK_BBOX
    kept = 0
    with shapefile.Reader(str(SOURCE)) as reader, shapefile.Writer(str(OUTPUT), shapeType=shapefile.POLYGON) as writer:
        writer.field("id", "N")
        for shape in reader.iterShapes():
            w, s, e, n = shape.bbox
            if e >= west and w <= east and n >= south and s <= north:
                writer.shape(shape)
                writer.record(kept)
                kept += 1
    Path(str(OUTPUT) + ".prj").write_text(Path(SOURCE.with_suffix(".prj")).read_text())
    size = Path(str(OUTPUT) + ".shp").stat().st_size / 1e6
    print(f"{kept} polygons, {size:.0f} MB -> {OUTPUT}.shp")


if __name__ == "__main__":
    main()
