import numpy as np
import pytest
from openmeteo_sdk.Variable import Variable

from simulation import wind
from simulation.controls import wrap_angle
from simulation.wind import WindField, constant_wind, get_wind_data, load_wind_field

BBOX = (49.9, -3.1, 50.1, -2.9)  # south, west, north, east
T0, HOUR = 1000, 3600


def field(points, speed, direction, gust=None, hours=3):
    """WindField with a constant wind per point. points = [(lat, lon), ...]; speed/direction/gust per point."""
    lats, lons = zip(*points)
    per_point = lambda values: [[v] * hours for v in values]
    return WindField(lats, lons, T0, HOUR, per_point(speed), per_point(direction),
                     per_point(gust if gust is not None else speed), BBOX)


def angle_error(a, b):
    return abs(wrap_angle(a - b))


# --- WindField: reading winds -----------------------------------------------------------------

@pytest.mark.parametrize("direction", [0, 45, 90, 180, 270, 315])
def test_uniform_wind_is_returned_unchanged_anywhere_in_the_box(direction):
    f = field([(50.0, -3.0)], [12.0], [direction])
    for lat, lon in [(50.0, -3.0), (49.95, -3.09), (50.1, -2.9)]:
        wind_from, knots, gust = f.at(T0, lat, lon)
        assert angle_error(wind_from, direction) < 1e-6
        assert knots == pytest.approx(12.0)
        assert gust == pytest.approx(12.0)


def test_gust_is_reported_separately_from_the_mean_wind():
    f = field([(50.0, -3.0)], [10.0], [90], gust=[16.0])
    assert f.at(T0, 50.0, -3.0)[1:] == pytest.approx((10.0, 16.0))


def test_wind_is_interpolated_as_vectors_not_as_directions():
    # North wind and east wind of 10 kn, equidistant: the average vector is 7.07 kn from the north-east.
    f = field([(50.0, -3.1), (50.0, -2.9)], [10.0, 10.0], [0, 90])
    wind_from, knots, _ = f.at(T0, 50.0, -3.0)
    assert angle_error(wind_from, 45) < 1e-6
    assert knots == pytest.approx(10 / 2 ** 0.5)   # vectors (0,-10) and (-10,0) average to (-5,-5): 7.07 kn


def test_opposite_winds_cancel_to_calm_midway():
    f = field([(50.0, -3.1), (50.0, -2.9)], [10.0, 10.0], [0, 180])
    assert f.at(T0, 50.0, -3.0)[1] == pytest.approx(0.0, abs=1e-9)


def test_directions_359_and_1_average_to_north_not_south():
    f = field([(50.0, -3.1), (50.0, -2.9)], [10.0, 10.0], [359, 1])
    wind_from, knots, _ = f.at(T0, 50.0, -3.0)
    assert angle_error(wind_from, 0) < 1e-6
    assert knots == pytest.approx(10.0, abs=0.01)


def test_wind_varies_smoothly_across_the_box():
    f = field([(50.0, -3.1), (50.0, -2.9)], [8.0, 16.0], [0, 0])
    west, middle, east = (f.at(T0, 50.0, lon)[1] for lon in (-3.1, -3.0, -2.9))
    assert west == pytest.approx(8.0, abs=1e-3)
    assert middle == pytest.approx(12.0)
    assert east == pytest.approx(16.0, abs=1e-3)
    assert west < f.at(T0, 50.0, -3.05)[1] < middle


def test_a_northerly_wind_blows_toward_the_south():
    f = field([(50.0, -3.0)], [10.0], [0])
    assert f.v[0, 0] == pytest.approx(-10.0) and f.u[0, 0] == pytest.approx(0.0, abs=1e-12)
    f = field([(50.0, -3.0)], [10.0], [270])   # westerly blows toward the east
    assert f.u[0, 0] == pytest.approx(10.0) and f.v[0, 0] == pytest.approx(0.0, abs=1e-12)


# --- WindField: time --------------------------------------------------------------------------

def test_wind_is_interpolated_between_hourly_samples():
    f = WindField([50.0], [-3.0], T0, HOUR, [[8.0, 16.0, 16.0]], [[0, 0, 0]], [[8.0, 16.0, 16.0]], BBOX)
    assert f.at(T0, 50.0, -3.0)[1] == pytest.approx(8.0)
    assert f.at(T0 + HOUR // 2, 50.0, -3.0)[1] == pytest.approx(12.0)
    assert f.at(T0 + HOUR, 50.0, -3.0)[1] == pytest.approx(16.0)
    assert f.at(T0 + HOUR // 4, 50.0, -3.0)[1] == pytest.approx(10.0)


def test_the_first_and_last_sample_times_are_valid():
    f = field([(50.0, -3.0)], [10.0], [0])
    f.at(T0, 50.0, -3.0)
    f.at(T0 + 2 * HOUR, 50.0, -3.0)   # three hourly samples: the last is two hours after the first


@pytest.mark.parametrize("epoch", [T0 - 1, T0 + 2 * HOUR + 1])
def test_times_outside_the_data_raise(epoch):
    with pytest.raises(ValueError, match="Time"):
        field([(50.0, -3.0)], [10.0], [0]).at(epoch, 50.0, -3.0)


@pytest.mark.parametrize("lat, lon", [(50.2, -3.0), (49.8, -3.0), (50.0, -3.2), (50.0, -2.8)])
def test_positions_outside_the_box_raise(lat, lon):
    with pytest.raises(ValueError, match="outside the wind data area"):
        field([(50.0, -3.0)], [10.0], [0]).at(T0, lat, lon)


def test_positions_on_the_box_edge_are_inside():
    f = field([(50.0, -3.0)], [10.0], [0])
    for lat, lon in [(49.9, -3.1), (50.1, -2.9), (49.9, -2.9), (50.1, -3.1)]:
        f.at(T0, lat, lon)


# --- constant_wind ----------------------------------------------------------------------------

def test_constant_wind_ignores_time_and_place():
    provider = constant_wind(225, 14)
    assert provider(0, 0, 0) == (225, 14, 14)
    assert provider(1e9, 89, 179) == (225, 14, 14)


# --- Parsing Open-Meteo responses (fakes, no network) -----------------------------------------

class FakeVariable:
    def __init__(self, variable, values, altitude=10):
        self._variable, self._values, self._altitude = variable, np.array(values, dtype=float), altitude

    def Variable(self): return self._variable
    def Altitude(self): return self._altitude
    def ValuesAsNumpy(self): return self._values


class FakeHourly:
    def __init__(self, variables, time=T0, interval=HOUR):
        self._variables, self._time, self._interval = variables, time, interval

    def Time(self): return self._time
    def Interval(self): return self._interval
    def VariablesLength(self): return len(self._variables)
    def Variables(self, i): return self._variables[i]


class FakeResponse:
    def __init__(self, lat, lon, speed, direction, gust, include=("gust", "direction", "speed")):
        table = {"gust": FakeVariable(Variable.wind_gusts, gust), "direction": FakeVariable(Variable.wind_direction, direction),
                 "speed": FakeVariable(Variable.wind_speed, speed)}
        self._lat, self._lon, self._hourly = lat, lon, FakeHourly([table[k] for k in include])

    def Latitude(self): return self._lat
    def Longitude(self): return self._lon
    def Hourly(self): return self._hourly


def test_from_responses_maps_each_variable_regardless_of_their_order():
    responses = [FakeResponse(50.0, -3.0, speed=[10, 20], direction=[90, 90], gust=[15, 25])]   # API order: gusts, direction, speed
    f = WindField.from_responses(responses, BBOX)
    wind_from, knots, gust = f.at(T0, 50.0, -3.0)
    assert (round(wind_from), knots, gust) == (90, pytest.approx(10.0), pytest.approx(15.0))
    assert f.at(T0 + HOUR, 50.0, -3.0)[1:] == pytest.approx((20.0, 25.0))
    assert (f.t0, f.interval) == (T0, HOUR)


def test_from_responses_combines_all_grid_points():
    responses = [FakeResponse(50.0, -3.1, [8, 8], [0, 0], [8, 8]), FakeResponse(50.0, -2.9, [16, 16], [0, 0], [16, 16])]
    f = WindField.from_responses(responses, BBOX)
    assert f.at(T0, 50.0, -3.0)[1] == pytest.approx(12.0)


def test_from_responses_ignores_variables_at_other_heights():
    response = FakeResponse(50.0, -3.0, [10, 10], [0, 0], [10, 10])
    response.Hourly()._variables.append(FakeVariable(Variable.wind_speed, [99, 99], altitude=100))
    assert WindField.from_responses([response], BBOX).at(T0, 50.0, -3.0)[1] == pytest.approx(10.0)


def test_from_responses_rejects_a_response_missing_a_variable():
    incomplete = FakeResponse(50.0, -3.0, [10, 10], [0, 0], [10, 10], include=("direction", "speed"))
    with pytest.raises(ValueError, match="missing"):
        WindField.from_responses([incomplete], BBOX)


def test_get_wind_data_asks_for_knots_and_the_whole_box(monkeypatch):
    seen = {}

    class FakeClient:
        def weather_api(self, url, params):
            seen["url"], seen["params"] = url, params
            return ["responses"]

    monkeypatch.setattr(wind, "openmeteo", FakeClient())
    assert get_wind_data((49.9, -3.1, 50.1, -2.9), hours=12) == ["responses"]
    params = seen["params"]
    assert params["wind_speed_unit"] == "kn"
    assert params["forecast_hours"] == 12
    assert params["models"] == "ecmwf_ifs"
    assert sorted(params["hourly"]) == ["wind_direction_10m", "wind_gusts_10m", "wind_speed_10m"]
    assert [float(v) for v in params["bounding_box"].split(",")] == pytest.approx([49.9, -3.1, 50.1, -2.9])
    assert (params["latitude"], params["longitude"]) == (50.0, -3.0)                  # the box centre, without float noise
    assert params["bounding_box"] == "49.9,-3.1,50.1,-2.9"                            # stable text, so the cache key is stable


def test_load_wind_field_builds_a_field_covering_the_requested_box(monkeypatch):
    requested = {}

    def fake_get(bbox, hours):
        requested.update(bbox=bbox, hours=hours)
        return [FakeResponse(50.0, -3.0, [10, 10], [0, 0], [12, 12])]

    monkeypatch.setattr(wind, "get_wind_data", fake_get)
    f = load_wind_field((49.9, -3.1, 50.1, -2.9), hours=36)
    assert requested == {"bbox": (49.9, -3.1, 50.1, -2.9), "hours": 36}
    assert f.bbox == (49.9, -3.1, 50.1, -2.9)
    f.at(T0, 50.09, -3.09)
    with pytest.raises(ValueError):
        f.at(T0, 50.2, -3.0)


# --- sample: whole grids at once, for drawing the wind --------------------------------------

def test_sample_agrees_with_at_for_every_grid_point():
    f = field([(50.0, -3.1), (50.0, -2.9), (50.1, -3.0)], [8.0, 16.0, 12.0], [0, 90, 200], gust=[10.0, 20.0, 15.0])
    lats, lons = np.meshgrid(np.linspace(49.9, 50.1, 5), np.linspace(-3.1, -2.9, 7), indexing="ij")
    u, v, speed = f.sample(T0 + 1800, lats, lons)
    assert u.shape == v.shape == speed.shape == (5, 7)
    for i in range(5):
        for j in range(7):
            wind_from, knots, _ = f.at(T0 + 1800, lats[i, j], lons[i, j])
            assert speed[i, j] == pytest.approx(knots)
            assert np.hypot(u[i, j], v[i, j]) == pytest.approx(knots)
            assert angle_error(np.degrees(np.arctan2(-u[i, j], -v[i, j])), wind_from) < 1e-6 or knots < 1e-9


def test_sample_returns_vectors_pointing_where_the_air_goes():
    f = field([(50.0, -3.0)], [10.0], [0])                        # a northerly blows toward the south
    u, v, speed = f.sample(T0, np.array([[50.0]]), np.array([[-3.0]]))
    assert (u[0, 0], v[0, 0], speed[0, 0]) == pytest.approx((0.0, -10.0, 10.0), abs=1e-9)


def test_sample_rejects_times_and_points_outside_the_data():
    f = field([(50.0, -3.0)], [10.0], [0])
    inside = (np.array([[50.0]]), np.array([[-3.0]]))
    with pytest.raises(ValueError, match="Time"):
        f.sample(T0 - 1, *inside)
    with pytest.raises(ValueError, match="outside the wind data area"):
        f.sample(T0, np.array([[50.0, 50.5]]), np.array([[-3.0, -3.0]]))
