# Race simulator: runs boats through a wind field that varies over space and time

from functools import lru_cache

from autopilot import Autopilot
from boat import Boat, get_boat_polar
from controls import bearing_to, distance_nm
from wind import load_wind_field


@lru_cache(maxsize=None)
def _polar(boat_type, wind_quarter_kn):
    return get_boat_polar(boat_type, wind_quarter_kn / 4)


def polar_for(boat_type, wind_kn):
    """Polar at a wind speed, rounded to 0.25 kn so the table isn't rebuilt on every tick."""
    return _polar(boat_type, round(wind_kn * 4))


def run_race(start, finish, wind, boat_type="ALMYRA-EVASION-28", start_epoch=0.0,
             player_heading=None, dt=1.0, max_seconds=6 * 3600, finish_radius_nm=0.1, coastline=None):
    """Sail the autopilot boat to the finish, optionally against a fixed-heading player boat.

    The player boat is only included when player_heading is given. The computer boat is always included.

    wind(epoch, lat, lon) -> (wind_from, wind_kn, gust_kn) is a WindField.at or wind.constant_wind(...).
    Each boat feels the wind at its own position; both use the same wind data, polar and timestep.
    A boat that leaves the wind data's area or time range is stopped and its reason reported in "stopped".
    Returns each boat's track, finish time (None if unfinished), the autopilot's tack count, and any stops.

    With a coastline (coastline.Coastline), boats cannot cross land, the autopilot steers round it, and the
    result adds "groundings" per boat and "autopilot_stuck_s" (seconds with no heading clear of land).
    A start or finish on land raises ValueError.
    """
    if coastline is not None:
        for label, point in (("Start", start), ("Finish", finish)):
            if coastline.is_land(*point):
                raise ValueError(f"{label} {point} is on land")
    initial = bearing_to(*start, *finish)
    boats = {"computer": Boat(*start, heading=initial)}
    if player_heading is not None:  # a player boat exists only when a heading is supplied
        boats["player"] = Boat(*start, heading=initial)
    pilot = Autopilot(start, finish)
    tracks = {name: [start] for name in boats}
    finished, stopped = {}, {}
    stuck_s = 0.0

    t = 0.0
    while t < max_seconds and len(finished) + len(stopped) < len(boats):
        for name, boat in boats.items():
            if name in finished or name in stopped:
                continue
            try:
                wind_from, wind_kn, _ = wind(start_epoch + t, boat.lat, boat.lon)
            except ValueError as e:
                stopped[name] = str(e)
                continue
            polar = polar_for(boat_type, wind_kn)
            if name == "player":
                target = player_heading
            else:
                target = pilot.choose_heading(boat, polar, wind_from, t, coastline)
                stuck_s += dt * pilot.stuck
            boat.step(polar, wind_from, target, dt, coastline)
            tracks[name].append((boat.lat, boat.lon))
            if distance_nm(boat.lat, boat.lon, *finish) <= finish_radius_nm:
                finished[name] = t
        t += dt
    return {"tracks": tracks, "finish_time": {n: finished.get(n) for n in boats},
            "tacks": pilot.tack_count, "stopped": stopped,
            "groundings": {n: b.groundings for n, b in boats.items()}, "autopilot_stuck_s": stuck_s}


if __name__ == "__main__":
    from coastline import Coastline

    start = (50.44, -3.52)   # Tor Bay, Devon
    finish = (50.35, -3.45)  # south of Berry Head: the direct line crosses the headland
    centre = ((start[0] + finish[0]) / 2, (start[1] + finish[1]) / 2)
    field = load_wind_field(*centre, half_width=0.2)  # box wide enough to keep the whole race inside
    coastline = Coastline.for_region(field.bbox)     # same box as the wind; cropped once, then cached
    print("wind at start / finish:", field.at(field.t0, *start), field.at(field.t0, *finish))
    result = run_race(start, finish, field.at, start_epoch=field.t0, coastline=coastline)
    print(result["finish_time"], "tacks:", result["tacks"], "stopped:", result["stopped"],
          "groundings:", result["groundings"], "stuck s:", result["autopilot_stuck_s"])
