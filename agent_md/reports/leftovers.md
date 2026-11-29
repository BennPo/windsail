# Report: leftovers

Changed:
- `backend/main.py`: `GET /` returns name, `/docs` link and a hint about `npm run dev` in `frontend/`.
- `backend/tests/test_api.py`: new test for it (written first, seen failing).
- `.gitignore`: removed the `test/` line and its comment.
- `pyproject.toml`: now lists every package in `requirements.txt` (added openmeteo-sdk, shapely, pyshp, fastapi, uvicorn[standard], pytest, httpx) with `>=` the pinned versions. All third-party imports in backend/scripts are covered (pydantic and starlette come with fastapi).
- `uv.lock`: refreshed with `uv lock` (uv 0.8.14 exists). `.venv` untouched.
- `TEMP_TASKS.md` deleted. Every unfinished item (T1 rest, T3, T7, T8, T9, T4 reopened) was already in `TODO.md`, so nothing was copied. First paragraph of `TODO.md` now says older details are in git history. "Small leftovers" items marked DONE; the `land_polygons/` line is left for the user.
- `README.md`: backend test count 235 -> 236 (no route list, so `GET /` not mentioned).

Tests: backend 236 passed; frontend 49 passed; `tsc --noEmit` clean; `npm run build` ok (chunk size warning only).
Note: there was no stray root `main.py`. `uv lock` needed network for the package index (not data download).
