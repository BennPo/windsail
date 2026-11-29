"""In-memory race sessions: one process, one race per id. Fine for a demo; not for several workers."""
import asyncio
import json
import math
import time
import uuid
import zlib
from collections import OrderedDict

from simulation.gusts import GustField
from simulation.race import Race

MAX_SESSIONS = 20            # the oldest session is dropped beyond this
SPEEDS = (1, 10, 60, 300)    # simulated seconds per real second the client may ask for
MAX_WALL_STEP = 0.5          # longest real-time gap one tick may simulate (after a stall, don't jump ahead)


class RaceSession:
    """A race plus everything needed to describe it to a client and to start it again."""

    def __init__(self, race_id, boat_id, start, marks, opponent, start_epoch, bbox, wind, coastline):
        self.id, self.boat_id, self.opponent = race_id, boat_id, opponent
        self.start, self.marks, self.start_epoch, self.bbox = start, marks, start_epoch, bbox
        self.wind, self.coastline = wind, coastline
        self.scale, self.paused, self.token = 1, False, 0    # token: the live connection that owns the clock
        self.race = self._new_race()

    def _new_race(self):
        """A fresh race. Its gusts are seeded from the race id, so racing again brings the same gusts."""
        gusts = GustField(self.wind.at, self.bbox, zlib.crc32(self.id.encode()), self.start_epoch)
        return Race(self.start, self.marks, self.wind.at, self.boat_id, self.start_epoch, self.coastline,
                    opponent=self.opponent, gusts=gusts)

    def restart(self):
        """The same course and the same weather, from the beginning."""
        self.race, self.scale, self.paused = self._new_race(), 1, False

    def description(self):
        return {"race_id": self.id, "boat_id": self.boat_id, "opponent": self.opponent, "round_radius_nm": self.race.round_radius_nm,
                "start_epoch": self.start_epoch, "bbox": list(self.bbox),
                "course": {"start": {"lat": self.start[0], "lon": self.start[1]},
                          "marks": [{"lat": lat, "lon": lon} for lat, lon in self.marks]}}

    # --- the live loop ----------------------------------------------------------------------

    async def drive(self, ws, tick):
        """Run the race for one websocket client until the race ends, the client leaves, or another takes over.

        The server paces the race: every `tick` seconds of real time it advances the race by scale x the real time
        that passed and sends the state. The client only sends controls (heading, speed, pause, resume, end).
        """
        self.token += 1
        mine = self.token                    # a newer connection raises the token, which stops this loop
        sent = {name: 0 for name in self.race.snapshot()["boats"]}    # track points already sent per boat
        lock = asyncio.Lock()

        async def send(message):
            async with lock:
                await ws.send_json(message)

        def state_message():
            snapshot, tracks = self.race.snapshot(), {}
            for name in snapshot["boats"]:
                points = self.race.track_since(name, sent[name])
                sent[name] += len(points)
                tracks[name] = points
            return {"type": "state", **snapshot, "tracks": tracks, "scale": self.scale, "paused": self.paused}

        async def ticker():
            last = time.monotonic()
            await send(state_message())
            while True:
                if self.race.done:
                    await send({"type": "finished", **self.result_summary()})
                    return
                await asyncio.sleep(tick)
                if self.token != mine:
                    return
                now = time.monotonic()
                elapsed, last = min(now - last, MAX_WALL_STEP), now
                if not self.paused:
                    self.race.advance(self.scale * elapsed)
                await send(state_message())

        async def receiver():
            while True:
                error = self._handle(await ws.receive_text())
                if error:
                    await send({"type": "error", "message": error})

        tasks = {asyncio.create_task(ticker()), asyncio.create_task(receiver())}
        finished, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for task in finished:                # a client leaving ends the receiver with a disconnect: not an error
            if not task.cancelled() and task.exception() is not None and not _is_disconnect(task.exception()):
                raise task.exception()
        try:
            await ws.close()
        except Exception:                    # already closed by the client
            pass

    def _handle(self, text):
        """Apply one client message. Returns an error message for the client, or None."""
        try:
            message = json.loads(text)
        except ValueError:
            return "Messages must be JSON"
        kind = message.get("type") if isinstance(message, dict) else None
        if kind == "heading":
            degrees = message.get("deg")
            if isinstance(degrees, bool) or not isinstance(degrees, (int, float)) or not math.isfinite(degrees):
                return "A heading message needs a finite number 'deg'"
            self.race.set_player_heading(degrees)
        elif kind == "speed":
            scale = message.get("scale")
            if isinstance(scale, bool) or scale not in SPEEDS:
                return f"Speed 'scale' must be one of {list(SPEEDS)}"
            self.scale = scale
        elif kind == "pause":
            self.paused = True
        elif kind == "resume":
            self.paused = False
        elif kind == "end":
            self.race.end()
        else:
            return f"Unknown message type {kind!r}"
        return None

    def result_summary(self):
        results = self.race.results()
        finished = {name: r["elapsed_s"] for name, r in results.items() if r["status"] == "finished"}
        winner = min(finished, key=lambda name: (finished[name], name)) if finished else None
        return {"boats": results, "winner": winner, "t": self.race.t, "done": self.race.done}


def _is_disconnect(error):
    from starlette.websockets import WebSocketDisconnect
    return isinstance(error, WebSocketDisconnect)


class SessionStore:
    def __init__(self, limit=MAX_SESSIONS):
        self._sessions, self._limit = OrderedDict(), limit

    def add(self, **kwargs):
        session = RaceSession(uuid.uuid4().hex[:12], **kwargs)
        self._sessions[session.id] = session
        while len(self._sessions) > self._limit:
            self._sessions.popitem(last=False)
        return session

    def get(self, race_id):
        return self._sessions.get(race_id)
