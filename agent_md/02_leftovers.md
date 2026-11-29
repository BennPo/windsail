# Task L: small leftovers

**Model:** Sonnet. **Skills:** `mattpocock-skills:tdd` (for the API root test). **Task id for the report:** `leftovers`.
Read `agent_md/COMMON.md` first.

## Files
`backend/main.py`, `backend/tests/test_api.py`, `.gitignore`, `pyproject.toml`, `requirements.txt` (read only unless told), `TEMP_TASKS.md` (delete), `TODO.md`, `README.md`.

## Steps
1. **A friendly API root.** `GET /` on the API returns 404 today. Test first in `backend/tests/test_api.py` (use the
   `client` fixture): `GET /` returns 200 with JSON containing `"name": "WindSail API"` and a `"docs": "/docs"` link and a
   one-line `"hint"` saying the app is the frontend (run `npm run dev` in `frontend/`). Then add the route in `create_app`
   in `backend/main.py`, next to the other reference routes. Keep it tiny.
2. **`.gitignore`.** Remove the `test/` line and its comment `# Raw shoreline downloads (large; see README for sources)`
   (the `test/` folder no longer exists and the shoreline data is now under `data/shoreline/osm/`, which has its own
   entry). Do not remove any other line.
3. **`pyproject.toml` and `uv.lock` vs `requirements.txt`.** The user decided to keep both. Compare the dependency list
   in `pyproject.toml` with `requirements.txt`. Make `pyproject.toml` list the same packages as `requirements.txt` (add
   missing ones with the same version constraints; do not remove a package that the code imports). Check the code imports
   (`grep -rn "^import\|^from" backend scripts`) to be sure every third-party package used is listed in both files.
   If the `uv` command exists (`uv --version`), run `uv lock` to refresh `uv.lock`; if it does not, leave `uv.lock` alone
   and say so in the report. Do not install or upgrade anything in `.venv`.
4. **Delete `TEMP_TASKS.md`.** First check that every unfinished item in it appears in `TODO.md` (T1 rest, T3, T7, T8, T9,
   T4 reopened). If something is missing, copy it into `TODO.md` under "B. Older tasks that are not finished". Then delete
   `TEMP_TASKS.md` and replace the mention of it in the first paragraph of `TODO.md` with "older details are in git history".
5. **Do not delete** `data/shoreline/osm/land_polygons/` (the user will do it). Leave its line in `TODO.md`.
6. In `TODO.md`, under "Small leftovers from earlier", mark the items you did as done (one short line each).
7. `README.md`: update the backend test count in the Tests section to the new number. Mention `GET /` only if the README
   lists API routes (it does not need a new section).
8. Run all checks.

## Done when
- `GET /` returns the friendly JSON (tested). `.gitignore` has no `test/` line. `pyproject.toml` and `requirements.txt`
  list the same packages. `TEMP_TASKS.md` is gone and nothing in it is lost. All checks pass. Report written.
