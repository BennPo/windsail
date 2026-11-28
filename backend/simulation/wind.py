import math
from pathlib import Path

import numpy as np
import openmeteo_requests
import requests_cache
from openmeteo_sdk.Variable import Variable
from retry_requests import retry

# Cache responses on disk with no expiry so a fetched scenario keeps working offline and stays repeatable.
# Delete the cache file in data/weather to fetch fresh forecast data.
CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "weather"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
cache_session = requests_cache.CachedSession(str(CACHE_DIR / "openmeteo_cache"), expire_after=-1)
retry_session = retry(cache_session, retries=5, backoff_factor=0.2)
openmeteo = openmeteo_requests.Client(session=retry_session)


def get_wind_data(lat, long, half_width=0.1, hours=24):
    """Fetch Open-Meteo wind for a grid of points inside a box centred on (lat, long). Speeds are in knots."""
    params = {
        "latitude": lat,
        "longitude": long,
        "hourly": ["wind_gusts_10m", "wind_direction_10m", "wind_speed_10m"],
        "wind_speed_unit": "kn",
        # Bounding boxes require a single model rather than the default best_match.
        "models": "ecmwf_ifs",
        "forecast_hours": hours,
        "bounding_box": f"{lat - half_width},{long - half_width},{lat + half_width},{long + half_width}",
    }
    return openmeteo.weather_api("https://api.open-meteo.com/v1/forecast", params=params)


class WindField:
    """Wind that varies over a box and over time.

    Winds are stored as u/v vector components (never directions, which don't interpolate across 359/1 degrees),
    interpolated linearly between hours and by inverse-distance weighting between grid points.
    at(epoch, lat, lon) returns (wind_from_degrees, wind_knots, gust_knots) and raises ValueError outside the
    data's area or time range instead of guessing.
    """

    def __init__(self, lats, lons, t0, interval, speed_kn, direction_from, gust_kn, bbox):
        self.lats, self.lons = np.asarray(lats, float), np.asarray(lons, float)
        self.t0, self.interval, self.bbox = t0, interval, bbox  # bbox = (south, west, north, east)
        theta = np.radians(np.asarray(direction_from, float))
        speed = np.asarray(speed_kn, float)  # arrays are shape (points, hours)
        self.u, self.v = -speed * np.sin(theta), -speed * np.cos(theta)  # where the air is going (east, north)
        self.gust = np.asarray(gust_kn, float)
        self.t_end = t0 + (self.u.shape[1] - 1) * interval  # time of the last sample

    @classmethod
    def from_responses(cls, responses, bbox):
        lats, lons, series = [], [], {Variable.wind_speed: [], Variable.wind_direction: [], Variable.wind_gusts: []}
        for r in responses:
            hourly = r.Hourly()
            lats.append(r.Latitude())
            lons.append(r.Longitude())
            for i in range(hourly.VariablesLength()):
                var = hourly.Variables(i)
                if var.Altitude() == 10 and var.Variable() in series:
                    series[var.Variable()].append(var.ValuesAsNumpy())
        if any(len(s) != len(responses) for s in series.values()):
            raise ValueError("Response is missing a 10 m wind variable for at least one grid point")
        hourly = responses[0].Hourly()
        return cls(lats, lons, hourly.Time(), hourly.Interval(), series[Variable.wind_speed],
                   series[Variable.wind_direction], series[Variable.wind_gusts], bbox)

    def at(self, epoch, lat, lon):
        south, west, north, east = self.bbox
        if not (south <= lat <= north and west <= lon <= east):
            raise ValueError(f"Position ({lat:.3f}, {lon:.3f}) is outside the wind data area")
        if not self.t0 <= epoch <= self.t_end:
            raise ValueError("Time is outside the wind data range")
        steps = (epoch - self.t0) / self.interval
        i = min(int(steps), self.u.shape[1] - 2)
        frac = steps - i
        u, v, gust = ((a[:, i] * (1 - frac) + a[:, i + 1] * frac) for a in (self.u, self.v, self.gust))

        dx, dy = (self.lons - lon) * math.cos(math.radians(lat)), self.lats - lat
        weights = 1 / (dx * dx + dy * dy + 1e-12)
        weights /= weights.sum()
        u, v, gust = weights @ u, weights @ v, weights @ gust
        return float(np.degrees(np.arctan2(-u, -v)) % 360), float(np.hypot(u, v)), float(gust)


def load_wind_field(lat, long, half_width=0.1, hours=24):
    """Fetch (or load from cache) a wind field covering the box centred on (lat, long)."""
    bbox = (lat - half_width, long - half_width, lat + half_width, long + half_width)
    return WindField.from_responses(get_wind_data(lat, long, half_width, hours), bbox)


def constant_wind(wind_from, wind_kn):
    """A wind provider with the same signature as WindField.at, for tests and fixed scenarios."""
    return lambda epoch, lat, lon: (wind_from, wind_kn, wind_kn)
