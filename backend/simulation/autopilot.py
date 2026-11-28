import math

import numpy as np

from .boat import polar_speed
from .controls import bearing_to, get_twa, wrap_angle

# Tuning parameters, not real-world rules.
TACK_HOLD = 90        # seconds before another tack is allowed
SWITCH_MARGIN = 0.15  # other tack must be this much (fraction) better to switch
CORRIDOR_NM = 1.0     # when beating, tack once this far off the start->finish line
HEADING_STEP = 5      # degrees between candidate headings
LOOKAHEAD_S = 120     # check for land along the path the boat would sail in this many seconds
LOOKAHEAD_MIN_NM = 0.1
CLEARANCE_NM = 0.05   # keep planned paths this far off the shore (~90 m, a few turning radii)


def score_headings(polar, wind_from, target_bearing, coastline=None, lat=None, lon=None, heading=None):
    """VMG toward the target for candidate headings, including the exact beat/run angles.

    Unusable headings score -inf so they are never chosen:
    - headings in the no-sail zone (the boat would stop dead);
    - with a coastline (which needs the boat's lat, lon and current heading too), headings whose lookahead
      path from (lat, lon) comes within CLEARANCE_NM of land or leaves the data area. If that blocks
      everything (the boat is already inside the margin), only paths that actually hit land are blocked,
      so it can work its way out;
    - while the current heading is clear, headings the boat can only reach by turning (the short way, as
      controls.turn_heading does) through a blocked direction.
    """
    extra = [wind_from + s * a for s in (-1, 1) for a in (polar["beat_angle"], polar["run_angle"])]
    headings = np.append(np.arange(0, 360, HEADING_STEP), extra) % 360
    speeds = polar_speed(polar, get_twa(headings, wind_from))
    vmg = np.where(speeds > 0, speeds * np.cos(np.radians(headings - target_bearing)), -np.inf)
    if coastline is not None:
        dist_nm = np.maximum(LOOKAHEAD_MIN_NM, speeds * LOOKAHEAD_S / 3600)
        rad = np.radians(headings)
        end_lats = lat + dist_nm * np.cos(rad) / 60  # same flat-earth step as controls.update_position
        end_lons = lon + dist_nm * np.sin(rad) / (60 * math.cos(math.radians(lat)))
        blocked = coastline.crosses_land_many(lat, lon, end_lats, end_lons, clearance_nm=CLEARANCE_NM)
        if blocked.all():
            blocked = coastline.crosses_land_many(lat, lon, end_lats, end_lons)
        offset = wrap_angle(headings - heading)  # how far, and which way, the boat must turn
        if not blocked[np.abs(offset) <= HEADING_STEP / 2].any():
            # Current heading is clear: don't pick a heading that needs a turn through a blocked direction.
            # (If it is already blocked the boat must turn through some blocked ones, so every clear heading stays.)
            blocked_cw, blocked_ccw = offset[blocked & (offset > 0)], offset[blocked & (offset < 0)]
            first_cw = blocked_cw.min() if blocked_cw.size else np.inf
            first_ccw = blocked_ccw.max() if blocked_ccw.size else -np.inf
            blocked = blocked | (offset >= first_cw) | (offset <= first_ccw)
        vmg = np.where(blocked, -np.inf, vmg)
    return headings, vmg


class Autopilot:
    """Greedy VMG sailor with tack persistence. choose_heading returns a target heading."""

    def __init__(self, start, finish):
        if tuple(start) == tuple(finish):
            raise ValueError("Start and finish are the same point")
        self.start, self.finish = start, finish  # (lat, lon)
        self.line_bearing = bearing_to(*start, *finish)
        self.tack_sign = 0
        self.last_tack_time = -math.inf
        self.tack_count = 0
        self.stuck = False  # True when the last call found no heading clear of land

    def cross_track_nm(self, lat, lon):
        """Signed distance from the start->finish line (positive = left of it)."""
        k = math.cos(math.radians(self.start[0]))
        fx, fy = (self.finish[1] - self.start[1]) * 60 * k, (self.finish[0] - self.start[0]) * 60
        px, py = (lon - self.start[1]) * 60 * k, (lat - self.start[0]) * 60
        return (fx * py - fy * px) / math.hypot(fx, fy)

    def choose_heading(self, boat, polar, wind_from, now, coastline=None):
        target = bearing_to(boat.lat, boat.lon, *self.finish)
        headings, vmg = score_headings(polar, wind_from, target, coastline, boat.lat, boat.lon, boat.heading)
        self.stuck = not np.isfinite(vmg).any()
        if self.stuck:  # land on every side: hold course and let the simulator report it
            return float(boat.heading)
        tack = np.where(wrap_angle(wind_from - headings) >= 0, 1, -1)  # which side the wind is on

        def best_on(sign):
            return int(np.argmax(np.where(tack == sign, vmg, -np.inf)))

        if self.tack_sign == 0:  # first call: take the best tack
            self.tack_sign = int(tack[int(np.argmax(vmg))])
        cur, other = best_on(self.tack_sign), best_on(-self.tack_sign)

        better = vmg[cur] <= 0 or vmg[other] > vmg[cur] * (1 + SWITCH_MARGIN)  # the switch below also needs vmg[other] > 0
        off = self.cross_track_nm(boat.lat, boat.lon)
        drifting_out = abs(off) > CORRIDOR_NM and off * math.sin(math.radians(boat.heading - self.line_bearing)) < 0
        held = now - self.last_tack_time < TACK_HOLD
        blocked = not np.isfinite(vmg[cur])  # land ahead on this whole tack: switch now, ignoring the hold
        if blocked or ((better or drifting_out) and (not held or vmg[cur] <= 0) and vmg[other] > 0):
            self.tack_count += 1
            self.tack_sign, self.last_tack_time, cur = -self.tack_sign, now, other
        return float(headings[cur])
