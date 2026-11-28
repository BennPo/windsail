import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from controls import get_twa, turn_heading, update_position


@lru_cache(maxsize=None)
def _load_polar_table(boat_type):
    return pd.read_csv(Path(__file__).with_name("boat_polars") / f"{boat_type}.csv", sep=";", index_col=0)


def get_boat_polar(boat_type, wind_speed):
    df = _load_polar_table(boat_type)
    tws = df.columns.astype(float)
    at_ws = lambda col: np.interp(wind_speed, tws, col)  # lerp between neighbouring wind speed columns
    one = (df != 0).sum(axis=1) == 1                     # beat/run rows: one non-zero speed per column
    beat, run, full = df[one & (df.index < 90)], df[one & (df.index > 90)], df[(df != 0).all(axis=1)]
    beat_angle, run_angle = at_ws(beat.idxmax()), at_ws(run.idxmax())
    speeds = pd.Series({**{a: at_ws(r) for a, r in full.iterrows()},
                        beat_angle: at_ws(beat.max()), run_angle: at_ws(run.max())}).sort_index()
    return {"beat_angle": beat_angle, "run_angle": run_angle, "polar": speeds}  # polar: TWA -> boat speed


def polar_speed(polar, twa):
    """Boat speed (knots) at a true wind angle (scalar or array). Zero inside the no-sail zone."""
    speed = np.interp(twa, polar["polar"].index, polar["polar"].values)
    return np.where(np.asarray(twa) < polar["beat_angle"], 0.0, speed)


class Boat:
    """Boat state. Steered only through a target heading, so a human or an autopilot can drive it."""

    def __init__(self, lat, lon, heading=0.0, turn_rate=6.0, tau=40.0):
        self.lat, self.lon = lat, lon
        self.heading = heading % 360
        self.turn_rate = turn_rate  # deg/s
        self.tau = tau              # speed response time in seconds (illustrative tuning value, not measured)
        self.speed = 0.0            # knots

    def step(self, polar, wind_from, target_heading, dt):
        self.heading = turn_heading(self.heading, target_heading, self.turn_rate, dt)
        target_speed = float(polar_speed(polar, get_twa(self.heading, wind_from)))
        self.speed += (1 - math.exp(-dt / self.tau)) * (target_speed - self.speed)  # lag both ways: accelerate and coast
        self.lat, self.lon = update_position(self.lat, self.lon, self.heading, self.speed, dt)
