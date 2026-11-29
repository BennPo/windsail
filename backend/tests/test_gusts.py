"""Gust patches: drift with the wind, rise and fade, and never push the wind past the forecast gust."""
import math

import pytest

from simulation.gusts import GustField

BBOX = (50.0, -3.1, 50.1, -2.95)       # 6 nm north-south by about 5.8 nm east-west
WIND_KN, GUST_KN = 10.0, 20.0


def gusty_wind(epoch, lat, lon):
    """Wind from the west at 10 kn with 20 kn gusts, like WindField.at: a ValueError outside BBOX."""
    south, west, north, east = BBOX
    if not (south <= lat <= north and west <= lon <= east):
        raise ValueError("Position is outside the wind data area")
    return 270.0, WIND_KN, GUST_KN


def field(seed=1, density=1.0, wind=gusty_wind):
    return GustField(wind, BBOX, seed, start_epoch=0.0, density_per_nm2=density)


def run(gusts, seconds, start=0):
    for t in range(start, start + seconds):
        gusts.step(float(t))


def test_every_felt_wind_is_between_the_normal_wind_and_the_gust_speed():
    gusts = field(density=5.0)
    lats = [50.0 + 0.1 * i / 30 for i in range(31)]
    lons = [-3.1 + 0.15 * i / 30 for i in range(31)]
    stronger = 0
    for t in range(0, 600, 20):
        run(gusts, 20, t)
        for lat in lats:
            for lon in lons:
                wind_from, kn, gust = gusts.felt(float(t + 20), lat, lon)
                assert wind_from == 270.0 and gust == GUST_KN
                assert WIND_KN <= kn <= GUST_KN
                stronger += kn > WIND_KN
    assert stronger > 0                 # the gusts are really there


def by_radius(patches):
    """Patches keyed by their radius: random per patch and fixed for its life, so it tells them apart."""
    return {p["radius_nm"]: p for p in patches}


def test_a_patch_drifts_downwind_at_the_wind_speed():
    gusts = field(density=0.2)
    before = by_radius(gusts.patches())
    run(gusts, 50)
    after = by_radius(gusts.patches())
    survivors = before.keys() & after.keys()
    assert len(survivors) >= 3
    for r in survivors:
        moved_east = (after[r]["lon"] - before[r]["lon"]) * 60 * math.cos(math.radians(before[r]["lat"]))
        assert moved_east == pytest.approx(WIND_KN * 50 / 3600, abs=1e-3)     # the wind is from the west
        assert after[r]["lat"] == pytest.approx(before[r]["lat"], abs=1e-5)


def test_the_same_seed_gives_the_same_gusts_and_another_seed_different_ones():
    a, b, c = field(seed=7), field(seed=7), field(seed=8)
    for gusts in (a, b, c):
        run(gusts, 120)
    assert a.patches() == b.patches()
    assert a.patches() != c.patches()
    assert a.felt(120.0, 50.05, -3.0) == b.felt(120.0, 50.05, -3.0)


def test_about_one_patch_per_square_mile_is_alive_at_a_time():
    gusts = field(density=1.0)
    area = 6 * 0.15 * 60 * math.cos(math.radians(50.05))       # about 34.7 square nm
    counts = [len(gusts.patches())]
    for t in range(1800):
        gusts.step(float(t))
        counts.append(len(gusts.patches()))
    assert sum(counts) / len(counts) == pytest.approx(area, rel=0.2)
    assert abs(counts[0] - area) < 4 * math.sqrt(area)        # full from the start, not after a few minutes


def test_patches_are_200_to_600_m_across_and_live_1_to_3_minutes():
    gusts = field(density=2.0)
    seen = {}                       # radius -> [first step seen, last step seen, kn over its life]
    born_after_start = set()
    for t in range(900):
        gusts.step(float(t))
        for p in gusts.patches():
            if p["radius_nm"] not in seen:
                seen[p["radius_nm"]] = [t, t, []]
                if t > 0:
                    born_after_start.add(p["radius_nm"])
            seen[p["radius_nm"]][1] = t
            seen[p["radius_nm"]][2].append(p["kn"])
    assert all(0.054 <= r <= 0.162 for r in seen)
    assert min(seen) < 0.07 and max(seen) > 0.15              # the whole range is used
    # Lives, from patches born during the run, dying before its end and far enough upwind not to drift out early.
    lives = [last - first + 1 for r, (first, last, _) in seen.items() if r in born_after_start and last < 899]
    full = [n for n in lives if n >= 60]
    assert len(full) > 0.6 * len(lives)                       # most die of old age, the rest drift out of the area
    assert all(n <= 180 for n in lives)
    assert min(full) < 75 and max(full) > 165


def test_a_patch_rises_from_the_normal_wind_peaks_mid_life_and_fades_back():
    gusts = field(density=2.0)
    run(gusts, 1)
    old = set(by_radius(gusts.patches()))
    history, born_lon, last_seen = {}, {}, {}
    for t in range(1, 600):
        gusts.step(float(t))
        for p in gusts.patches():
            if p["radius_nm"] not in old:
                history.setdefault(p["radius_nm"], []).append(p["kn"])
                born_lon.setdefault(p["radius_nm"], p["lon"])
                last_seen[p["radius_nm"]] = t
    # Whole lives only: died before the end of the run, born too far upwind (west) to drift out of the area first.
    upwind = BBOX[3] - 0.6 / (60 * math.cos(math.radians(50.05)))
    lifetimes = [kn for r, kn in history.items() if last_seen[r] < 599 and born_lon[r] < upwind]
    assert len(lifetimes) > 20
    for kn in lifetimes:
        assert 60 <= len(kn) <= 180
        assert kn[0] == WIND_KN                               # nothing extra at birth
        assert kn[-1] - WIND_KN < 0.05 * (max(kn) - WIND_KN)  # and almost nothing left at the end
        assert max(kn) > WIND_KN
        peaks = [i for i, k in enumerate(kn) if k == max(kn)]          # (a weak gust has a flat top once rounded)
        assert 0.4 * len(kn) <= sum(peaks) / len(peaks) <= 0.6 * len(kn)   # the peak is mid-life
        assert all(WIND_KN <= k <= GUST_KN for k in kn)


def test_the_centre_of_a_patch_feels_at_least_its_speed():
    gusts = field(density=1.0)
    run(gusts, 90)
    for p in gusts.patches():
        assert gusts.felt(90.0, p["lat"], p["lon"])[1] >= p["kn"] - 0.02


def test_a_point_far_from_every_patch_feels_exactly_the_normal_wind():
    gusts = field(density=0.2)
    run(gusts, 30)
    patches = gusts.patches()

    def clear(lat, lon):
        return all(math.hypot((lat - p["lat"]) * 60, (lon - p["lon"]) * 60 * math.cos(math.radians(lat)))
                   > p["radius_nm"] for p in patches)

    point = next((50.0 + 0.1 * i / 20, -3.1 + 0.15 * j / 20) for i in range(21) for j in range(21)
                 if clear(50.0 + 0.1 * i / 20, -3.1 + 0.15 * j / 20))
    assert gusts.felt(30.0, *point) == (270.0, WIND_KN, GUST_KN)


def test_with_no_forecast_gust_there_are_no_gusts():
    gusts = field(wind=lambda epoch, lat, lon: (270.0, WIND_KN, WIND_KN))
    run(gusts, 300)
    assert gusts.patches() == []
    assert gusts.felt(300.0, 50.05, -3.0) == (270.0, WIND_KN, WIND_KN)


def test_outside_the_wind_area_felt_raises_like_the_wind():
    gusts = field()
    with pytest.raises(ValueError, match="outside the wind data area"):
        gusts.felt(0.0, 51.0, -3.0)


def test_the_patches_are_plain_json():
    import json
    gusts = field()
    run(gusts, 10)
    patches = gusts.patches()
    assert patches and set(patches[0]) == {"lat", "lon", "radius_nm", "kn"}
    json.dumps(patches)
