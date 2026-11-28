# Simulator for wind simulation

from autopilot import Autopilot
from boat import Boat, get_boat_polar
from controls import bearing_to, distance_nm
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

    wind_speed_knts = wind_speed / 1.852  # Open-Meteo returns km/h by default
    wind_gusts_knts = wind_gusts / 1.852  # km/h -> knots

    return wind_direction, wind_speed_knts, wind_gusts_knts


def run_race(start, finish, wind_from, wind_kn, boat_type="ALMYRA-EVASION-28",
             player_heading=None, dt=1.0, max_seconds=6 * 3600, finish_radius_nm=0.1):
    """Race a fixed-heading player boat (default: straight at the finish) against the autopilot.

    Both boats get the same polar and wind. Returns each boat's track, finish time (None if it
    did not finish) and the autopilot's tack count. Constant wind for now; re-fetch the polar
    with get_boat_polar when the wind changes.
    """
    polar = get_boat_polar(boat_type, wind_kn)
    if player_heading is None:
        player_heading = bearing_to(*start, *finish)
    initial = bearing_to(*start, *finish)
    boats = {"player": Boat(*start, heading=initial), "computer": Boat(*start, heading=initial)}
    pilot = Autopilot(start, finish)
    tracks = {name: [start] for name in boats}
    finished = {}

    t = 0.0
    while t < max_seconds and len(finished) < len(boats):
        for name, boat in boats.items():
            if name in finished:
                continue
            target = player_heading if name == "player" else pilot.choose_heading(boat, polar, wind_from, t)
            boat.step(polar, wind_from, target, dt)
            tracks[name].append((boat.lat, boat.lon))
            if distance_nm(boat.lat, boat.lon, *finish) <= finish_radius_nm:
                finished[name] = t
        t += dt
    return {"tracks": tracks, "finish_time": {n: finished.get(n) for n in boats}, "tacks": pilot.tack_count}


if __name__ == "__main__":
    start = (37.7749, -122.4194)
    wind_direction, wind_speed, wind_gusts = simulate_wind(*start)
    print(wind_direction, wind_speed, wind_gusts)
    finish = (start[0] + 0.1, start[1] + 0.05)  # example finish ~6 nm away
    result = run_race(start, finish, wind_direction, wind_speed)
    print(result["finish_time"], "tacks:", result["tacks"])
