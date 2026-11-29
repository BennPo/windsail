import pytest

from simulation.coastline import inside_uk
from simulation.race import ROUND_RADIUS_NM
from api_helpers import SEA_MARK, SEA_START, T0, course, new_race


# --- reference data ---------------------------------------------------------------------------

def test_the_api_root_says_what_it_is_and_points_to_the_docs_and_the_frontend(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "WindSail API"
    assert body["docs"] == "/docs"
    assert "npm run dev" in body["hint"]


def test_boats_lists_every_polar_file_with_a_name_and_image(client):
    boats = client.get("/api/boats").json()
    almyra = next(b for b in boats if b["id"] == "ALMYRA-EVASION-28")
    assert almyra["name"] == "Almyra Evasion 28"
    assert almyra["image"] == "/boats/almyra-evasion-28.jpg"


def test_the_overview_land_is_served_as_geojson(data, tmp_path):
    from fastapi.testclient import TestClient
    from main import create_app

    overview = tmp_path / "overview_land.geojson"
    overview.write_text('{"type":"MultiPolygon","coordinates":[]}')
    with TestClient(create_app(wind_loader=data.wind_loader, coastline_loader=data.coastline_loader,
                               tile_loader=data.tile_loader, overview_land=overview)) as client:
        response = client.get("/api/overview-land")
        assert response.status_code == 200 and response.json()["type"] == "MultiPolygon"
        overview.unlink()
        assert client.get("/api/overview-land").status_code == 503      # not built yet: says how to build it


def test_a_coastline_tile_is_served_as_geojson(client):
    tile = client.get("/api/coastline/tile/50/-3").json()
    assert tile["type"] == "FeatureCollection"
    assert [f["geometry"]["type"] for f in tile["features"]] == ["Polygon"]    # the island's north-east quarter
    assert client.get("/api/coastline/tile/55/-9").json() == {"type": "FeatureCollection", "features": []}   # open sea


def test_tile_coordinates_must_be_real_tiles(client):
    assert client.get("/api/coastline/tile/95/-3").status_code == 422
    assert client.get("/api/coastline/tile/50/200").status_code == 422


def test_outside_the_uk_there_is_no_land_to_serve(client):
    assert client.get("/api/coastline/tile/20/-3").json() == {"type": "FeatureCollection", "features": []}


def test_check_points_says_which_points_are_on_land(client):
    body = {"points": [{"lat": 50.0, "lon": -3.0}, {"lat": 50.05, "lon": -3.0},
                       {"lat": 50.005, "lon": -3.005}, {"lat": 50.005, "lon": -2.995}]}
    answer = client.post("/api/check-points", json=body).json()
    assert [p["on_land"] for p in answer["points"]] == [True, False, True, True]   # last two straddle a tile edge


def test_check_points_refuses_points_outside_the_uk(client):
    response = client.post("/api/check-points", json={"points": [{"lat": 50.05, "lon": -3.0}, {"lat": 40.0, "lon": -3.0}]})
    assert response.status_code == 422 and "supported area" in response.text


def test_check_points_rejects_impossible_coordinates(client):
    assert client.post("/api/check-points", json={"points": [{"lat": 95, "lon": 0}]}).status_code == 422


# --- creating a race --------------------------------------------------------------------------

def test_creating_a_race_returns_its_id_area_and_course(client, data):
    race = new_race(client)
    assert race["race_id"]
    south, west, north, east = race["bbox"]
    assert (south, west, north, east) == pytest.approx((49.9, -3.1, 50.2, -2.8))   # the course plus 0.1 deg, snapped out to 0.1 deg
    assert race["course"] == {"start": {"lat": 50.05, "lon": -3.0}, "marks": [{"lat": 50.05, "lon": -2.995}]}
    assert race["boat_id"] == "ALMYRA-EVASION-28" and race["opponent"] is False
    assert race["round_radius_nm"] == ROUND_RADIUS_NM                                   # so the map can draw the zone
    assert data.wind_requests[0][1] == 48 and data.wind_requests[0][0] == pytest.approx(tuple(race["bbox"]))


def test_nearby_courses_share_one_area_so_one_cached_forecast_serves_them_all(client, data):
    first = new_race(client)
    nudged = new_race(client, start=(50.0512, -2.9969), marks=((50.0498, -2.9962),))   # a few hundred metres away, same 0.1 deg cell
    assert first["bbox"] == nudged["bbox"]
    assert data.wind_requests[0][0] == data.wind_requests[1][0]                       # the identical request, so one cache entry
    assert all(round(v, 1) == v for v in first["bbox"])                               # tidy numbers, no float noise


@pytest.mark.parametrize("start, mark", [
    ((49.05, -5.0), (49.1, -5.0)),          # by the south edge
    ((60.95, -1.0), (60.9, -1.0)),          # by the north edge
    ((55.0, 2.45), (55.05, 2.45)),          # by the east edge
    ((53.0, -10.95), (53.05, -10.95)),      # by the west edge
])
def test_a_course_by_the_edge_of_the_uk_area_gets_a_race_area_inside_it(client, data, start, mark):
    race = new_race(client, start=start, marks=(mark,))     # Coastline.for_region refuses an area outside UK_BBOX
    south, west, north, east = race["bbox"]
    assert inside_uk(south, west) and inside_uk(north, east)
    assert data.wind_requests[-1][0] == pytest.approx(tuple(race["bbox"]))


def test_a_race_starts_at_the_current_forecast_hour_inside_the_data(client, data):
    race = new_race(client)
    assert race["start_epoch"] == data.now                                # now, within the forecast
    data.now = T0 - 10 * 3600                                             # a clock before the forecast
    assert new_race(client)["start_epoch"] == T0
    data.now = T0 + 100 * 3600                                            # a clock after the forecast: leave 6 hours
    assert new_race(client)["start_epoch"] == T0 + 47 * 3600 - 6 * 3600


@pytest.mark.parametrize("body, status, message", [
    ({"start": {"lat": 50.0, "lon": -3.0}}, 422, "on land"),                          # start on the island
    ({"marks": [{"lat": 50.0, "lon": -3.0}]}, 422, "Finish"),                         # the finish on the island
    ({"marks": []}, 422, None),                                                       # no marks (schema)
    ({"boat_id": "NOT-A-BOAT"}, 404, "boat"),
    ({"start": {"lat": 95, "lon": 0}}, 422, None),
    ({"marks": [{"lat": 50.05, "lon": -3.0}]}, 422, "same point"),                    # mark on the start
    ({"marks": [{"lat": 52.0, "lon": -3.0}]}, 422, "too large"),                      # 2 degrees apart
    ({"marks": [{"lat": 50.05, "lon": -2.9995}]}, 422, "too short"),                  # 0.02 nm from the start
    ({"start": {"lat": 40.0, "lon": -3.0}, "marks": [{"lat": 40.05, "lon": -3.0}]}, 422, "supported area"),   # Spain
    ({"marks": [{"lat": 50.05, "lon": 3.0}]}, 422, "supported area"),                  # east of the box (and too large)
])
def test_bad_courses_are_rejected_with_a_message(client, body, status, message):
    payload = course()
    payload.update(body)
    response = client.post("/api/races", json=payload)
    assert response.status_code == status
    if message:
        assert message in response.text


def test_missing_wind_data_is_a_503_with_a_clear_message(client, data):
    def offline(bbox, hours):
        raise ConnectionError("network unreachable")

    data.wind_loader = offline
    client.app.state.wind_loader = offline
    response = client.post("/api/races", json=course())
    assert response.status_code == 503 and "wind" in response.text.lower()


def test_missing_coastline_data_is_a_503_with_a_clear_message(client):
    def missing(bbox):
        raise FileNotFoundError("UK land data not built")

    client.app.state.coastline_loader = missing
    response = client.post("/api/races", json=course())
    assert response.status_code == 503 and "coastline" in response.text.lower()


# --- a race's own data -------------------------------------------------------------------------

def test_the_race_coastline_is_a_geojson_feature_collection_covering_its_area(client):
    race = new_race(client)
    land = client.get(f"/api/races/{race['race_id']}/coastline").json()
    assert land["type"] == "FeatureCollection"
    assert [f["geometry"]["type"] for f in land["features"]] == ["Polygon"]


def test_the_wind_grid_covers_the_race_area_north_row_first(client, data):
    race = new_race(client)
    grid = client.get(f"/api/races/{race['race_id']}/wind").json()
    assert grid["bbox"] == pytest.approx(race["bbox"])
    assert (grid["nx"], grid["ny"]) == (48, 48)
    assert len(grid["u"]) == len(grid["v"]) == len(grid["speed"]) == 48 * 48
    assert set(grid["speed"]) == {10.0}                                         # uniform 10 kn
    assert grid["max_speed"] == 10.0
    assert set(grid["u"]) == {0.0} and set(grid["v"]) == {-10.0}                # a northerly blows toward the south
    assert grid["epoch"] == race["start_epoch"]


def test_the_wind_grid_can_be_asked_for_another_time_and_clamps_to_the_data(client):
    race = new_race(client)
    later = client.get(f"/api/races/{race['race_id']}/wind", params={"epoch": race["start_epoch"] + 3600}).json()
    assert later["epoch"] == race["start_epoch"] + 3600
    clamped = client.get(f"/api/races/{race['race_id']}/wind", params={"epoch": T0 + 1000 * 3600}).json()
    assert clamped["epoch"] == T0 + 47 * 3600                                    # the last forecast hour


def test_unknown_races_are_404(client):
    for path in ("coastline", "wind", "results"):
        assert client.get(f"/api/races/nope/{path}").status_code == 404
    assert client.post("/api/races/nope/restart").status_code == 404


def test_results_of_a_new_race_show_nobody_finished(client):
    race = new_race(client, opponent=True)
    results = client.get(f"/api/races/{race['race_id']}/results").json()
    assert results["winner"] is None
    assert set(results["boats"]) == {"player", "computer"}
    assert results["boats"]["player"]["status"] == "sailing"
