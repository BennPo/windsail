# REVIEW report: the overnight branch

I reviewed `main..overnight`: 6 commits (baseline, A1, leftovers, T9, T7, T3). None were reverted. `SUMMARY.md` does not exist yet because the manager writes it after this review. I read every per-task report.

## Check counts (fresh, after my fixes)
- Backend `pytest -q`: **301 passed**. Before my fixes it was 297 passed; I added 4 tests.
- Frontend: `npm test` **63 passed**, `npx tsc --noEmit` clean, `npm run build` OK. The only warning is the existing one about chunk size.
- `agent_md/harbour_repro.py`: **36/36** cases round 3/3 buoys (18 s).
- Brixham 4 h race, computer only, real coastline and wind:

  | | Finished | Elapsed | Tacks | Groundings | Wall time |
  |---|---|---|---|---|---|
  | No gusts | yes | 10,094 s | 5 | 0 | 2.9 s |
  | Gusts (seed 12345) | yes | 10,092 s | 5 | 0 | 8.4 s |

  Both are under the limits (10 s and 15 s). About 378 patches were alive at the end.

## Spec items
**A1 (steering)**
- Met: 60 degrees per real second, 15 with Shift.
- Met: no time scale in `steer.ts` or in its call (`RaceScreen.tsx:191`).
- Met: checks pass and the report is written.

**Leftovers**
- Met: `GET /` returns the friendly JSON, and it is tested.
- Met: `.gitignore` has no `test/` line.
- Met: `pyproject.toml` lists the same packages as `requirements.txt`.
- Met: `TEMP_TASKS.md` is gone, and its open items are in `TODO.md`.
- Met: checks pass and the report is written.

**T9 (harbour autopilot)**
- Met: all 36 cases pass, with 0 groundings.
- Met: Brixham finishes with 0 groundings.
- Met: no route planner. The extras beyond the task file are two small tweaks inside `score_headings`, and the report explains them.
- Met: tests pass and the report is written.

**T7 (map past the area)**
- **Partly met:** "Panning or zooming out past the box shows continuous sea and land." This is true at zoom < 7 (overview land) and at zoom ≥ 8 to 9 (tiles), but not between them. See problem 1 below.
- Met: there is no dashed box.
- Met: the wind shading and the streaks fade at the edge. I checked this in a browser.
- Met: the setup screen behaves as before. It also has the gap from problem 1, which was there before T7.
- Met: the simulation is unchanged.
- Met: there are new tests for the tile keys and for the edge alpha.
- Met: the report is written.

**T3 (gusts)**
- Met: gusts drift with the wind, last 1 to 3 minutes, are 200 to 600 m across and come about one per square nm. I read the code: the spawn rate and the start-up fill follow Little's law, and the drift uses the same flat-earth step as `update_position`.
- Met: the felt speed is clamped to [wind, gust] at the boat. Both boats use one shared field.
- Met: x1 == x300, and the same seed gives the same race. Only `step()` and `__init__` draw random numbers, and the seed comes from `zlib.crc32` of the race id, so it is stable from one process to the next.
- Met: gusts show as darker patches under the land. In the browser the layer order is `sea, wind, gusts, overview-fill, …, boats`.
- Met: tests and the build pass, and the report is written.

## Confirmed errors, fixed (test first)
1. **Creating a race near the edge of the UK area crashed with a 500.** This came from the baseline (UK limit).
   - The course points must lie inside `UK_BBOX`, but the race area adds a 0.1 degree margin. So a course within 0.1 degree of an edge got a bbox past the limit, and `Coastline.for_region` raised `ValueError`. `create_race` only catches `FileNotFoundError`/`OSError`, so the user got a 500.
   - I reproduced it at all four edges with the real `Coastline.for_region`: for example start (49.05, -5.0), start (60.95, -1.0), and points at lon 2.45 or -10.95.
   - **Fix:** `backend/main.py:125` clamps the race area to `UK_BBOX` after snapping. `UK_BBOX` is on the 0.1 grid, so the cache keys stay tidy.
   - **Test:** `test_a_course_by_the_edge_of_the_uk_area_gets_a_race_area_inside_it` in `backend/tests/test_api.py`, with 4 cases. It failed before the fix and passes after.
   - The repro script now returns 200 for all four.
2. **Leftovers (docs and comments only):**
   - `README.md` test counts went from 236/49 to 301/63.
   - In `backend/tests/test_api.py`, a stray `# 0.02 nm from the start` comment had ended up on the wrong parametrize row. I moved it back.

## Problems found, not fixed
1. **Important: between zoom 7 and about 8 the land has holes with straight edges (T7, `frontend/src/map/landTiles.ts:29-41`).**
   - The overview land is hidden from zoom 7 (`maxzoom: detailMinZoom`). Detail tiles only load when the view covers 16 tiles or fewer.
   - On a 1600×1000 window at zoom 7.2, the view covers 36 tiles. `tilesForView` returns `null`, so nothing loads and only tiles cached earlier show. The land stops at whole-degree lines.
   - Screenshot: `C:\Users\benpp\AppData\Local\Temp\claude\2a863b70ee2781d8\52f02581-d873-4f9a-8120-2077e8cfe752\scratchpad\shots\8-z7.2-north.png`.
   - The setup screen had the same logic before T7. The race map is new to it, because it used to draw the whole race coastline.
   - I did not fix it because it changes how the land loader hands over between overview and detail (T7's design, and the setup screen behaviour).
   - **Suggested fix:** in `attachLand`, choose overview or detail by tile count instead of by zoom. Show the overview layers whenever `tilesForView` gives `null` (with `setLayoutProperty(..., 'visibility')`), and the detail layers otherwise. The simpler option is to raise `detailMinZoom` to 8.5 or 9.
2. **Minor: unused code.**
   - `api.coastline` (`frontend/src/api/client.ts:50`) and `GET /api/races/{id}/coastline` are no longer used by the UI. T7 already reported this.
3. **Minor: stale `TODO.md` text.**
   - Line 40 still points at `harbour_repro.py` in an old session scratchpad (it is now `agent_md/harbour_repro.py`).
   - The "Suggested order" section (line 59) still lists A1, T9, T7 and T3, which are now done.
4. **Minor: gust blobs at x300.** A patch lives 60 to 180 s of race time, which is 0.2 to 0.6 s of real time at x300. So at x300 the blobs pop in and out between state messages. This is cosmetic.
5. **Minor (seen, existed before):** wind streaks draw over land inside the box, because the canvas sits above the map. T7 already noted this.

## Unconfirmed concerns (no code changed)
- **T9 clearance buffers.** T9 can add up to 8 more clearance values, each with its own buffered copy of the area's land. Each is built on the first leg that needs it, inside the live loop. On Brixham one buffer takes 0.1 to 0.3 s. On a 1.5 degree area with detailed OSM land it may cause a short stall mid-race. I did not measure a big area, because that would build new tiles under `data/`.
- **Gust redraw load.** About 1,100 to 1,200 polygons (25 points each) go to `setData` about 10 times a second. In headless Chrome there were no errors, but I did not profile a slow machine. The state message is about 30 KB.

## Notes
- **Visual check** (headless Chrome over CDP, API on 8020, Vite on 5190, both stopped afterwards; the user's 8010/5173/5180 were not touched):
  - The Brixham race layer order is correct.
  - Gusts show as soft rings under the land.
  - The wind fade has no hard line.
  - The compass/dial and legend panels render.
  - The overview land at zoom 6.5 is fine.
  - The console showed no errors or exceptions.
- **Files I created under `data/`.** Running my edge repro with the real `Coastline.for_region` built 6 tile-cache files in `data/shoreline/cache/tiles/`: `osm_52_-11`, `osm_53_-11`, `osm_54_2`, `osm_55_2`, `osm_60_-1` and `osm_60_-2`. They are normal derived cache files, the same as the app builds on first use. I left them in place (nothing deleted). They are untracked.
- I committed nothing. Changed files: `backend/main.py`, `backend/tests/test_api.py`, `README.md`.

## What to look at first
1. The land gap at zoom 7 to 8 (problem 1). It is the one visible regression in the race map.
2. The edge-of-UK fix in `backend/main.py:125`. A course right by the limit now gets a smaller margin on that side, instead of an error.
3. Decide whether gusts should matter more. At density 1 they change the Brixham time by only 2 s (T3's note).
