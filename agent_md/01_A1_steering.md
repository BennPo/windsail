# Task A1: put arrow-key steering back to one fixed speed

**Model:** Sonnet. **Skills:** `mattpocock-skills:tdd`. **Task id for the report:** `A1`.
Read `agent_md/COMMON.md` first.

## Why
Earlier, holding an arrow key turned the steering target at a fixed 60 degrees per **real** second (15 with Shift).
To stop the computer seeming to turn faster at high time speeds, this was changed so the rate scales with the time
speed (`frontend/src/race/steer.ts`: 12 degrees per **game** second times the time multiplier). In play, at ×60 and ×300
the target now spins far too fast to control. The user has decided: **go back exactly to how it was**, one speed for all
time speeds. They accept that at ×10 and above the computer may again seem to turn faster than the player. Do not try to
fix that (it is noted as T4 in `TODO.md`).

## Files
- `frontend/src/race/steer.ts`, `frontend/src/race/steer.test.ts`, `frontend/src/race/RaceScreen.tsx` (the key loop, about line 180: `keySteerStep(s.scale, keys.current.has('shift'), dt)`), `TODO.md`, `README.md` (only if it mentions steering rates).

## Steps
1. Read `steer.ts`, `steer.test.ts` and the frame loop in `RaceScreen.tsx` that calls `keySteerStep`.
2. Rewrite the tests in `steer.test.ts` first (they should fail against the current code):
   - holding a key for one real second turns the target 60 degrees;
   - with Shift it is 15 degrees per real second;
   - the step is proportional to the real time held (for example 0.5 s gives 30 degrees);
   - the function takes no time-speed argument at all (the step for a given real time is the same at every speed). Express this
     by the function signature `keySteerStep(fine: boolean, realSeconds: number)`.
3. Change `steer.ts`: `STEER_RATE = 60` degrees per real second, `keySteerStep(fine, realSeconds) = STEER_RATE * (fine ? 0.25 : 1) * realSeconds`.
   Update its doc comment: the rate is per real second, the same at every time speed, on purpose (link the reason above in one sentence).
4. Change the call in `RaceScreen.tsx` to `keySteerStep(keys.current.has('shift'), dt)`. Nothing else in the loop changes
   (keep the `!s.done && !s.paused` guard and `steerTo`).
5. `TODO.md`: mark A1 done in one line under its heading. Leave T4 as it is.
6. Run `npm test`, `npx tsc --noEmit`, `npm run build` in `frontend/`, and the backend tests (they should be unaffected).

## Done when
- At every time speed, holding an arrow key turns the steering target 60 degrees per real second (15 with Shift).
- No reference to the time scale remains in the steering helper or its call.
- All checks pass. Report written to `agent_md/reports/A1.md`.
