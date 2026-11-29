import math

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import Point

from .boat import polar_speed
from .controls import bearing_to, distance_nm, get_twa, wrap_angle

# Tuning parameters, not real-world rules.
TACK_HOLD = 90        # seconds before another tack is allowed
SWITCH_MARGIN = 0.15  # other tack must be this much (fraction) better to switch
CORRIDOR_NM = 1.0     # when beating, tack once this far off the start->finish line
HEADING_STEP = 5      # degrees between candidate headings
LOOKAHEAD_S = 120     # check for land along the path the boat would sail in this many seconds
LOOKAHEAD_TIGHT_S = (60, 30)  # shorter lookaheads, tried in turn in tight water (see TIGHT_VMG_FRACTION)
TIGHT_VMG_FRACTION = 0.3  # tight water: land leaves no heading with at least this fraction of the best VMG
LOOKAHEAD_MIN_NM = 0.02  # never check less than this far ahead (~37 m, a few boat lengths)
TARGET_PASS_NM = 0.015    # look this far past the point of closest approach to the buoy (race.ROUND_RADIUS_NM)
CLEARANCE_NM = 0.05   # keep planned paths this far off the shore (~90 m, a few turning radii)
CLEARANCE_MIN_NM = 0.01  # the smallest clearance, used on a leg to a buoy right by the shore (~18 m)


def score_headings(polar, wind_from, target_bearing, coastline=None, lat=None, lon=None, heading=None, target_nm=None,
                   clearance_nm=CLEARANCE_NM):
    """VMG toward the target for candidate headings, including the exact beat/run angles.

    Unusable headings score -inf so they are never chosen:
    - headings in the no-sail zone (the boat would stop dead);
    - with a coastline (which needs the boat's lat, lon and current heading too), headings whose lookahead
      path from (lat, lon) comes within clearance_nm of land or leaves the data area. Given target_nm (the
      distance to the buoy), a heading towards the buoy only looks as far as where it passes the buoy, so land
      beyond the buoy does not block it. If that blocks everything (the boat is already inside the margin),
      only paths that actually hit land are blocked, so it can work its way out. In tight water (beating up a
      narrow channel, say), where no clear heading makes TIGHT_VMG_FRACTION of the best VMG, the paths are
      shortened to LOOKAHEAD_TIGHT_S in turn;
    - while the current heading is clear, headings the boat can only reach by turning (the short way, as
      controls.turn_heading does) through a blocked direction, unless that would leave none to sail on.
    """
    extra = [wind_from + s * a for s in (-1, 1) for a in (polar["beat_angle"], polar["run_angle"])]
    headings = np.append(np.arange(0, 360, HEADING_STEP), extra) % 360
    speeds = polar_speed(polar, get_twa(headings, wind_from))
    along = np.cos(np.radians(headings - target_bearing))
    vmg = np.where(speeds > 0, speeds * along, -np.inf)
    if coastline is not None:
        tries = []   # (best clear VMG, blocked) for each lookahead tried, longest first
        for lookahead_s in (LOOKAHEAD_S, *LOOKAHEAD_TIGHT_S):
            blocked = _blocked(coastline, lat, lon, heading, headings, speeds, lookahead_s, along, target_nm, clearance_nm)
            tries.append((np.max(np.where(blocked, -np.inf, vmg)), blocked))
            if tries[-1][0] >= TIGHT_VMG_FRACTION * vmg.max():
                break
        blocked = max(tries, key=lambda t: t[0])[1]   # the best one; on a tie the longest lookahead, which is safest
        vmg = np.where(blocked, -np.inf, vmg)
    return headings, vmg


def _blocked(coastline, lat, lon, heading, headings, speeds, lookahead_s, along, target_nm, clearance_nm):
    """Which headings score_headings blocks for land, looking lookahead_s seconds ahead (see its docstring)."""
    dist_nm = speeds * lookahead_s / 3600
    if target_nm is not None:
        passes_nm = target_nm * along + TARGET_PASS_NM   # distance along this heading to the buoy's closest approach
        dist_nm = np.where(along > 0, np.minimum(dist_nm, passes_nm), dist_nm)
    dist_nm = np.maximum(LOOKAHEAD_MIN_NM, dist_nm)
    rad = np.radians(headings)
    end_lats = lat + dist_nm * np.cos(rad) / 60  # same flat-earth step as controls.update_position
    end_lons = lon + dist_nm * np.sin(rad) / (60 * math.cos(math.radians(lat)))
    blocked = coastline.crosses_land_many(lat, lon, end_lats, end_lons, clearance_nm=clearance_nm)
    if blocked.all():
        blocked = coastline.crosses_land_many(lat, lon, end_lats, end_lons)
    offset = wrap_angle(headings - heading)  # how far, and which way, the boat must turn
    if not blocked[np.abs(offset) <= HEADING_STEP / 2].any():
        # Current heading is clear: don't pick a heading that needs a turn through a blocked direction.
        # (If it is already blocked the boat must turn through some blocked ones, so every clear heading stays.)
        blocked_cw, blocked_ccw = offset[blocked & (offset > 0)], offset[blocked & (offset < 0)]
        first_cw = blocked_cw.min() if blocked_cw.size else np.inf
        first_ccw = blocked_ccw.max() if blocked_ccw.size else -np.inf
        turn_blocked = blocked | (offset >= first_cw) | (offset <= first_ccw)
        if not turn_blocked[speeds > 0].all():   # unless that leaves nothing to sail on (e.g. in irons mid-tack)
            blocked = turn_blocked
    return blocked


def leg_clearance_nm(coastline, lat, lon):
    """Clearance from land for a leg to the buoy at (lat, lon): CLEARANCE_NM, but no more than half the buoy's
    distance from land (and not below CLEARANCE_MIN_NM), so a buoy close to a quay can still be reached."""
    k = math.cos(math.radians(lat))
    reach_nm = 2 * CLEARANCE_NM  # land farther than this from the buoy leaves the full clearance
    near = shapely.clip_by_rect(coastline.land, lon - reach_nm / (60 * k), lat - reach_nm / 60,
                                lon + reach_nm / (60 * k), lat + reach_nm / 60)
    if near.is_empty:
        return CLEARANCE_NM
    near_nm = affinity.affine_transform(near, [60 * k, 0, 0, 60, -60 * k * lon, -60 * lat])  # nm east, north of the buoy
    # Rounded down to 0.005 nm steps: each clearance means one buffered copy of the land in Coastline's cache.
    half = math.floor(0.5 * near_nm.distance(Point(0, 0)) / 0.005) * 0.005
    return round(max(CLEARANCE_MIN_NM, min(CLEARANCE_NM, half)), 3)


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
        self.clearance_nm = None  # clearance from land on this leg, worked out on the first call with a coastline

    def cross_track_nm(self, lat, lon):
        """Signed distance from the start->finish line (positive = left of it)."""
        k = math.cos(math.radians(self.start[0]))
        fx, fy = (self.finish[1] - self.start[1]) * 60 * k, (self.finish[0] - self.start[0]) * 60
        px, py = (lon - self.start[1]) * 60 * k, (lat - self.start[0]) * 60
        return (fx * py - fy * px) / math.hypot(fx, fy)

    def choose_heading(self, boat, polar, wind_from, now, coastline=None):
        target = bearing_to(boat.lat, boat.lon, *self.finish)
        target_nm = distance_nm(boat.lat, boat.lon, *self.finish)
        if coastline is not None and self.clearance_nm is None:
            self.clearance_nm = leg_clearance_nm(coastline, *self.finish)
        headings, vmg = score_headings(polar, wind_from, target, coastline, boat.lat, boat.lon, boat.heading, target_nm,
                                       self.clearance_nm or CLEARANCE_NM)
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
