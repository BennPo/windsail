# WindSail: tasks still to do

Done so far (not listed below): T2 wind colours, T4 turning cause found, T5 compass merged with the steering dial, T6 smaller buoy zone, the OpenStreetMap coastline and the UK-only limit (the data part of T1). Older details are in git history.

## A. New problems and notes

### A1. Steering is too fast at high time speeds (change back)
DONE: `keySteerStep(fine, realSeconds)` in `steer.ts` is a fixed 60 degrees per real second (15 with Shift), at every time speed.
The fix for T4 made the arrow keys turn the steering target by an amount that grows with the time speed (`frontend/src/race/steer.ts`). It feels fine at first, but at ×60 and ×300 the target spins too fast to control.
- Decision: go back to one steering speed for all time speeds, as it was before (a fixed 60 degrees per real second, 15 with Shift, set in `RaceScreen.tsx`).
- Side effect to accept: the original T4 effect comes back. At ×10 and above the target moves slowly compared with the boat, so the computer can seem to turn faster than the player. The user is happy with this for now.
- Remove `steer.ts` and `steer.test.ts`, or keep the helper with a fixed rate. Tests should say that the key rate does not depend on the time speed.

### A2. The map is laggy (leave for now)
When zooming into an area the land does not load fast enough, so the app feels slow. No fix is planned yet. Leave it. When this is picked up, start by measuring: tile build time on first use (a busy tile such as Plymouth took about 3 s), the size of each tile, the size of the race coastline, and the time the browser takes to draw it.

### A3. Put the demo online (to plan with the grilling skill)
The demo should not run on localhost any more. It needs to be reachable online.
- **When we get to this, use the grilling skill first** to find out what is wanted (where it should be hosted, who will use it, how long it must stay up, the cost, the offline fallback, how the 1.3 GB and 45 MB land data and the wind cache get there, the API keys and rate limits, the single-worker in-memory races, and the websocket).
- Nothing to build until that is answered.

### A4. Choosing the demo race
The user wants to be able to change the demo race. If it can be done by hand, nothing needs changing: place a start and buoys on the map, or type coordinates in the panel, and press Start race. The "Brixham demo" button only fills in a fixed course. Optional later: a small list of demo courses to pick from.

## B. Older tasks that are not finished

### T1 (rest). Smaller sailing area
- Cut the largest allowed course (`MAX_COURSE_DEG`, now 1.5 degrees, about 90 nm) to something local, for example 0.3 to 0.5 degrees. Keep it in step in `backend/main.py` and `frontend/src/setup/course.ts`, with tests.
- Start the setup view zoomed in, and consider a hint when the player pans toward the edge of the UK area.

### T7. Keep drawing sea and land past the race area
DONE: the race map loads land like the setup map (shared `map/landTiles.ts`: overview zoomed out, 1 degree tiles zoomed in) everywhere, the dashed box is gone, and the wind shading and streaks fade out over the outer 15% of the box (`edgeAlpha`).
During a race the map stops at the race box: land stops, the dashed outline shows, and the wind shading ends. Keep drawing the sea and land past the box. Only the wind shading and the streaks should stop there. Use the 1 degree land tiles around the view. Choose what the edge of the wind colour looks like (fade out, or a faint dashed line).

### T8. Smaller race boxes, loaded as the boat nears the edge
Start with a smaller box. When a boat nears an edge, load the neighbouring boxes (wind and coastline) in the background, and unload boxes nothing needs. Wind must be continuous across a seam, a box that is still loading must not end the race, and a failed load must not end it either (keep the last wind and retry). One request per box, cached, with a limit on how many load at once. Plan T1, T7 and T8 together; use the grilling and codebase-design skills first. It changes `wind.py`, `main.py`, `sessions.py` and `race.py`.

### T9. The computer boat fails in harbours
DONE: `autopilot.py` stops the land lookahead where a heading passes the buoy, shrinks the clearance on a leg to a buoy near land, looks 60 then 30 s ahead in tight water, and no longer freezes in irons by a quay; harbour cases 3/36 before, 36/36 after (`test_harbour_autopilot.py`), Brixham unchanged.
Reported in a harbour: the computer boat did not go to the first buoy, sailed past it and wiggled about, as if the buoy were inside land. A made-up channel-between-quays test (script `harbour_repro.py` in the session scratchpad: `C:/Users/benpp/AppData/Local/Temp/claude/2a863b70ee2781d8/26b69b90-48a4-46ff-b8e4-cb2312e589fe/scratchpad/`) finished in only 3 of 36 cases. Buoys 0.02 nm from a quay rounded none, even in a 0.4 nm wide channel.
- Likely causes, not yet checked: the 0.05 nm clearance from land in `autopilot.py` blocks every approach to a buoy near land; the land lookahead runs past the buoy; the autopilot is greedy and has no route planning; the smaller rounding zone is harder to hit along a quay.
- Ideas: stop the lookahead at the buoy; shrink the clearance near land and near the next buoy; detect going round in circles and then ease off the clearance; maybe a simple route planner.
- Tests: the computer rounds every buoy for several channel widths, winds and buoy-to-quay gaps (down to 0.02 nm), with no groundings, and still finishes the Brixham demo with none.

### T4 (reopened by A1). Computer turns faster than the player
Once the steering rate is put back (A1), the cause found earlier applies again at ×10 and above: the key moves the steering target in real time, while the boat turns in game time. Other possible contributors that were never checked: the player's heading reaches the server at most 20 times a second, and the drawn boat is smoothed for about 0.25 s. If it still bothers the player later, options are a fixed rate that is gentler at high speeds (a middle way between A1 and the scaled rate), showing the turn rate in the instruments, or a test that a player and a computer boat given the same heading change turn at the same rate (the physics already gives both 6 degrees a second).

### T3 (later). Gusts
DONE: `simulation/gusts.py` `GustField` (seeded, about one patch per square nm, 200 to 600 m across, 1 to 3 minute rise and fade, strength uniform between the wind and the forecast gust) drifts with the wind, is stepped once a second inside `Race` and felt by both boats; seeded from the race id in `sessions.py`, sent as `gusts` in each state message and drawn as soft rings in the wind colours under the land (`map/gusts.ts`).
Random gust patches that drift with the wind over the water. Each gust's speed is random between the normal wind speed and the forecast gust speed at that spot (never below the wind, never above the gust). Open question: a uniform random value, or weighted towards the normal wind so strong gusts are rare, and whether a patch rises and fades. The same gusts for the player and the computer (a seeded random generator, one shared field, advanced in `Race`). Draw them on the map, and the boat feels them through the polar. Tests: patches move at the wind speed, repeat from a seed, are identical for both boats, and every gust speed stays between the wind and the gust speed.

### Small leftovers from earlier
- DONE: a friendly message at the API's `/` address.
- DONE: no stray root `main.py`; `uv.lock` kept, and `pyproject.toml` now lists the same packages as `requirements.txt`.
- DONE: removed the `test/` line from `.gitignore`.
- Delete `data/shoreline/osm/land_polygons/` (1.3 GB) when no longer needed. `uk_land.shp` is all the app uses.
- DONE: deleted `TEMP_TASKS.md`.

## Suggested order
A1 (quick) then T9 (the computer is broken in harbours) then T1, T7 and T8 as one planned piece of work, then A3 (online, after grilling), then T3. A2 and A4 when wanted.
