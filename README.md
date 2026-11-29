# WindSail

Sail a real boat through real forecast wind, on a real coastline around the UK, and race a computer sailor.

Pick a start and some buoys on a map of the UK, Ireland and the Channel (latitude 49 to 61, longitude -11 to 2.5). WindSail downloads the Open-Meteo wind forecast for that area, crops the
coastline, and puts you at the helm. The boat's speed comes from a real ORC polar, so it slows head to wind, tacks, and
runs aground if you steer it into land. The sea is shaded darker where the wind is stronger.
Gusts drift across the water with the wind, as darker patches of sea, and both boats feel them.

This is an educational simulation, not a tool for real navigation. See [WindSail_MVP.md](WindSail_MVP.md) for the plan.

## Run it

You need Python 3.13 and Node 22 or newer. From the project root:

```bash
# once: set up the backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt     # or: uv pip install -r requirements.txt

# once: install the frontend
cd frontend && npm install && cd ..
```

Then run two things, in two terminals:

```bash
# 1. The API (single worker: races live in memory), from the backend folder, on port 8010
cd backend
../.venv/Scripts/python.exe -m uvicorn main:app --port 8010

# 2. The app, from the frontend folder (it proxies /api to port 8010)
cd frontend
npm run dev
```

Open the address Vite prints (usually http://localhost:5173). Set `VITE_API_TARGET` if the API is somewhere else.

### Controls

| | |
|---|---|
| **Setup** | Click the map to place the start, then each buoy. Drag a pin to move it. Type coordinates in the panel. A pin on land turns red. |
| **Steer** | `←` `→` or `A` `D` turn the boat (hold `Shift` for fine steering), or drag the compass dial (top right). |
| **Time** | `×1`, `×10`, `×60`, `×300`. `Space` pauses. |
| **Camera** | **Follow boat**, **Whole course**, or drag the map to look around. |

The last buoy is the finish. Buoys are rounded in order: pass through the orange ring around each one (a radius of about 28 m). Buoys must be at least 0.06 nautical miles apart. The red wedge on the compass is where the boat cannot sail.

## Data

| What | Where | How to get it |
|---|---|---|
| Wind forecast | Open-Meteo, cached in `data/weather/` | Downloaded the first time you race somewhere new, then kept forever, so repeat races work offline |
| Coastline | OpenStreetMap land polygons, cropped to the UK, then into 1 degree tiles in `data/shoreline/cache/tiles/` | Download "land polygons, split, WGS84" from [osmdata.openstreetmap.de](https://osmdata.openstreetmap.de/data/land-polygons.html) and unzip it into `data/shoreline/osm/land_polygons/`. Then run `python scripts/build_uk_land.py` (about 15 s, makes `data/shoreline/osm/uk_land.shp`, 45 MB). After that the big download can be deleted. Tiles are built on first use (a few seconds) |
| Overview for the setup map | `data/shoreline/overview_land.geojson` | `python scripts/build_overview_land.py` (about 40 s, needs `uk_land.shp`) |
| Boat polars | `backend/simulation/boat_polars/*.csv` | One file per boat; it appears in the picker |

### The offline demo

The **Brixham demo** button fills in a short course in Tor Bay, Devon. To make it work with no internet, run this once
while online and keep the `data/` folder:

```bash
.venv/Scripts/python.exe scripts/prewarm_demo.py
```

Nearby courses share the same cached area, because the race area is rounded outward to a 0.1 degree grid.

## Tests

```bash
.venv/Scripts/python.exe -m pytest        # 301 backend tests: physics, wind, coastline, autopilot, harbours, gusts, API, live race
cd frontend && npm test                   # 63 frontend tests: course building, formatting, wind colours, coast outlines, land tiles, gusts
```

## How it fits together

- `backend/simulation/` is the simulation: `boat.py` (polar and boat), `wind.py` (forecast as a field over space and time),
  `coastline.py` (land tiles, collision, the UK limit), `autopilot.py` (the computer sailor), `race.py` (one race, in fixed one-second steps).
- `backend/main.py` is the FastAPI app. A race is created with `POST /api/races`, then driven over a websocket at
  `/api/races/{id}/live`: the server paces the race and pushes state, the browser sends the heading, speed and pause.
- `frontend/` is React, TypeScript and MapLibre GL. The map has no tiles and no fonts, so it works offline.

## Credits

**Wind data**
- Weather data by [Open-Meteo.com](https://open-meteo.com/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Forecasts come from the ECMWF IFS model.

**Coastline data**
- © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors. Land polygons processed by [osmdata.openstreetmap.de](https://osmdata.openstreetmap.de/data/land-polygons.html), licensed under the [Open Database Licence (ODbL)](https://opendatacommons.org/licenses/odbl/). WindSail crops this data to the UK and cuts it into tiles; if you share those derived files, they stay under the ODbL and need the same credit.

**Boat performance data**
- Boat polars are predicted performance data from the [ORC](https://orc.org/) rating system, obtained via the [jieter/orc-data](https://github.com/jieter/orc-data) project. Check the licence and terms of the source repository before redistributing the polar files.

**Software**
- Backend: [FastAPI](https://fastapi.tiangolo.com/), [NumPy](https://numpy.org/), [pandas](https://pandas.pydata.org/), [Shapely](https://shapely.readthedocs.io/), [pyshp](https://github.com/GeospatialPython/pyshp), the [Open-Meteo Python client](https://github.com/open-meteo/python-requests) and [requests-cache](https://requests-cache.readthedocs.io/).
- Frontend: [React](https://react.dev/), [Vite](https://vite.dev/), [MapLibre GL JS](https://maplibre.org/) and the [Inter](https://rsms.me/inter/) typeface (SIL Open Font Licence).
