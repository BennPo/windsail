# Task T7: keep drawing the sea and land past the race area

**Model:** Opus. **Skills:** `mattpocock-skills:tdd` (for the pure helpers), `mattpocock-skills:codebase-design` (one shared
tile loader, not two copies), `design-taste-frontend` (only its app-relevant rules: existing tokens, no new colours, nothing
violet, reduced motion respected; ignore its landing-page workflow, gate and scripts). **Task id for the report:** `T7`.
Read `agent_md/COMMON.md` first.

## The problem and the decision
During a race the map stops at the race box (the "bbox": the course plus a 0.1 degree margin, snapped to 0.1 degrees). Past it
the land stops, a dashed outline of the box shows, and the wind shading ends with a hard edge. This is distracting.
**Decision:** keep drawing the sea and the land everywhere (inside the UK area). Only the wind shading and the wind streaks
stop at the box, and the wind shading must **fade out softly** towards the box edge (not a hard edge, no dashed line).
The simulation does not change: a boat that leaves the box still stops as `out_of_area` (the wind data ends there).
Out of scope: loading more wind or growing the box (that is T8, the user will do it). Do not change the backend except if a
tiny change is unavoidable (it should not be).

## The code today
- `frontend/src/race/RaceScreen.tsx`, the map effect (about lines 75 to 120):
  - `createMap(container, centre, 10)` (no `maxBounds` on the race map; keep it that way).
  - `shading.current = new WindShading(map, race.bbox)` (an image source covering exactly the bbox, under the land).
  - `addLandLayers(map, 'land')`, then later `api.coastline(race.race_id)` fills it, with an edge predicate that drops the
    outline segments lying on the bbox sides.
  - `map.addSource('area', ...)` and the `area-line` layer: the dashed box outline. **Remove both.**
  - `new WindStreaks(map, container)`.
- `frontend/src/setup/SetupScreen.tsx` `loadDetail(map)` (about line 83): loads the 1 degree land tiles that cover the view
  with `api.tile(lat, lon)` once zoomed in to `DETAIL_MIN_ZOOM` (7), at most `MAX_TILES_PER_VIEW` (16) tiles, caching them
  in a `Map`, and calls `setLand(map, 'detail', features, onTileEdge)`. It also shows the simplified `api.overviewLand()`
  below zoom 7 (`addLandLayers(map, 'overview', { maxzoom: DETAIL_MIN_ZOOM })`).
- `frontend/src/map/coast.ts`: `onTileEdge` drops outline segments lying on whole-degree lines (tile clip edges); `coastLines`.
- `frontend/src/map/createMap.ts`: `createMap`, `addLandLayers`, `setLand`, `setGeoJSON`, `EMPTY`.
- `frontend/src/map/windShading.ts`: `WindShading.update(grid)` paints one pixel per grid cell (alpha 255 everywhere) and
  returns the colour range; `windColour`, `windRange`.
- `frontend/src/map/windStreaks.ts`: particles spawn only inside the bbox ∩ view and die outside it (`wind()` returns null).
- The API serves tiles at `GET /api/coastline/tile/{lat}/{lon}` (empty outside the UK area) and the overview at `GET /api/overview-land`.

## Steps
1. **One shared land loader** (codebase-design). Move the tile loading out of `SetupScreen.tsx` into a small module,
   for example `frontend/src/map/landTiles.ts`, exporting something like
   `attachLand(map, { detailMinZoom = 7, maxTiles = 16 })` which adds the `overview` and `detail` land layers, loads the
   overview once, loads the tiles covering the view on `load` and `moveend`, and returns a cleanup function. The pure part
   (which tile keys cover a view, and whether there are too many) must be an exported function with vitest tests first, for
   example `tilesForView(bounds, maxTiles)` returning `[lat, lon]` pairs or `null` when there are too many: tests for a view
   inside one tile, across four tiles, across negative longitudes (floor, not truncation: -3.2 is tile -4), and too many.
   Make `SetupScreen.tsx` use it, with the same behaviour as before (check the setup map still shows the overview zoomed out
   and the detailed tiles zoomed in).
2. **Race map land everywhere.** In `RaceScreen.tsx`, replace the `land` layer fed from `api.coastline(...)` with
   `attachLand(map)`, so land draws past the bbox at every zoom. Keep the race's own coastline request only if something
   else uses it (nothing on screen should). The land layers must sit **above** the wind shading (as now: add the wind shading
   first, then the land) and below tracks, boats and the buoy rings (check the layer order after your change).
3. **Remove the dashed area outline** (`area` source and `area-line` layer).
4. **Soft edge for the wind shading.** In `WindShading.update`, set each pixel's alpha so it is fully opaque inside and
   fades to 0 over the outer band of the grid: for example the outer 15% of the grid on each side, with a smooth ramp
   (smoothstep). Put the alpha rule in a small exported pure function (for example `edgeAlpha(ix, iy, nx, ny, band)`
   returning 0..1) with vitest tests first: 1 in the middle, 0 on the outermost cells, increasing monotonically inward,
   symmetric. Keep the raster layer's `raster-opacity` as it is. The map resamples linearly, so the fade will look smooth.
   The colours inside the box must not change (the existing `windColour` and `windRange` tests keep passing).
5. **Streaks fade at the edge too.** In `windStreaks.ts`, make streaks fade out as they approach the bbox edge using the
   same band and `edgeAlpha`-style rule (scale the stroke alpha), instead of stopping with a hard line. They still spawn
   and live only inside the box. Respect reduced motion as today (no change needed there).
6. **Camera.** The "Whole course" and follow camera keep working. Panning past the box shows sea and land.
7. Update `README.md` only if it describes the race area outline. Update `TODO.md`: mark T7 done with one line.
8. Run all checks. If you can, do a quick visual check: run the API on port 8020 (`cd backend && ../.venv/Scripts/python.exe -m uvicorn main:app --port 8020`)
   and Vite on 5190 with `VITE_API_TARGET=http://127.0.0.1:8020 npm run dev -- --port 5190 --strictPort`, start the Brixham
   demo, zoom out and pan past the box. Stop both servers afterwards. If you cannot get a browser, say so in the report (do not install anything).

## Files
`frontend/src/map/landTiles.ts` (new) and its tests (in `frontend/src/map/map.test.ts` or a new `landTiles.test.ts`),
`frontend/src/setup/SetupScreen.tsx`, `frontend/src/race/RaceScreen.tsx`, `frontend/src/map/windShading.ts`,
`frontend/src/map/windStreaks.ts`, `TODO.md`.

## Done when
- In a race, panning or zooming out past the race box shows continuous sea and land (overview land when zoomed out,
  detailed tiles when zoomed in), with no dashed box line.
- The wind shading fades softly to nothing at the box edge, and the streaks fade there too.
- The setup screen behaves as before. The simulation is unchanged. All checks pass (new tests for the tile keys and the
  edge alpha). Report written.
