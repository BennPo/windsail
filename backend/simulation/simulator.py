# Single-leg race runner: a thin wrapper over race.Race for scripts and tests

from .coastline import Coastline
from .race import ROUND_RADIUS_NM, Race, polar_for  # noqa: F401  (polar_for is re-exported for callers of this module)
from .wind import load_wind_field


def run_race(start, finish, wind, boat_type="ALMYRA-EVASION-28", start_epoch=0.0,
             player_heading=None, max_seconds=6 * 3600, finish_radius_nm=ROUND_RADIUS_NM, coastline=None):
    """Sail the autopilot boat from start to finish, optionally against a fixed-heading player boat.

    The player boat is only included when player_heading is given. The computer boat is always included.

    wind(epoch, lat, lon) -> (wind_from, wind_kn, gust_kn) is a WindField.at or wind.constant_wind(...).
    Each boat feels the wind at its own position; both use the same wind data, polar and one-second step.
    A boat that leaves the wind data's area or time range is stopped and its reason reported in "stopped".
    Returns each boat's track (every second), finish time in race seconds (None if unfinished), the number of
    tacks the computer boat made, and any stops.

    With a coastline (coastline.Coastline), boats cannot cross land, the autopilot steers round it, and the
    result adds "groundings" per boat and "autopilot_stuck_s" (seconds with no heading clear of land).
    A start or finish on land, or identical start and finish, raises ValueError.
    """
    race = Race(start, [finish], wind, boat_type, start_epoch, coastline, opponent=True,
                round_radius_nm=finish_radius_nm, track_every=1, player=player_heading is not None)
    if player_heading is not None:
        race.set_player_heading(player_heading)
    race.advance(max_seconds)
    results = race.results()
    return {"tracks": {name: [tuple(p) for p in race.track_since(name, 0)] for name in results},
            "finish_time": {name: r["elapsed_s"] if r["status"] == "finished" else None for name, r in results.items()},
            "tacks": results["computer"]["tacks"],
            "stopped": {name: r["reason"] for name, r in results.items() if r["status"] == "out_of_area"},
            "groundings": {name: r["groundings"] for name, r in results.items()},
            "autopilot_stuck_s": results["computer"]["stuck_s"]}


if __name__ == "__main__":
    start = (50.44, -3.52)   # Tor Bay, Devon
    finish = (50.35, -3.45)  # south of Berry Head: the direct line crosses the headland
    margin = 0.2                                      # box wide enough to keep the whole race inside
    field = load_wind_field((min(start[0], finish[0]) - margin, min(start[1], finish[1]) - margin,
                             max(start[0], finish[0]) + margin, max(start[1], finish[1]) + margin))
    coastline = Coastline.for_region(field.bbox)     # same box as the wind; cropped once, then cached
    print("wind at start / finish:", field.at(field.t0, *start), field.at(field.t0, *finish))
    result = run_race(start, finish, field.at, start_epoch=field.t0, coastline=coastline)
    print(result["finish_time"], "tacks:", result["tacks"], "stopped:", result["stopped"],
          "groundings:", result["groundings"], "stuck s:", result["autopilot_stuck_s"])
