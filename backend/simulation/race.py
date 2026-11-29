"""One race: boats sailing a course (start, then marks rounded in order) through a wind field.

Race holds all the live state, so the web API, run_race and the viewers share one loop. Physics runs in fixed
one-second steps, so asking for 300 s in one call gives exactly the same race as 300 calls of one second.
"""
import math
from functools import lru_cache

from .autopilot import Autopilot
from .boat import Boat, get_boat_polar
from .controls import bearing_to, distance_nm, get_twa, segment_distance_nm, wrap_angle

DT = 1.0  # physics step in seconds
ROUND_RADIUS_NM = 0.015   # a buoy is rounded by passing within this (about 28 m: a few boat lengths)
MIN_LEG_RADII = 4         # a leg must be at least this many rounding radii long, or a buoy would be on top of the last


@lru_cache(maxsize=None)
def _polar(boat_type, wind_quarter_kn):
    return get_boat_polar(boat_type, wind_quarter_kn / 4)


def polar_for(boat_type, wind_kn):
    """Polar at a wind speed, rounded to 0.25 kn so the table isn't rebuilt on every tick."""
    return _polar(boat_type, round(wind_kn * 4))


class _Sailor:
    """One boat's race state."""

    def __init__(self, start, heading):
        self.boat = Boat(*start, heading=heading)
        self.pilot = None             # the computer boat's Autopilot for its current leg
        self.stuck_s = 0.0            # seconds the autopilot found no heading clear of land
        self.status = "sailing"       # sailing | finished | out_of_area | ended
        self.reason = None            # why the boat stopped, when it did not finish
        self.next_mark = 0
        self.mark_times = []          # race time (s) at which each mark was rounded
        self.finish_time = None
        self.distance_nm = 0.0
        self.tacks = 0
        self.side = None              # +1 / -1: which side the wind is on
        self.wind = None              # last (wind_from, wind_kn, gust_kn) the boat felt
        self.track = [tuple(start)]


class Race:
    def __init__(self, start, marks, wind, boat_type="ALMYRA-EVASION-28", start_epoch=0.0, coastline=None,
                 opponent=True, round_radius_nm=ROUND_RADIUS_NM, track_every=5, player=True, gusts=None):
        """start and marks are (lat, lon). wind(epoch, lat, lon) -> (wind_from, wind_kn, gust_kn).

        player: a boat steered with set_player_heading. opponent: a computer boat. At least one is needed.
        gusts: a gusts.GustField made for this race alone (it is stepped with the race), or None for no gusts.
        """
        if not (player or opponent):
            raise ValueError("A race needs at least one boat")
        self.start, self.marks = tuple(start), [tuple(m) for m in marks]
        self.round_radius_nm = round_radius_nm
        self._check_course(coastline)
        self._wind, self.boat_type, self.start_epoch = wind, boat_type, start_epoch
        self._gusts = gusts
        self._felt = gusts.felt if gusts is not None else wind     # the wind a boat feels, gusts included
        self.coastline, self.track_every = coastline, track_every
        self.t = 0                    # whole seconds of race time
        self._carry = 0.0             # fraction of a second not yet simulated
        heading = bearing_to(*self.start, *self.marks[0])
        self._player_target = heading
        self._sailors = {"player": _Sailor(self.start, heading)} if player else {}
        if opponent:
            computer = _Sailor(self.start, heading)
            computer.pilot = Autopilot(self.start, self.marks[0])
            self._sailors["computer"] = computer

    # --- control ----------------------------------------------------------------------------

    def set_player_heading(self, degrees):
        self._player_target = degrees % 360

    def advance(self, seconds):
        """Run the race forward. Fractions of a second carry over to the next call."""
        self._carry += seconds
        steps = int(self._carry + 1e-9)
        self._carry -= steps
        for _ in range(steps):
            if self.done:
                break
            self._tick()

    def end(self):
        for sailor in self._sailors.values():
            if sailor.status == "sailing":
                sailor.status = "ended"

    # --- state ------------------------------------------------------------------------------

    @property
    def done(self):
        return all(s.status != "sailing" for s in self._sailors.values())

    def snapshot(self):
        return {"t": self.t, "epoch": self.start_epoch + self.t, "done": self.done,
                "marks_total": len(self.marks),
                "boats": {name: self._boat_state(s) for name, s in self._sailors.items()},
                "gusts": self._gusts.patches() if self._gusts is not None else []}

    def results(self):
        return {name: {"status": s.status, "reason": s.reason,
                       "elapsed_s": s.finish_time if s.finish_time is not None else self.t,
                       "distance_nm": s.distance_nm, "tacks": s.tacks, "groundings": s.boat.groundings,
                       "marks_rounded": s.next_mark, "mark_times": list(s.mark_times), "stuck_s": s.stuck_s}
                for name, s in self._sailors.items()}

    def track_since(self, name, index):
        """The boat's track points from index on, as [lat, lon] pairs."""
        return [list(p) for p in self._sailors[name].track[index:]]

    # --- internals --------------------------------------------------------------------------

    def _check_course(self, coastline):
        """Reject a course that cannot be sailed, with a message the user can act on."""
        if not self.marks:
            raise ValueError("A course needs at least one mark")
        labels = [f"Mark {i}" for i in range(1, len(self.marks))] + ["Finish"]   # the last mark is the finish
        points = [("Start", self.start)] + list(zip(labels, self.marks))
        for (_, a), (label, b) in zip(points, points[1:]):
            if a == b:
                raise ValueError(f"{label} is the same point as the one before it")
            if distance_nm(*a, *b) < MIN_LEG_RADII * self.round_radius_nm:
                raise ValueError(f"{label} is too short a leg from the point before it: "
                                 f"keep buoys at least {MIN_LEG_RADII * self.round_radius_nm:.2f} nautical miles apart")
        if coastline is not None:
            for label, point in points:
                if coastline.is_land(*point):
                    raise ValueError(f"{label} {point} is on land")

    def _boat_state(self, s):
        boat = s.boat
        wind = s.wind or self._sample_wind(s)
        state = {"lat": boat.lat, "lon": boat.lon, "heading": boat.heading, "speed": boat.speed,
                 "status": s.status, "reason": s.reason, "next_mark": s.next_mark,
                 "blocked": boat.blocked, "groundings": boat.groundings, "tacks": s.tacks,
                 "twd": None, "tws": None, "twa": None, "beat_angle": None,
                 "dist_to_mark_nm": None, "bearing_to_mark": None}
        if wind:
            wind_from, wind_kn, _ = wind
            state.update(twd=wind_from, tws=wind_kn, twa=get_twa(boat.heading, wind_from),
                         beat_angle=float(polar_for(self.boat_type, wind_kn)["beat_angle"]))
        if s.next_mark < len(self.marks):
            mark = self.marks[s.next_mark]
            state.update(dist_to_mark_nm=distance_nm(boat.lat, boat.lon, *mark),
                         bearing_to_mark=bearing_to(boat.lat, boat.lon, *mark))
        return state

    def _sample_wind(self, s):
        try:
            return self._felt(self.start_epoch + self.t, s.boat.lat, s.boat.lon)
        except ValueError:
            return None

    def _tick(self):
        now, epoch = self.t + DT, self.start_epoch + self.t
        if self._gusts is not None:
            self._gusts.step(epoch, DT)        # once per step, before the boats move: the same gusts for every boat
        for name, s in self._sailors.items():
            if s.status != "sailing":
                continue
            boat = s.boat
            try:
                s.wind = self._felt(epoch, boat.lat, boat.lon)
            except ValueError as error:
                s.status, s.reason = "out_of_area", str(error)
                continue
            wind_from, wind_kn, _ = s.wind
            polar = polar_for(self.boat_type, wind_kn)
            old = (boat.lat, boat.lon)
            try:
                boat.step(polar, wind_from, self._target(s, polar, wind_from), DT, self.coastline)
            except ValueError as error:   # the move left the coastline data's area
                s.status, s.reason = "out_of_area", str(error)
                continue
            self._after_move(s, old, wind_from, now)
        self.t += int(DT)

    def _target(self, s, polar, wind_from):
        """The heading the boat is steered to: the player's input, or the autopilot's choice."""
        if s.pilot is None:
            return self._player_target
        target = s.pilot.choose_heading(s.boat, polar, wind_from, self.t, self.coastline)
        s.stuck_s += DT * s.pilot.stuck
        return target

    def _after_move(self, s, old, wind_from, now):
        boat = s.boat
        s.distance_nm += distance_nm(*old, boat.lat, boat.lon)
        side = 1 if wrap_angle(wind_from - boat.heading) >= 0 else -1
        if s.side is not None and side != s.side:
            s.tacks += 1
        s.side = side
        if now % self.track_every == 0:
            s.track.append((boat.lat, boat.lon))
        # Rounded when the path sailed this step passed within the radius, even if no end point did.
        if segment_distance_nm(*self.marks[s.next_mark], *old, boat.lat, boat.lon) <= self.round_radius_nm:
            s.mark_times.append(now)
            s.next_mark += 1
            if s.next_mark == len(self.marks):
                s.status, s.finish_time = "finished", now
            elif s.pilot is not None:      # the autopilot sails each leg from the mark just rounded
                s.pilot = Autopilot(self.marks[s.next_mark - 1], self.marks[s.next_mark])
