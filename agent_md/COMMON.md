# Shared context for every WindSail task agent (read this first)

## The project
WindSail is a hackathon sailing simulator. You sail a real boat (an ORC polar) through real forecast wind (Open-Meteo) on
a real coastline (OpenStreetMap land polygons, UK only) against a computer sailor (a greedy VMG autopilot).
- `backend/` is Python 3.13: FastAPI (`main.py`, `sessions.py`, `schemas.py`) and the simulation in `backend/simulation/`:
  `boat.py` (polar, boat dynamics: 6 degrees/s turn rate, speed lag), `controls.py` (geometry helpers), `wind.py`
  (`WindField.at(epoch, lat, lon) -> (wind_from, wind_kn, gust_kn)`, `constant_wind(from, kn)`), `coastline.py`
  (`Coastline`, 1 degree tiles from `data/shoreline/osm/uk_land.shp`, `UK_BBOX`), `autopilot.py` (`score_headings`, `Autopilot`),
  `race.py` (`Race`: fixed 1 s physics, marks rounded within `ROUND_RADIUS_NM` = 0.015 nm by path check), `simulator.py` (`run_race`).
- `frontend/` is React 19, Vite, TypeScript (strict, `erasableSyntaxOnly`, `verbatimModuleSyntax`) and MapLibre GL.
  The race screen is `frontend/src/race/RaceScreen.tsx`; map helpers are in `frontend/src/map/`.
- The live race runs over a websocket: the server advances the race and pushes `{"type": "state", ...race.snapshot(), "tracks", "scale", "paused"}` about 10 times a second (`backend/sessions.py`).
- Plans and background: `TODO.md` (the task list), `README.md`, `WindSail_MVP.md`.

## Environment
- Windows 11. The Bash tool is Git Bash; PowerShell is also available. Use forward slashes.
- Python: `.venv/Scripts/python.exe`. Run backend tests from the project root: `.venv/Scripts/python.exe -m pytest -q`
  (pytest.ini sets `pythonpath = backend`, so tests import `simulation.*` and `main`).
- Frontend, from `frontend/`: `npm test` (vitest), `npx tsc --noEmit`, `npm run build`.
- When Python reads or writes text files, always pass `encoding="utf-8"` (the default on this machine is cp1252).
- Long heredocs with unusual characters can break in Git Bash. Use the Write and Edit tools for file content.
- Do not start, stop or kill any server on ports 8010, 5173 or 5180 (the user may have their own running). If you need
  a server for a check, use other ports (for example API 8020, Vite 5190) and stop it when done.
- No network is needed. Never download data. The wind cache in `data/weather/` and land data in `data/shoreline/` already exist.

## Rules for every task
1. Work only on your task. Do not refactor or "improve" other areas. Do not touch `data/`, `WindSail_MVP.md`, `agent_md/` (except your own report) or another task's files.
2. Test first (the `mattpocock-skills:tdd` skill): one failing test, then the code to pass it, then the next. Tests check
   behaviour through public interfaces (`Race`, `score_headings`, `Coastline`, the API, exported TS functions), never internals.
3. Keep the existing tests passing. If an existing test encodes behaviour your task deliberately changes, update it and say why in your report.
4. Match the existing code style: short docstrings, plain English comments, no new dependencies unless the task says so.
5. Never delete data or large files. Never run `git clean`. Never commit, push or switch branches: the manager does git.
6. When a decision is not covered by your task file, take the safest reasonable choice and write it down.
7. Finish with a report at `agent_md/reports/<your task id>.md`: what you changed (files), the decisions you made, test
   results (counts), anything unfinished or worth a human look. Keep it short.
8. Done means: all backend tests pass, `npm test`, `npx tsc --noEmit` and `npm run build` pass, and the task's own "Done when" list is met.
