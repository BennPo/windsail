"""WindSail API. Run from the backend folder:  uvicorn main:app --reload   (one worker: sessions live in memory)."""
import math
import time
from pathlib import Path

import numpy as np
import shapely
from fastapi import FastAPI, HTTPException, Path as PathParam, Query, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

from schemas import CheckPointsRequest, CourseRequest
from sessions import SessionStore
from simulation.coastline import Coastline, UK_BBOX, inside_uk, land_tile
from simulation.race import Race
from simulation.wind import load_wind_field

BOAT_POLARS = Path(__file__).parent / "simulation" / "boat_polars"
OVERVIEW_LAND = Path(__file__).resolve().parents[1] / "data" / "shoreline" / "overview_land.geojson"
MAX_COURSE_DEG = 1.5      # largest north-south or east-west spread of a course (about 90 nautical miles)
AREA_MARGIN_DEG = 0.1     # the race area extends this far beyond the course
AREA_SNAP_DEG = 0.1       # ...and is rounded outward to this grid, so nearby courses share one cached forecast
FORECAST_HOURS = 48
MIN_FORECAST_LEFT_S = 6 * 3600   # a race should start with at least this much forecast ahead of it
GRID_SIZE = 48            # the wind grid sent for drawing is GRID_SIZE x GRID_SIZE


def _snap_out(bbox, step=AREA_SNAP_DEG):
    """Round a (south, west, north, east) box outward to a grid, with tidy numbers (no float noise in cache keys)."""
    south, west, north, east = bbox
    down = lambda v: round(math.floor(v / step + 1e-9) * step, 4)
    up = lambda v: round(math.ceil(v / step - 1e-9) * step, 4)
    return (down(south), down(west), up(north), up(east))


def _feature_collection(land):
    """Land as a GeoJSON FeatureCollection: empty for open sea (an empty polygon is not safe for map libraries)."""
    feature = '{"type":"Feature","properties":{},"geometry":' + shapely.to_geojson(land) + "}"
    return '{"type":"FeatureCollection","features":[' + ("" if land.is_empty else feature) + "]}"


def _require_inside_uk(points):
    if not all(inside_uk(lat, lon) for lat, lon in points):
        raise HTTPException(422, "Outside the supported area: WindSail covers the UK, Ireland and the Channel "
                                 f"(latitude {UK_BBOX[0]} to {UK_BBOX[2]}, longitude {UK_BBOX[1]} to {UK_BBOX[3]})")


def create_app(wind_loader=load_wind_field, coastline_loader=Coastline.for_region, tile_loader=land_tile,
               now=time.time, tick=0.1, overview_land=OVERVIEW_LAND):
    """Build the app. The loaders and the clock are parameters so tests can run without the network."""
    app = FastAPI(title="WindSail")
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])
    app.state.wind_loader, app.state.coastline_loader, app.state.tile_loader = wind_loader, coastline_loader, tile_loader
    app.state.now, app.state.tick, app.state.overview_land = now, tick, overview_land
    app.state.sessions, app.state.prepared_tiles = SessionStore(), {}

    def session_or_404(request: Request, race_id: str):
        session = request.app.state.sessions.get(race_id)
        if session is None:
            raise HTTPException(404, f"No race '{race_id}' (the server may have restarted)")
        return session

    # --- reference data ---------------------------------------------------------------------

    @app.get("/")
    def root():
        return {"name": "WindSail API", "docs": "/docs",
                "hint": "This is the API. The app is the frontend: run `npm run dev` in `frontend/`."}

    @app.get("/api/boats")
    def boats():
        return [{"id": f.stem, "name": f.stem.replace("-", " ").title(), "image": f"/boats/{f.stem.lower()}.jpg"}
                for f in sorted(BOAT_POLARS.glob("*.csv"))]

    @app.get("/api/overview-land")
    def overview_land_layer(request: Request):
        path = request.app.state.overview_land
        if not Path(path).exists():
            raise HTTPException(503, "Overview land layer missing: run scripts/build_overview_land.py")
        return FileResponse(path, media_type="application/geo+json")

    @app.get("/api/coastline/tile/{lat}/{lon}")
    def coastline_tile(request: Request, lat: int = PathParam(ge=-90, le=89), lon: int = PathParam(ge=-180, le=179)):
        if not inside_uk(lat, lon):
            return Response(_feature_collection(shapely.Polygon()), media_type="application/geo+json")   # no land data outside the UK
        try:
            land = request.app.state.tile_loader(lat, lon)
        except FileNotFoundError as error:
            raise HTTPException(503, f"Coastline data unavailable: {error}")
        return Response(_feature_collection(land), media_type="application/geo+json")

    @app.post("/api/check-points")
    def check_points(body: CheckPointsRequest, request: Request):
        cache, answers = request.app.state.prepared_tiles, []
        _require_inside_uk([(p.lat, p.lon) for p in body.points])
        for point in body.points:
            key = (int(np.floor(point.lat)), int(np.floor(point.lon)))
            if key not in cache:
                try:
                    land = request.app.state.tile_loader(*key)
                except FileNotFoundError as error:
                    raise HTTPException(503, f"Coastline data unavailable: {error}")
                shapely.prepare(land)
                cache[key] = land
            answers.append({"on_land": bool(cache[key].intersects(shapely.Point(point.lon, point.lat)))})
        return {"points": answers}

    # --- races ------------------------------------------------------------------------------

    @app.post("/api/races")
    def create_race(body: CourseRequest, request: Request):
        state = request.app.state
        if not (BOAT_POLARS / f"{body.boat_id}.csv").exists():
            raise HTTPException(404, f"Unknown boat '{body.boat_id}'")
        points = [(body.start.lat, body.start.lon)] + [(m.lat, m.lon) for m in body.marks]
        _require_inside_uk(points)
        lats, lons = [p[0] for p in points], [p[1] for p in points]
        if max(lats) - min(lats) > MAX_COURSE_DEG or max(lons) - min(lons) > MAX_COURSE_DEG:
            raise HTTPException(422, f"Course too large: keep the start and marks within {MAX_COURSE_DEG} degrees "
                                     f"(about {round(MAX_COURSE_DEG * 60)} nautical miles) of each other")
        south, west, north, east = _snap_out((min(lats) - AREA_MARGIN_DEG, min(lons) - AREA_MARGIN_DEG,
                                              max(lats) + AREA_MARGIN_DEG, max(lons) + AREA_MARGIN_DEG))
        # ...but never past the UK area (there is no land data beyond it, and Coastline.for_region refuses it).
        bbox = (max(south, UK_BBOX[0]), max(west, UK_BBOX[1]), min(north, UK_BBOX[2]), min(east, UK_BBOX[3]))
        try:
            wind = state.wind_loader(bbox, FORECAST_HOURS)
        except Exception as error:     # no network and nothing cached, a bad response, an API limit ...
            raise HTTPException(503, "Wind data is not available for this area. The forecast is downloaded the first "
                                     f"time you race somewhere new, so connect to the internet and try again. ({type(error).__name__})")
        try:
            coastline = state.coastline_loader(bbox)
        except (FileNotFoundError, OSError) as error:
            raise HTTPException(503, f"Coastline data unavailable: {error}")
        start_epoch = int(max(wind.t0, min(state.now(), wind.t_end - MIN_FORECAST_LEFT_S)))
        try:
            session = state.sessions.add(boat_id=body.boat_id, start=points[0], marks=points[1:],
                                         opponent=body.opponent, start_epoch=start_epoch, bbox=bbox,
                                         wind=wind, coastline=coastline)
        except ValueError as error:     # a point on land, identical points ...
            raise HTTPException(422, str(error))
        return session.description()

    @app.get("/api/races/{race_id}/coastline")
    def race_coastline(request: Request, race_id: str):
        session = session_or_404(request, race_id)
        return Response(_feature_collection(session.coastline.land), media_type="application/geo+json")

    @app.get("/api/races/{race_id}/wind")
    def race_wind(request: Request, race_id: str, epoch: float | None = Query(default=None)):
        """The wind over the race area as a GRID_SIZE x GRID_SIZE grid, northern row first, for drawing."""
        session = session_or_404(request, race_id)
        wind = session.wind
        epoch = session.start_epoch + session.race.t if epoch is None else epoch
        epoch = float(min(max(epoch, wind.t0), wind.t_end))
        south, west, north, east = session.bbox
        lats, lons = np.meshgrid(np.linspace(north, south, GRID_SIZE), np.linspace(west, east, GRID_SIZE), indexing="ij")
        u, v, speed = (np.round(a, 2).ravel().tolist() for a in wind.sample(epoch, lats, lons))
        return {"bbox": list(session.bbox), "nx": GRID_SIZE, "ny": GRID_SIZE, "epoch": epoch,
                "u": u, "v": v, "speed": speed, "max_speed": max(speed)}

    @app.get("/api/races/{race_id}/results")
    def race_results(request: Request, race_id: str):
        return session_or_404(request, race_id).result_summary()

    @app.post("/api/races/{race_id}/restart")
    def restart_race(request: Request, race_id: str):
        session = session_or_404(request, race_id)
        session.restart()
        return session.description()

    @app.websocket("/api/races/{race_id}/live")
    async def live(websocket: WebSocket, race_id: str):
        session = websocket.app.state.sessions.get(race_id)
        if session is None:
            await websocket.close(code=4404)
            return
        await websocket.accept()
        await session.drive(websocket, websocket.app.state.tick)

    return app


app = create_app()
