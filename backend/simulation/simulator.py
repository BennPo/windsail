# Simulator for wind simulation

from wind import get_wind_data
from openmeteo_sdk.Variable import Variable
from time import time



def simulate_wind(lat, long):
    responses = get_wind_data(lat, long)
    # Process the wind data as needed for the simulation
    wind_data = responses[0]  # Assuming the first response is the relevant one
    
    hourly = wind_data.Hourly()
    if hourly is None:
        raise ValueError("Response does not contain hourly wind data")

    # Select by timestamp because a cached forecast may start in an earlier hour.
    now = int(time())
    if not hourly.Time() <= now < hourly.TimeEnd():
        raise ValueError("Current hour is outside the forecast range")
    hour_index = (now - hourly.Time()) // hourly.Interval()

    wind_direction = None
    wind_speed = None
    wind_gusts = None

    for i in range(hourly.VariablesLength()):
        variable = hourly.Variables(i)
        if variable.Variable() == Variable.wind_direction and variable.Altitude() == 10:
            wind_direction = variable.Values(hour_index)
        elif variable.Variable() == Variable.wind_speed and variable.Altitude() == 10:
            wind_speed = variable.Values(hour_index)
        elif variable.Variable() == Variable.wind_gusts and variable.Altitude() == 10:
            wind_gusts = variable.Values(hour_index)

    if wind_direction is None or wind_speed is None or wind_gusts is None:
        raise ValueError("Response does not contain all requested hourly wind variables at 10 m")

    return wind_direction[0], wind_speed[0], wind_gusts[0]

