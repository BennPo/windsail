"""Download and cache everything the Falmouth demo course needs, so it also works with no internet.

Run once while online, from the project root:  .venv/Scripts/python.exe scripts/prewarm_demo.py
The wind goes into data/weather/ and the coastline tiles into data/shoreline/cache/tiles/. Needs the UK land data (scripts/build_uk_land.py).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from main import AREA_MARGIN_DEG, FORECAST_HOURS, _snap_out  # noqa: E402  (the same area the API computes)
from simulation.coastline import Coastline  # noqa: E402
from simulation.wind import load_wind_field  # noqa: E402

# The course the "Falmouth demo" button fills in (frontend/src/setup/SetupScreen.tsx)
COURSE = [(50.15659, -5.05092), (50.15753, -5.05015), (50.15705, -5.04853), (50.15783, -5.04121),
          (50.15341, -5.03607), (50.14765, -5.03483), (50.13778, -5.03206)]

lats, lons = [p[0] for p in COURSE], [p[1] for p in COURSE]
area = _snap_out((min(lats) - AREA_MARGIN_DEG, min(lons) - AREA_MARGIN_DEG, max(lats) + AREA_MARGIN_DEG, max(lons) + AREA_MARGIN_DEG))
wind = load_wind_field(area, FORECAST_HOURS)
print(f"wind cached for {area}: {len(wind.lats)} grid points, {wind.u.shape[1]} hours")
land = Coastline.for_region(area)
print(f"coastline cached: {len(land.rings())} land polygons")
