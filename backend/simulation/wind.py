import openmeteo_requests

import pandas as pd
import requests_cache
from retry_requests import retry

# Setup the Open-Meteo API client with cache and retry on error
cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
openmeteo = openmeteo_requests.Client(session = retry_session)

def get_wind_data(lat, long):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": long,
        "hourly": ["wind_gusts_10m", "wind_direction_10m", "wind_speed_10m"],
        # Bounding boxes require a single model rather than the default best_match.
        "models": "ecmwf_ifs",
        "forecast_hours": 24,
        "bounding_box": f"{lat-0.1},{long-0.1},{lat+0.1},{long+0.1}",
    }
    responses = openmeteo.weather_api(url, params=params)
    return responses
