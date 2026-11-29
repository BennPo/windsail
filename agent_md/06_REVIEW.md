# Review agent: check all the overnight work for errors

**Model:** Opus (finding real bugs needs the stronger model; this runs once, after all tasks). **Task id for the report:** `REVIEW`.
**Skills:** `mattpocock-skills:code-review` (review along two axes: standards and spec), `mattpocock-skills:diagnosing-bugs`
(to confirm a suspected bug before touching code), `mattpocock-skills:tdd` (a failing test before any fix),
`design-taste-frontend` (only its app-relevant rules for the UI changes: tokens, contrast, 44 px targets, no violet, reduced motion).
Read `agent_md/COMMON.md` first.

## What to review
Everything committed on the branch `overnight` since `main`:
`git log --oneline main..overnight` and `git diff main..overnight -- backend frontend scripts README.md TODO.md .gitignore pyproject.toml requirements.txt`
(ignore `data/` and `agent_md/`). The commits are: the baseline (OSM coastline, UK limit, wind colours), A1 steering, leftovers,
T9 harbour autopilot, T7 map past the race area, T3 gusts. Some may be missing if the manager reverted them: check
`agent_md/reports/SUMMARY.md` and the per-task reports in `agent_md/reports/` first, and review what was reported as
reverted only to confirm the tree is clean of its leftovers.

## Steps
1. **Run everything fresh:** `.venv/Scripts/python.exe -m pytest -q`; in `frontend/`: `npm test`, `npx tsc --noEmit`, `npm run build`.
   Record the counts. Run the Brixham check from `agent_md/03_T9_harbour_autopilot.md` step 7 and `agent_md/harbour_repro.py`.
2. **Read each task's spec** (`agent_md/01_...` to `05_...`) and compare the diff with its "Done when" list, item by item.
   Mark each item met, not met, or not verifiable.
3. **Hunt for real errors** in the diff, in this order of priority:
   - Wrong behaviour: off-by-one, sign or unit mistakes (degrees vs radians, nm vs degrees, lat/lon order, east-west scaling
     by cos(latitude)), wrong comparisons, mutable state shared between races, determinism broken (anything random outside
     the seeded generator; ×1 vs ×300 giving different races).
   - Crashes: None/undefined access, empty arrays (`Math.min(...[])`, `min()` of an empty list), divide by zero, a boat
     outside the data area, a missing gust list in old state messages, a tile outside the UK, websocket messages the
     frontend does not expect.
   - Resource problems: per-frame allocations, listeners or map layers/sources added twice or never removed (React effect
     cleanups, `map.remove()`), tile loading that repeats or never stops, simulation steps that got slow (time a 4 h
     Brixham race: it should be under ~15 s).
   - Tests that cannot fail (they recompute the expected value the way the code does), tests that depend on the clock or the
     network, tests that were weakened to pass.
   - Leftovers: debug prints, instrumentation from T9, unused files or exports, stale comments, README or TODO text that no longer matches.
   - Security and data: nothing under `data/` committed, no secrets, no network calls added.
4. **Confirm before fixing.** For each suspected problem, write a failing test or a short script that shows it
   (diagnosing-bugs). If you cannot reproduce it, do not change code: list it as "unconfirmed" in the report.
5. **Fix only confirmed, small, local errors**, test first, keeping each fix minimal. Do not refactor, restyle, add features
   or redo a task's design. If a fix would be large or risky, do not make it: describe it in the report with a suggested fix.
6. **Visual check of the UI changes if you can** (T7 and T3): run the API on port 8020 and Vite on 5190 (see T7 step 8), start
   the Brixham demo, and look for obvious breakage (layers in the wrong order, gusts above the land, the wind fade, the
   compass/dial panel). Use the headless browser tooling only if it is already available; do not install anything. If you
   cannot, say so. Stop the servers afterwards.
7. Re-run all checks after any fix.
8. **Write `agent_md/reports/REVIEW.md`:** the check counts; each spec item met/not met; confirmed errors found and fixed
   (with the test that proves each); problems found but not fixed (with severity: important / minor); unconfirmed concerns;
   and a short "what to look at first" list for the user. Be specific (file and line) and honest: if the work is clean, say so
   and do not invent problems.

## Rules specific to review
- Do not commit. The manager commits your fixes as one commit.
- Do not touch other tasks' specs or the reports of other agents.
- Do not delete anything under `data/`. Do not start servers on ports 8010, 5173 or 5180.

## Done when
- Every task's "Done when" list is checked, every confirmed error is fixed with a test (or listed as not fixed with a reason),
  all checks pass, and `agent_md/reports/REVIEW.md` is written.
