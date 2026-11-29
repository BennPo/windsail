# Overnight summary

Work is on the local branch `overnight` (not pushed). Review with `git log main..overnight` and `git diff main..overnight`, then merge when happy.

## Tasks (all committed, none reverted)
| Task | Commit message | Backend tests | Frontend tests |
|---|---|---|---|
| Baseline (OSM coast, wind colours) | Switch to OSM UK coastline and stretch wind colours | 235 | 49 |
| A1 steering | Put arrow-key steering back to one fixed speed | 235 | 49 |
| Leftovers | Tidy leftovers: API root, gitignore, old task file | 236 | 49 |
| T9 harbour autopilot | Fix computer boat in harbours: shorter lookahead | 277 | 49 |
| T7 map past area | Draw sea and land past the race area | 277 | 58 |
| T3 gusts | Add drifting gusts shared by both boats | 297 | 63 |
| Review | Fix errors found in overnight review | 301 | 63 |

Use `git log --oneline main..overnight` for hashes.

Final: 301 backend and 63 frontend tests pass. `npx tsc --noEmit` is clean and `npm run build` passes.

## Notes from the task reports
- **T9:** two extra autopilot changes beyond the spec (retry land check 60 s/30 s ahead in tight water at a 30% VMG threshold; drop the "no turn through blocked headings" rule when it leaves nothing to sail). All 36 harbour cases finish. The boat now goes closer to quays (clearance down to 0.01 nm). The 0.015 nm rounding radius is duplicated in `autopilot.py`.
- **T7:** old `/api/races/{id}/coastline` route and `api.coastline` client call are unused but left in place.
- **T3:** gusts cover about 4% of the water, so they barely change race times (Brixham moved 2 s). Raise density or patch size to make them matter. Each state message grows to about 30 KB. Not seen in a real browser by the task agent (the review agent saw no console errors).

## Review result (see `REVIEW.md`)
- **Fixed:** a course within 0.1 degree of the UK limit crashed the server with a 500 error. The race area is now clamped (test added). Stale README test counts corrected.
- **Not fixed (medium):** gap in the land between zoom 7 and about 8: simplified land is hidden from zoom 7 but detailed tiles only load when 16 or fewer are needed, so land stops at whole-degree lines. It affects the setup map and now the race map. Suggested fix: in `frontend/src/map/landTiles.ts`, fall back to simplified land whenever too many tiles are needed, or raise the switch zoom to 8.5-9.
- **Minor:** stale `TODO.md` text (old script path, "Suggested order" section); gust patches pop at x300; possible slowdowns on very large areas and slow machines from about 1,100 gust shapes redrawn 10 times a second (not measured).

## Needs you
- Decide how to fix the land gap at zoom 7-8.
- Optional: gust strength/density tuning; delete `data/shoreline/osm/land_polygons/` (noted in TODO.md).
- `data/` and `WindSail_MVP.md` were never committed.
