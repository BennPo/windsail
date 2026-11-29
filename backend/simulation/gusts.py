"""Gust patches drifting across the water: one shared, seeded field per race, felt by every boat.

Patches appear at random in the race area, drift with the local wind and rise and fade over 1 to 3 minutes. Inside
one a boat feels more wind, up to the forecast gust speed and never more. All randomness is drawn when the field is
made and in step(), never in felt() or patches(), so the same seed and the same steps give the same gusts.
"""
import math

import numpy as np

RADIUS_NM = (0.054, 0.162)     # 200 to 600 m across
LIFE_S = (60.0, 180.0)         # each patch rises, peaks and fades over 1 to 3 minutes
DRIFT_REFRESH_S = 30.0         # a patch looks up the wind it drifts with this often (the forecast changes slowly)

# Columns of the patch table: one row per live patch.
LAT, LON, RADIUS, LIFE, AGE, BOOST, BASE, GUST, NORTH, EAST, REFRESH = range(11)


class GustField:
    """Gust patches over bbox = (south, west, north, east), about density_per_nm2 of them per square nm at a time.

    wind(epoch, lat, lon) -> (wind_from, wind_kn, gust_kn) is a WindField.at or a stand-in with the same signature.
    """

    def __init__(self, wind, bbox, seed, start_epoch, density_per_nm2=1.0):
        self._wind, self.bbox = wind, tuple(bbox)
        self._rng = np.random.default_rng(seed)
        south, west, north, east = self.bbox
        area_nm2 = (north - south) * 60 * (east - west) * 60 * math.cos(math.radians((south + north) / 2))
        self._mean_count = density_per_nm2 * area_nm2
        self._spawn_rate = self._mean_count / (sum(LIFE_S) / 2)    # births per second that keep that many alive
        self._p = np.empty((0, 11))
        # Start full, as if the field had been running: a patch alive at a random moment is more likely a long-lived
        # one (lives weighted by their length) and is at a random point in its life.
        n = self._rng.poisson(self._mean_count)
        low, high = LIFE_S
        life = np.sqrt(low * low + self._rng.uniform(size=n) * (high * high - low * low))
        self._spawn(start_epoch, life, self._rng.uniform(size=n) * life)

    # --- the interface ----------------------------------------------------------------------

    def step(self, epoch, dt=1.0):
        """Move, age and retire the patches, then add new ones. The only place, after creation, that draws randoms."""
        p = self._p
        if len(p):
            self._move(p, dt)
            p[:, AGE] += dt
            south, west, north, east = self.bbox
            alive = ((p[:, AGE] < p[:, LIFE]) & (south <= p[:, LAT]) & (p[:, LAT] <= north)
                     & (west <= p[:, LON]) & (p[:, LON] <= east))
            p = p[alive]
            for i in np.flatnonzero(p[:, AGE] >= p[:, REFRESH]):
                self._read_wind(p[i], epoch)
            self._p = p[~np.isnan(p[:, BASE])]                       # a patch whose wind could not be read is gone
        n = self._rng.poisson(self._spawn_rate * dt)
        self._spawn(epoch, self._rng.uniform(*LIFE_S, size=n), np.zeros(n))

    def felt(self, epoch, lat, lon):
        """The wind a boat feels at a point: (wind_from, wind_kn, gust_kn), with wind_kn raised by any gust there.

        The direction is unchanged and the speed stays between the normal wind and the forecast gust.
        Raises ValueError where the wind does (outside the wind data's area or time).
        """
        wind_from, wind_kn, gust_kn = self._wind(epoch, lat, lon)
        p = self._p
        if gust_kn <= wind_kn or not len(p):
            return wind_from, wind_kn, gust_kn
        dy = (lat - p[:, LAT]) * 60
        dx = (lon - p[:, LON]) * 60 * math.cos(math.radians(lat))
        q = (dx * dx + dy * dy) / (p[:, RADIUS] * p[:, RADIUS])
        falloff = np.where(q < 1, (1 - q) ** 2, 0.0)                 # 1 at the centre, 0 at the edge, smooth
        extra = float(np.max(p[:, BOOST] * _envelope(p) * falloff))
        return wind_from, min(wind_kn + extra, gust_kn), gust_kn

    def patches(self):
        """The live patches, for drawing: lat, lon, radius_nm and kn, the wind speed at the centre right now."""
        p = self._p
        kn = np.minimum(p[:, BASE] + p[:, BOOST] * _envelope(p), p[:, GUST])
        return [{"lat": round(float(a), 5), "lon": round(float(b), 5), "radius_nm": float(r),
                 "kn": round(float(k), 2)} for a, b, r, k in zip(p[:, LAT], p[:, LON], p[:, RADIUS], kn)]

    # --- internals --------------------------------------------------------------------------

    def _spawn(self, epoch, life, age):
        """Add len(life) patches at random places. A patch where the forecast has no gust would do nothing: dropped."""
        n, rng = len(life), self._rng
        south, west, north, east = self.bbox
        rows = np.full((n, 11), np.nan)
        rows[:, LAT], rows[:, LON] = rng.uniform(south, north, size=n), rng.uniform(west, east, size=n)
        rows[:, RADIUS], rows[:, LIFE], rows[:, AGE] = rng.uniform(*RADIUS_NM, size=n), life, age
        share = rng.uniform(size=n)              # strength: uniform between the wind and the gust at the spawn point
        rows[:, REFRESH] = age
        for i in range(n):
            self._read_wind(rows[i], epoch)
        keep = ~np.isnan(rows[:, BASE]) & (rows[:, GUST] > rows[:, BASE])
        rows[:, BOOST] = share * (rows[:, GUST] - rows[:, BASE])
        self._p = np.vstack([self._p, rows[keep]])

    def _read_wind(self, row, epoch):
        """Look up the wind at a patch: its base speed, gust and drift. NaN when there is none there."""
        try:
            wind_from, wind_kn, gust_kn = self._wind(epoch, row[LAT], row[LON])
        except ValueError:
            row[BASE] = np.nan
            return
        towards = math.radians(wind_from + 180)
        row[BASE], row[GUST] = wind_kn, gust_kn
        row[NORTH], row[EAST] = wind_kn * math.cos(towards) / 3600, wind_kn * math.sin(towards) / 3600   # nm/s
        row[REFRESH] += DRIFT_REFRESH_S

    @staticmethod
    def _move(p, dt):
        """The same flat-earth step as controls.update_position."""
        lat = p[:, LAT].copy()
        p[:, LAT] += p[:, NORTH] * dt / 60
        p[:, LON] += p[:, EAST] * dt / (60 * np.cos(np.radians(lat)))


def _envelope(p):
    """0 at birth, 1 mid-life, 0 at the end, smoothly."""
    return np.sin(math.pi * np.clip(p[:, AGE] / p[:, LIFE], 0, 1))
