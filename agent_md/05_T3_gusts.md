# Task T3: gusts that drift across the water, shared by both boats

**Model:** Opus. **Skills:** `mattpocock-skills:tdd`, `mattpocock-skills:codebase-design` (a deep `GustField` module with a
small interface), `design-taste-frontend` (only its app-relevant rules: existing tokens and the existing wind colours, no
violet, respect reduced motion; ignore its landing-page workflow, gate and scripts). **Task id for the report:** `T3`.
Read `agent_md/COMMON.md` first. This task runs after T9 and T7; build on their code as you find it.

## What the user wants (decided)
- Random gust patches appear on the water and **drift with the wind** (moved by the local wind vector, i.e. towards
  `wind_from + 180` at the local wind speed).
- **Strength:** each patch gets a speed drawn **uniformly at random between the normal wind speed and the forecast gust
  speed** at the point where it appears (`WindField.at` already returns `(wind_from, wind_kn, gust_kn)`). A boat inside a
  gust never feels less than the normal wind or more than the local forecast gust speed.
- **Size:** 200 to 600 m across (radius 0.054 to 0.162 nm), random per patch.
- **Frequency:** about one patch at a time per square nautical mile of race area (on average).
- **Life:** each patch rises, peaks and fades over 1 to 3 minutes (random per patch), with a smooth envelope (for example
  `sin(pi * age / life)`), so its extra wind grows from 0 to full and back to 0.
- **The same gusts for the player and the computer:** one shared field per race, advanced inside `Race`'s fixed 1 s step,
  from a seeded random generator, so ×1 and ×300 give exactly the same race, and a restart with the same seed repeats it.
- **The boats feel gusts through their speed** (the polar is looked up at the felt wind speed). The computer boat does
  **not** hunt for gusts; it just feels them.
- **On the map:** gusts are shaded **automatically by their wind speed**, in the same wind colour scale as the sea, so a gust
  looks like a patch of darker, windier sea. The server sends the live patches in each state message; the map draws them
  as soft blobs above the wind shading and below the land.

## The code
- `backend/simulation/wind.py`: `WindField.at(epoch, lat, lon) -> (wind_from, wind_kn, gust_kn)`; `constant_wind(from, kn)`
  returns gust == wind (so gusts there have no effect: existing tests stay valid).
- `backend/simulation/race.py`: `Race.__init__(start, marks, wind, boat_type, start_epoch, coastline, opponent,
  round_radius_nm, track_every, player)`. `_tick()` samples `s.wind = self._wind(epoch, boat.lat, boat.lon)` per boat,
  then `polar_for(boat_type, wind_kn)`, `boat.step(...)`. `snapshot()` returns `t, epoch, done, marks_total, boats{...}`;
  `_boat_state` reports `twd, tws, twa, beat_angle`. The x1 == x300 test (`test_whole_seconds_are_the_physics_step...`) must keep passing.
- `backend/sessions.py`: `RaceSession._new_race()` builds the `Race`; `restart()` rebuilds it; the live loop sends
  `{"type": "state", **race.snapshot(), "tracks", "scale", "paused"}`.
- `frontend/src/api/types.ts` (`RaceState`), `frontend/src/race/RaceScreen.tsx` (map layers; `windRange` state holds the
  colour range from `WindShading.update`), `frontend/src/map/windShading.ts` (`windColour(kn, lo, hi)`), `frontend/src/map/rings.ts`
  (`ring(centre, radiusNm, steps)` makes a circle polygon: reuse it).

## Steps (vertical slices, test first each time)
1. **`backend/simulation/gusts.py`: `GustField`.** Suggested interface (adjust if a smaller one works):
   ```python
   GustField(wind, bbox, seed, start_epoch, density_per_nm2=1.0)
   field.step(epoch, dt=1.0)          # move, age, retire and spawn patches (uses the RNG only here)
   field.felt(epoch, lat, lon) -> (wind_from, wind_kn, gust_kn)   # the wind a boat feels, gusts included
   field.patches() -> list of {"lat", "lon", "radius_nm", "kn"}   # kn = the patch's current wind speed (envelope applied)
   ```
   - Spawning: keep the expected count near `density × area` (area of the bbox in square nm). Each step, spawn with a
     probability that keeps the average count there (for example spawn when the count is below a Poisson target drawn
     from the RNG, or spawn with probability `target_count / mean_life_s` per second). Positions uniform in the bbox,
     radius uniform in [0.054, 0.162] nm, life uniform in [60, 180] s, strength uniform in [wind_kn, gust_kn] **at the spawn point**
     (if gust <= wind, the patch has no effect; you may skip spawning it).
   - Movement: each step move the centre by the local wind vector (towards `wind_from + 180`, at `wind_kn`) for `dt`,
     with the same flat-earth step as `controls.update_position`. Retire a patch when its life ends or it leaves the bbox.
   - Felt wind at a point: `extra = max over patches of (strength - base_wind_at_patch) × envelope(age) × falloff(d / radius)`
     with a smooth falloff (1 at the centre, 0 at the radius, for example `(1 - (d/r)^2)^2`). Felt speed = local wind + extra,
     clamped to `[local wind, local gust]`. Direction unchanged. Outside the wind area, `felt` raises the same `ValueError`
     as `WindField.at`.
   - Use `numpy.random.default_rng(seed)`. All randomness happens in `step`, never in `felt` or `patches`.
   Tests (`backend/tests/test_gusts.py`), with `constant_wind`-like fakes where wind 10 kn and gust 20 kn:
   - every felt speed stays between the normal wind and the gust speed, everywhere, over a long run;
   - a patch drifts with the wind: after N steps its centre moved `wind_kn × N / 3600` nm downwind (within tolerance);
   - the same seed gives the same patches; different seeds differ;
   - the count averages near `density × area` over a long run (loose tolerance);
   - sizes stay within 200 to 600 m across, lives within 60 to 180 s;
   - a point far from every patch feels exactly the normal wind; the envelope is 0 at birth and death and peaks mid-life;
   - with `gust == wind` nothing changes.
2. **Use it in `Race`.** Add `Race(..., gusts=None)` where `gusts` is a `GustField` (or a seed: choose the smaller interface
   and say why). Default `None` = no gusts, so every existing test is untouched. In `_tick`, call `gusts.step(epoch)` once per
   1 s step (before the boats move), and get each boat's wind from `gusts.felt(...)` instead of `self._wind(...)`.
   `snapshot()` adds `"gusts": [...]` (the `patches()` list; an empty list when there are no gusts).
   Tests in `backend/tests/test_race.py` (or a new file): both boats inside the same patch feel the same extra wind; ×1 and
   ×300 give identical snapshots with gusts on; a race with a fixed seed is repeatable; the snapshot stays plain JSON.
3. **Turn gusts on in live races.** In `backend/sessions.py` `_new_race`, create the `GustField` with a seed fixed per session
   (for example from the race id) so "Race again" repeats the same gusts. Check the live websocket tests still pass and add one
   asserting the state message has a `gusts` list.
4. **Frontend types.** `RaceState` gets `gusts: { lat: number; lon: number; radius_nm: number; kn: number }[]`.
5. **Draw the gusts.** A pure, tested function (for example in `frontend/src/map/gusts.ts`):
   `gustFeatures(gusts, range) -> FeatureCollection` with, for each patch, two or three concentric `ring()` polygons
   (radius × 1, × 0.66, × 0.33), each with a `colour` property from `windColour(kn, range.lo, range.hi)` and an `opacity`
   property (for example 0.25 each, so the centre is darkest and the edge soft). Test: the colour is the wind colour for
   that speed; a stronger gust is darker; ring radii are as stated.
   In `RaceScreen.tsx`, add a `gusts` GeoJSON source and a `fill` layer using `['get', 'colour']` and `['get', 'opacity']`,
   placed **above the wind shading and below the land layers** (use `beforeId` with the first land layer id). Update the
   source from the frame loop or on each new state (about 10 times a second is fine; reuse the existing `setGeoJSON`).
   Use the colour range currently shown in the legend (`windRange`); before it is known use the 0 to 30 scale.
   Under reduced motion, still draw the gusts (they are information), just without any extra animation.
6. **Instruments.** The `Wind` stat in the controls panel already shows `tws` (now the felt wind). No new UI needed.
7. `README.md`: one sentence under the intro that gusts drift across the water and both boats feel them. `TODO.md`: mark T3 done.
8. Run all checks. Report the number of patches in a typical Brixham demo race area and the time a 4 h Brixham race takes
   with gusts (it must stay under ~15 s wall time; T9's report has the time without gusts).

## Files
`backend/simulation/gusts.py` (new), `backend/simulation/race.py`, `backend/sessions.py`, `backend/tests/test_gusts.py` (new),
`backend/tests/test_race.py` or a new race-gust test file, `backend/tests/test_live.py`, `frontend/src/api/types.ts`,
`frontend/src/map/gusts.ts` (new) and its tests, `frontend/src/race/RaceScreen.tsx`, `README.md`, `TODO.md`.

## Done when
- Gusts drift with the wind, last 1 to 3 minutes, are 200 to 600 m across, about one per square nautical mile.
- Every felt wind speed is between the normal wind and the forecast gust speed. Both boats feel the same gusts; races stay
  deterministic (×1 == ×300; same seed, same race).
- Gusts show on the race map as darker patches in the wind colour scale, under the land.
- All existing and new tests pass; the build passes. Report written.
