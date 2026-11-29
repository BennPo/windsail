# Temporary: problems and tasks (delete when done)

Written from playtesting feedback. Nothing here is built yet.

## The problems, as reported

1. **The map feels too large.** The idea was to sail somewhere you could really go. Large courses take that away. It could be fixed by changing the coastline map, perhaps to the UK only.
2. **No colour change where the wind is stronger.** The sea should look slightly darker in faster areas. Future plan: add gusts. They should be random and travel over the water the way real gusts do. Each gust's speed is a random value between the normal wind speed and the displayed gust speed.
3. **The computer boat can turn faster than the player.** Cause unknown.
4. **The no-sail zone sits on the left, away from the compass on the top right.** The left panel scrolls, so it is easy to scroll by accident and lose sight of the no-sail zone while playing. Merging the no-sail zone into the compass would fix this.
5. **The zone around each buoy that counts as rounding it is too large.** On a small course you can almost skip the whole course. A smaller rounding zone would fix this.
6. **The edge of the race area is distracting.** During a race the map just cuts off at the bounding box (the dashed line, the wind shading stops, and the land stops). The sea and the land should keep drawing past the box. Only the wind particles and the wind-speed shading should stop there.
7. **The race area should be smaller, and load more as the boat nears the edge.** Use a smaller box to start with. When a boat gets close to the edge, load the boxes around it, and unload any box that is no longer used.
8. **The computer boat fails in a harbour.** In a test in a harbour (screenshot: start on a quay, buoys 1, 2 and 3 in a channel between quays), the computer boat did not go to the first buoy. It sailed past it, carried on south and wiggled about. It seemed to think the buoy was inside land. The player's boat reached all the buoys.

## Tasks

### T1. Make the sailing area small and real (UK only) (DATA PART DONE)
Done: OpenStreetMap land polygons (UK crop), UK box lat 49 to 61, lon -11 to 2.5 enforced in the API and the setup map, GSHHG removed. Still to do: the smaller maximum course size (`MAX_COURSE_DEG`), and T7/T8.
Goal: every course is somewhere you could go to in real life.
- Decide the area. Suggested: a UK bounding box, plus a margin for the Channel and the Irish Sea.
- Limit the setup map to it: `maxBounds`, a start view that is zoomed in, and a hint when you pan away.
- Reject points outside it in the API (`POST /api/races`, `/api/check-points`), with a clear message.
- Trim the world overview layer (`scripts/build_world_land.py`) to the UK, so the file is much smaller.
- Cut the largest allowed course from 1.5 degrees (about 90 nm) to something local, for example 0.3 to 0.5 degrees.
  Keep `MAX_COURSE_DEG` in `backend/main.py` and `frontend/src/setup/course.ts` in step, with tests.
- Consider a higher-resolution UK coastline later. GSHHG full is only about 100 to 200 m accurate, and a UK-only map is the case where OSM land polygons would be worth the download.
- Done when: you cannot place a point outside the UK, the default view is a local one, and a large course is refused.

### T2. Make stronger wind visibly darker (DONE)
Likely cause: the colour ramp is fixed at 0 to 30 kn, so a day with 5 to 10 kn across the area only moves through the palest part of it.
- Stretch the colour ramp over the wind range actually in the race area (with a sensible minimum span), or use a steeper ramp.
- Make the legend show the range in use, so the colours still mean something.
- Check it on a calm day and a windy day, and on a small course where the variation across the area is small.
- Done when: a difference of about 2 to 3 kn across the area is easy to see on screen.

### T3. (Later) Gusts
Not for now. Notes so the design stays open:
- Random gust patches that drift across the water **with the wind** (using the local wind vector).
- **Strength:** each patch gets a random wind speed **between the normal wind speed and the forecast gust speed** at that spot. It is never below the normal wind and never above the gust speed. The forecast already supplies both numbers (`WindField.at` returns the wind and the gust).
- Decide how a patch's strength is drawn (a uniform random value, or weighted towards the normal wind so the strongest gusts are rare), and whether it rises and fades as it passes.
- A gust must be the same for the player and the computer, so it needs a seeded random generator and one shared field, advanced in `Race`.
- Draw it on the map, so you can see it coming. The boat should feel it through the polar.
- Needs its own tests: patches move at the wind speed, are repeatable from a seed, are identical for both boats, and every gust speed stays between the normal wind and the gust speed.

### T4. Find out why the computer turns faster than the player (DONE: cause found by the user)
Cause: the arrow keys moved the steering target at a fixed 60 degrees per real second, not per game second, so at x10, x60 and x300 the player's target turned 6x to 30x too slowly in game time. Fixed: the key rate is now 12 degrees per game second times the time multiplier (`frontend/src/race/steer.ts`, tested). The dial drag was never affected. The physics gives both boats the same 6 degrees per second.
What the code says: both boats are `Boat` objects with the same `turn_rate` (6 degrees a second), so the physics should be equal. The difference must come from somewhere else.
- Investigate in this order:
  1. Confirm both boats really use the same turn rate when a race runs (log them).
  2. The player's target heading only reaches the server at up to 20 messages a second, and the player has to hold a key. The computer picks the exact heading instantly, so it can start a tack the moment it wants to. Check the lag between key press and the boat starting to turn.
  3. The drawn boat is smoothed for about 0.25 s, which makes the player's boat look slower to react.
  4. At higher time speeds, 6 degrees a second is simulated seconds, so a turn looks very different on screen.
- Fix whatever is found, then add a test that a player and a computer boat given the same heading change turn at the same rate.
- Consider showing the turn rate in the instruments, so it is obvious.
- Done when: given the same target heading change, both boats take the same time to turn, and the player never feels outpaced by input lag.

### T5. Merge the no-sail zone into the compass (and stop the panel scrolling) (DONE)
- Make the compass on the top right the steering dial: show the red no-sail wedge, the wind arrow, the boat's heading and the steering target on it, and let it be dragged to steer.
- Remove the separate dial from the left panel.
- The left panel must never scroll during a race: make it compact enough to fit, or give it a fixed layout, so a scroll gesture cannot move the dial out of view.
- Keep the compass readable on a phone (the bottom sheet layout hides it today).
- Done when: the no-sail zone is always on screen during a race, and scrolling cannot hide it.

### T6. Shrink the buoy rounding zone (DONE)
Today a buoy counts as rounded when the boat passes within 0.05 nm (about 90 m), and the finish uses 0.1 nm in `run_race`. On a small course that is a large part of every leg.
- Reduce the zone to something realistic for a yacht, for example 0.01 to 0.02 nm (about 20 to 40 m), and keep checking the **path** each step, so a fast boat cannot jump over it.
- Draw the zone as a ring around each buoy, so you can see what counts.
- Refuse courses where a leg is shorter than a few rounding zones.
- Update the tests that assume the old radius (`backend/tests/test_race.py`, `test_simulator.py`).
- Done when: you have to sail properly round each buoy, even on the smallest allowed course.

### T7. Keep drawing the sea and land past the race area
What the code does now: the race screen loads land only for the race box (`/api/races/{id}/coastline`), draws a dashed outline of the box (`area-line`), and the wind shading image covers only the box. Past it you see the plain background.
- Keep the box as the limit for wind (shading and streaks), since there is no forecast outside it. The simulation still stops a boat that leaves it.
- Load land beyond the box: reuse the 1 degree coastline tiles (`/api/coastline/tile/{lat}/{lon}`) for the tiles around the view, or the world overview layer when zoomed out.
- Draw the sea as the plain background colour outside the box, so the edge is only the end of the wind colours.
- Decide what the edge looks like. Options: soften the wind shading to fully transparent at the box edge, or keep a faint dashed line. Keep the "out of area" message for a boat that does leave.
- Done when: panning or following the boat past the box edge shows continuous sea and land, and only the wind colours and streaks stop.

### T8. Load the race area in small boxes, on demand
Today one box covers the whole course plus a margin (`AREA_MARGIN_DEG`, snapped to 0.1 degrees), and a boat that leaves it is stopped as `out_of_area`. Replace that with a grid of small boxes that are loaded as needed. This also gives T7 its land and sea past the edge.
- **The grid:** fixed cells on the existing 0.1 degree snap (or a bit bigger, for example 0.2), so every box has a stable cache key and nearby races share cached forecasts. Choose the box size and the "close to the edge" distance (for example a quarter of a box).
- **Start with** the boxes under the course. The course must still fit in a small number of boxes, which also limits how big a course can be (this overlaps with T1).
- **Load ahead:** when any boat is within the trigger distance of a box edge, fetch the neighbouring box (wind forecast from Open-Meteo, and the coastline tile). Load it in the background so the race loop never waits on the network. The live loop is already async, so a loader task can run beside it.
- **Unload:** drop a box once no boat, buoy or screen view needs it, with a little hysteresis so a boat sailing along the edge does not load and unload the same box over and over.
- **Wind lookup across boxes:** `WindField.at` works inside one box. It needs to pick the right box, or blend across a boundary, so the wind does not jump at the seam. A boat entering a box that has not loaded yet should be slowed or held, not stopped as out of area.
- **Failure:** if a box cannot be fetched (offline, API limit), keep the boat sailing with the last known wind, tell the player, and retry. Offline demo races keep working from the cache.
- **Be kind to Open-Meteo:** one request per box, cached for good, with a limit on how many load at once.
- **The frontend:** the wind shading and streaks follow the loaded boxes. The land and sea draw everywhere (T7).
- **Tests:** the right neighbours load near an edge and not in the middle; unused boxes are dropped; no thrashing along an edge; wind is continuous across a seam; a failed load does not end the race; two boats in different boxes both get wind.
- **Check first:** with a design pass (grilling and codebase-design), since this changes `wind.py`, `main.py`, `sessions.py` and `race.py` and decides how big a course can be.
- Done when: a boat can sail across box edges with no stop, no jump in the wind and no pause in the race, and boxes far behind it are unloaded.

### T9. Make the computer boat cope with harbours and buoys near land
Reproduced with a made-up harbour: a channel between two quays, three buoys, the computer boat alone, 3 hours of race time, wind 10 kn from 0, 90, 180 and 270 degrees. The script is `harbour_repro.py` in the session scratchpad (`C:/Users/benpp/AppData/Local/Temp/claude/2a863b70ee2781d8/26b69b90-48a4-46ff-b8e4-cb2312e589fe/scratchpad/`). It builds the land as two boxes and calls `Race` directly, so it is easy to turn into a proper test.
- **Result:** it fails almost everywhere. Of the 36 combinations (channel 0.15, 0.25 and 0.4 nm wide; buoy 0.02, 0.04 and 0.08 nm off the quay; four wind directions) only 3 finished. Every case with the buoy 0.02 nm from the quay rounded 0 buoys, and so did most with 0.04 nm, even in a 0.4 nm wide channel. So the cause is not just a narrow harbour.
- **Likely causes (not yet checked one by one):**
  1. `CLEARANCE_NM` in `backend/simulation/autopilot.py` is 0.05 nm (about 90 m). A buoy closer to land than that has every approach path blocked, so the boat avoids it. The fallback (ignore the clearance) only applies when every heading is blocked, which is rarely true in open water.
  2. The land check looks ahead along the path for at least 0.1 nm and 120 s, even when the buoy is nearer than that, so land beyond the buoy blocks the approach to it.
  3. The autopilot is greedy: it picks the best heading each second and has no route planning, so in a channel it cannot work out a way round a quay, and a boat that is beating gets blocked on one tack and ends up running away from the buoy.
  4. The new, smaller rounding zone (0.015 nm) is harder to hit than the old one (0.05 nm) when approaching along a quay.
- **Ideas:** stop the lookahead at the buoy; shrink the clearance near land and near the next buoy; treat a heading as blocked only if it really reaches land, unless there is a clear alternative that still makes progress; keep a short list of recent positions to detect a boat that is going round in circles and then ease off the clearance; consider a simple route planner for confined water.
- **Tests:** turn the reproduction into tests: the computer rounds every buoy in a channel for several widths, wind directions and buoy-to-quay gaps (down to 0.02 nm), with no groundings.
- Done when: in the reproduction the computer finishes in every case where a boat could sail it, and still finishes the Brixham demo with no groundings.

## Suggested order
T6 (done) then T5 (done) then T2 (done) then T4 (done) then T1 (the UK map, the biggest change). T7 and T8 (small boxes loaded on demand, and sea and land past the edge) belong together and overlap with T1, so plan them as one piece of work, after T4. T3 (gusts) is later.
