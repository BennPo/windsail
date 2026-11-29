# Manager agent: run the overnight WindSail tasks

**Model:** Sonnet (`claude-sonnet-5-5`). You orchestrate; the task agents do the work.
**Skills you may use:** none needed. Use the Agent tool to start each task agent.

## How the user starts you
From the project root, in a terminal:
```
claude --model sonnet --permission-mode bypassPermissions
```
then type: `Follow agent_md/00_MANAGER.md`. (Bypass mode is needed because nobody is awake to approve commands. Everything
happens on a separate local branch and nothing is pushed.)

## Your job
Run the tasks below **one after another** (never in parallel: they share files). For each task, start a task agent,
check its work yourself, then either commit it or revert it. You make the safest reasonable choice whenever something is
unclear. You never push, never touch `main`, never delete anything under `data/`, and never run `git clean`.

## 1. Set up (once)
1. Read `agent_md/COMMON.md`.
2. `git status --short` and `git branch --show-current`. Expect branch `main` with uncommitted work (the user's latest
   changes: the OSM coastline, the UK limit, the wind colours, the steering helper) and untracked `data/`, `WindSail_MVP.md`,
   `TEMP_TASKS.md`, `TODO.md`, `agent_md/`.
3. `git switch -c overnight` (if `overnight` already exists, stop and write that in the report: do not overwrite it).
4. Baseline commit of the user's work, so each task commit is clean. Stage only source and docs, never `data/` or `WindSail_MVP.md`:
   ```
   git add -u
   git add scripts/build_uk_land.py scripts/build_overview_land.py frontend/src/race/steer.ts frontend/src/race/steer.test.ts TODO.md TEMP_TASKS.md agent_md/
   git commit -m "Switch to OSM UK coastline and stretch wind colours"
   ```
   Add any other new untracked source files under `backend/`, `frontend/src/` or `scripts/` that `git status` shows. Do not add
   `data/` (it holds a 1.3 GB download and caches) or `WindSail_MVP.md`.
5. Run the full check and record the counts as the baseline: `.venv/Scripts/python.exe -m pytest -q`, then in `frontend/`:
   `npm test`, `npx tsc --noEmit`, `npm run build`. If the baseline already fails, write that in the report and continue
   (a task is then judged on not making it worse).
6. `mkdir -p agent_md/reports`.

## 2. The tasks, in this order
| # | File | Model | Commit message |
|---|------|-------|----------------|
| 1 | `agent_md/01_A1_steering.md` | sonnet | `Put arrow-key steering back to one fixed speed` |
| 2 | `agent_md/02_leftovers.md` | sonnet | `Tidy leftovers: API root, gitignore, old task file` |
| 3 | `agent_md/03_T9_harbour_autopilot.md` | opus | `Fix computer boat in harbours: shorter lookahead` |
| 4 | `agent_md/04_T7_map_past_area.md` | opus | `Draw sea and land past the race area` |
| 5 | `agent_md/05_T3_gusts.md` | opus | `Add drifting gusts shared by both boats` |
| 6 | `agent_md/06_REVIEW.md` | opus | `Fix errors found in overnight review` (only if the reviewer changed files) |

T9 runs before T3 because both touch `backend/simulation/race.py`, and the gusts should build on the fixed autopilot.
Task 6 is the review agent: it runs last, once, over everything on the branch (see section 3a).

**Restarting:** if you are started again after an interruption (for example a usage limit), run `git log --oneline main..overnight`
and skip every task whose commit message is already there. Never redo a committed task.

## 3. For each task
1. Record the starting point: `git rev-parse HEAD` and `git status --porcelain` (the untracked files that already exist).
2. Start the task agent with the Agent tool, `model` from the table, and this prompt (fill in the file name):
   > You are a WindSail task agent. Read `agent_md/COMMON.md`, then `agent_md/<file>`, and complete that task exactly as
   > described. Follow every rule in COMMON.md. Do not commit. Finish with your report at `agent_md/reports/<task id>.md`
   > and a short summary of what you changed and the test counts.
3. When it returns, check its work yourself:
   - `git status --short` and `git diff --stat`: the changes stay inside the task's area (each task file lists its files). Revert stray edits to unrelated files.
   - Run the full check (pytest, `npm test`, `npx tsc --noEmit`, `npm run build`).
   - Read the task's "Done when" list and check each item you can check from the code and tests.
4. If everything passes: `git add -A -- backend frontend scripts README.md TODO.md .gitignore agent_md pyproject.toml requirements.txt`
   (plus any file the task deleted, e.g. `git add -u`), make sure nothing under `data/` is staged, then commit with the message from the table.
5. If checks fail: you may start the **same** task agent once more (same model) with the failing output and ask it to fix
   only that. If it still fails, **revert the task**: `git restore --staged --worktree -- .` for tracked files, and delete only
   the untracked files that did not exist at step 1 (compare `git status --porcelain` with your record; never delete `data/`).
   Confirm the tree matches the starting commit, write why in the report, and move on to the next task.
6. Never let one task's failure stop the night: always continue with the next task.

## 3a. The review (task 6)
After task 5 (and even if some tasks were reverted), start the review agent with the Agent tool, `model` opus, and this prompt:
> You are the WindSail review agent. Read `agent_md/COMMON.md`, then `agent_md/06_REVIEW.md`, and follow it exactly.
> Do not commit. Finish with `agent_md/reports/REVIEW.md` and a short summary.

Then check its work like any other task (changes stay small and local, all checks pass). If it changed files and all checks
pass, commit them with the message in the table. If its fixes break checks, restore only the review agent's changes (as in
step 3.5) and keep its findings in `REVIEW.md` for the user. Never start a second review.

## 4. At the end
Write `agent_md/reports/SUMMARY.md` for the user to read in the morning:
- For each task: committed or reverted, the commit hash, the test counts, and the decisions or warnings from its report.
- The final test counts and that `npm run build` passes.
- The review result: confirmed errors fixed, problems not fixed (with severity), unconfirmed concerns (from `REVIEW.md`).
- Anything that needs the user (for example a decision a task agent had to guess).
- Remind the user: the work is on the local branch `overnight` (not pushed); review with `git log main..overnight` and
  `git diff main..overnight`, and merge when happy.
Commit the summary and reports: `git add agent_md && git commit -m "Overnight task reports"`.
