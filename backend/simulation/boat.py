import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .controls import get_twa, turn_heading, update_position


@lru_cache(maxsize=None)
def _load_polar_table(boat_type):
    return pd.read_csv(Path(__file__).with_name("boat_polars") / f"{boat_type}.csv", sep=";", index_col=0)


def get_boat_polar(boat_type, wind_speed):
    df = _load_polar_table(boat_type)
    tws = df.columns.astype(float)
    angle_at = lambda col: np.interp(wind_speed, tws, col)  # lerp between neighbouring wind speed columns
    # Speeds also fade to zero at 0 kn, so a calm gives no speed instead of the lowest column's speeds.
    speed_at = lambda col: np.interp(wind_speed, np.r_[0.0, tws], np.r_[0.0, col])
    one = (df != 0).sum(axis=1) == 1                         # beat/run rows: one non-zero speed per column
    beat, run, full = df[one & (df.index < 90)], df[one & (df.index > 90)], df[(df != 0).all(axis=1)]
    beat_angle, run_angle = angle_at(beat.idxmax()), angle_at(run.idxmax())
    speeds = pd.Series({**{a: speed_at(r) for a, r in full.iterrows()},
                        beat_angle: speed_at(beat.max()), run_angle: speed_at(run.max())}).sort_index()
    return {"beat_angle": beat_angle, "run_angle": run_angle, "polar": speeds}  # polar: TWA -> boat speed


def polar_speed(polar, twa):
    """Boat speed (knots) at a true wind angle (scalar or array). Zero inside the no-sail zone."""
    speed = np.interp(twa, polar["polar"].index, polar["polar"].values)
    # The tiny tolerance stops rounding (44.89999999999998 vs 44.9) putting the exact beat angle in the no-sail zone.
    return np.where(np.asarray(twa) < polar["beat_angle"] - 1e-6, 0.0, speed)


class Boat:
    """Boat state. Steered only through a target heading, so a human or an autopilot can drive it."""

    def __init__(self, lat, lon, heading=0.0, turn_rate=6.0, tau=40.0):
        self.lat, self.lon = lat, lon
        self.heading = heading % 360
        self.turn_rate = turn_rate  # deg/s
        self.tau = tau              # speed response time in seconds (illustrative tuning value, not measured)
        self.speed = 0.0            # knots
        self.blocked = False        # True while the last move was stopped by land
        self.groundings = 0         # number of times the boat ran into land

    def step(self, polar, wind_from, target_heading, dt, coastline=None):
        """Advance one tick. With a coastline, a move that would cross land is refused: the boat stays put
        with speed 0, but can still turn, so it can sail off again."""
        self.heading = turn_heading(self.heading, target_heading, self.turn_rate, dt)
        target_speed = float(polar_speed(polar, get_twa(self.heading, wind_from)))
        if self.blocked and coastline is not None:
            # Aground: stay put until the heading points somewhere a full-speed step would not hit land,
            # otherwise the speed lag would let the boat creep into the shore again and again.
            probe = update_position(self.lat, self.lon, self.heading, target_speed, dt)
            if coastline.crosses_land(self.lat, self.lon, *probe):
                return
            self.blocked = False
        self.speed += (1 - math.exp(-dt / self.tau)) * (target_speed - self.speed)  # lag both ways: accelerate and coast
        lat, lon = update_position(self.lat, self.lon, self.heading, self.speed, dt)
        if coastline is not None and coastline.crosses_land(self.lat, self.lon, lat, lon):
            self.groundings += not self.blocked
            self.blocked, self.speed = True, 0.0
            return
        self.lat, self.lon = lat, lon
