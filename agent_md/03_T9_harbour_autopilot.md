# Task T9: make the computer boat cope with harbours and buoys near land

**Model:** Opus. **Skills:** `mattpocock-skills:tdd`, `mattpocock-skills:diagnosing-bugs` (to confirm the cause before
changing code). **Task id for the report:** `T9`.
Read `agent_md/COMMON.md` first.

## The problem
The user raced in a harbour (start on a quay, buoys in a channel between quays). The computer boat never went to buoy 1:
it sailed past it, carried on south and wiggled about, as if the buoy were inside land. The player reached every buoy.

A reproduction already exists: `agent_md/harbour_repro.py`. It builds a channel between two quays as two shapely boxes
(`Coastline(land, bbox)`), puts three buoys in it, and runs `Race(..., player=False)` for 3 hours of race time with
`constant_wind`. Run it from the project root: `.venv/Scripts/python.exe agent_md/harbour_repro.py`. Before any change,
only 3 of 36 cases finish (channels 0.15, 0.25, 0.4 nm wide; buoys 0.02, 0.04, 0.08 nm off the quay; wind from 0, 90, 180, 270).

## The user's diagnosis and decision
The cause is the **2 minute lookahead**: in a harbour the boat crosses the water in less than two minutes, so almost every
lookahead path reaches land (or comes within the clearance of it) and the autopilot gets confused. **Only tune the existing
autopilot. No route planner.** Fix the lookahead first. Only if the reproduction still fails, also reduce the 90 m
clearance from land near a quay or a buoy.

## The code
`backend/simulation/autopilot.py`:
- `LOOKAHEAD_S = 120`, `LOOKAHEAD_MIN_NM = 0.1`, `CLEARANCE_NM = 0.05`, `HEADING_STEP = 5`.
- `score_headings(polar, wind_from, target_bearing, coastline, lat, lon, heading)`: for every candidate heading the
  lookahead path is `max(LOOKAHEAD_MIN_NM, speed * LOOKAHEAD_S / 3600)` nm long; `coastline.crosses_land_many(...,
  clearance_nm=CLEARANCE_NM)` marks blocked headings; if all are blocked it retries without clearance; then it blocks headings
  reachable only by turning through a blocked one. Blocked headings score `-inf`.
- `Autopilot.choose_heading(boat, polar, wind_from, now, coastline)`: target = bearing to `self.finish` (the next buoy; `Race`
  makes a new `Autopilot(previous_mark, next_mark)` for every leg), tack hold 90 s, corridor 1 nm, switch margin.
- `Race` (`backend/simulation/race.py`) calls `choose_heading` every 1 s step; a buoy is rounded when the step's path passes within
  `ROUND_RADIUS_NM` (0.015 nm, about 28 m).
- `Coastline.crosses_land_many(lat, lon, end_lats, end_lons, clearance_nm)` is vectorised; `Coastline.land` is the shapely geometry.

## Steps
1. **Confirm the cause** (diagnosing-bugs). Instrument a failing case from the reproduction (for example width 0.25, gap
   0.04, wind 270): for the first minutes, log the boat position, distance to the buoy, the chosen heading and how many
   headings are blocked, and whether the heading straight at the buoy is blocked and why (land beyond the buoy? clearance?).
   Write the findings in the report. Remove the instrumentation afterwards.
2. **Turn the reproduction into tests** (new file `backend/tests/test_harbour_autopilot.py`). Copy the harbour builder from
   `agent_md/harbour_repro.py` into the test file (do not import from `agent_md/`). Parametrise over the 36 cases. Assert:
   status `finished`, `marks_rounded == 3`, `groundings == 0`. These fail now. If the whole set takes over ~60 s, keep all
   36 but mark the slow ones with a `slow` marker only if pytest.ini already defines one; otherwise just keep them (they must run).
3. **Lookahead fix (do this first).** The lookahead must never look past the buoy the boat is heading for, and must be
   short in tight water. Change `score_headings` to take the distance to the target (`target_nm`, optional, default `None`
   = old behaviour so existing callers and tests keep working) and, in `choose_heading`, pass the distance to `self.finish`.
   For each candidate heading, cap its lookahead at the point where that heading passes the buoy: if the heading is within
   90 degrees of the target bearing, cap = `target_nm * cos(angle between heading and target bearing) + ROUND_RADIUS_NM`
   (that is the along-track distance to the buoy's closest approach, plus the rounding radius), never below a small floor
   (for example 0.02 nm, about 37 m: a few boat lengths, enough to stop the boat steering straight into a quay). Also lower
   `LOOKAHEAD_MIN_NM` to that floor so short checks are possible. Keep `LOOKAHEAD_S` at 120 for open water.
   Write a unit test first at the `score_headings` seam: a buoy 0.03 nm away with land just beyond it (a box 0.05 nm past the
   buoy on the same bearing): the heading straight at the buoy is **not** blocked with `target_nm` given, and is blocked without it.
4. Run the harbour tests. If they all pass, stop changing the algorithm.
5. **Only if needed, clearance near land.** If cases still fail, make the clearance smaller when the buoy itself is close to
   land: clearance = `min(CLEARANCE_NM, 0.5 * distance from the buoy to land)` but not below 0.01 nm. Compute the buoy's
   distance to land once per leg (in `Autopilot.__init__` given the coastline, or lazily on the first `choose_heading`), using
   `coastline.land.distance(Point(lon, lat))` converted from degrees to nm with the cos(latitude) scale for longitude (or a
   small `crosses_land_many` ring test: whatever is simpler and accurate to ~10 m). Test at the `score_headings`/`Autopilot` seam.
   Do not add a route planner, A*, or any graph search.
6. **Keep everything else working:** all existing tests (`test_autopilot.py`, `test_land_race.py`, `test_race.py`,
   `test_simulator.py`) must pass. If one encodes the old 0.1 nm minimum lookahead, update it and explain in the report.
7. **Real-data check:** run the Brixham demo course with the real coastline and wind (the cached data exists):
   start (50.44, -3.52), marks [(50.35, -3.45), (50.45, -3.50)], bbox (50.2, -3.7, 50.6, -3.3),
   `load_wind_field(bbox, 48)`, `Coastline.for_region(bbox)`, `Race(start, marks, field.at, start_epoch=field.t0, coastline=cl, player=False)`,
   advance 4 h. It must finish with 0 groundings (it did before: about 10,100 s, 5 tacks). Record time, tacks and groundings
   before and after in the report.
8. **Speed:** a 4 h race of the Brixham course must still run in under ~10 s of wall time on this machine (it took 3.4 s).
   Report the time.
9. Update `TODO.md`: mark T9 done with one line on what changed (and the case count before and after).

## Files
`backend/simulation/autopilot.py`, maybe `backend/simulation/race.py` (only if it must pass the coastline or distance),
`backend/tests/test_harbour_autopilot.py` (new), `backend/tests/test_autopilot.py`, `TODO.md`.

## Done when
- All 36 harbour cases finish with 3 buoys rounded and 0 groundings (if a case is truly impossible, explain why in the
  report and exclude only that case with a comment).
- Brixham demo: finishes, 0 groundings. All tests pass. No route planner. Report written.
