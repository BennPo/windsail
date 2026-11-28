import math

import numpy as np

from boat import polar_speed
from controls import bearing_to, get_twa, wrap_angle

# Tuning parameters, not real-world rules.
TACK_HOLD = 90        # seconds before another tack is allowed
SWITCH_MARGIN = 0.15  # other tack must be this much (fraction) better to switch
CORRIDOR_NM = 1.0     # when beating, tack once this far off the start->finish line
HEADING_STEP = 5      # degrees between candidate headings


def score_headings(polar, wind_from, target_bearing):
    """VMG toward the target for candidate headings, including the exact beat/run angles."""
    extra = [wind_from + s * a for s in (-1, 1) for a in (polar["beat_angle"], polar["run_angle"])]
    headings = np.append(np.arange(0, 360, HEADING_STEP), extra) % 360
    speeds = polar_speed(polar, get_twa(headings, wind_from))
    return headings, speeds * np.cos(np.radians(headings - target_bearing))


class Autopilot:
    """Greedy VMG sailor with tack persistence. choose_heading returns a target heading."""

    def __init__(self, start, finish):
        self.start, self.finish = start, finish  # (lat, lon)
        self.line_bearing = bearing_to(*start, *finish)
        self.tack_sign = 0
        self.last_tack_time = -math.inf
        self.tack_count = 0

    def cross_track_nm(self, lat, lon):
        """Signed distance from the start->finish line (positive = left of it)."""
        k = math.cos(math.radians(self.start[0]))
        fx, fy = (self.finish[1] - self.start[1]) * 60 * k, (self.finish[0] - self.start[0]) * 60
        px, py = (lon - self.start[1]) * 60 * k, (lat - self.start[0]) * 60
        return (fx * py - fy * px) / math.hypot(fx, fy)

    def choose_heading(self, boat, polar, wind_from, now):
        target = bearing_to(boat.lat, boat.lon, *self.finish)
        headings, vmg = score_headings(polar, wind_from, target)
        tack = np.where(wrap_angle(wind_from - headings) >= 0, 1, -1)  # which side the wind is on

        def best_on(sign):
            return int(np.argmax(np.where(tack == sign, vmg, -np.inf)))

        if self.tack_sign == 0:  # first call: take the best tack
            self.tack_sign = int(tack[int(np.argmax(vmg))])
        cur, other = best_on(self.tack_sign), best_on(-self.tack_sign)

        better = vmg[other] > vmg[cur] * (1 + SWITCH_MARGIN) if vmg[cur] > 0 else vmg[other] > vmg[cur]
        off = self.cross_track_nm(boat.lat, boat.lon)
        drifting_out = abs(off) > CORRIDOR_NM and off * math.sin(math.radians(boat.heading - self.line_bearing)) < 0
        held = now - self.last_tack_time < TACK_HOLD
        if (better or drifting_out) and (not held or vmg[cur] <= 0) and vmg[other] > 0:
            self.tack_count += 1
            self.tack_sign, self.last_tack_time, cur = -self.tack_sign, now, other
        return float(headings[cur])
