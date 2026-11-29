"""The live race websocket: the server paces the race and pushes state; the client sends controls."""
import time
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from api_helpers import SEA_START, T0, FakeData, new_race
from main import create_app
from simulation.wind import WindField


@contextmanager
def live(client, race_id):
    """Open the live websocket. On the way out, disconnect and let the server finish before Starlette's test
    client cancels the app (it does so the instant the block ends, which a real server would not)."""
    with client.websocket_connect(f"/api/races/{race_id}/live") as ws:
        try:
            yield ws
        finally:
            ws.close(1000)
            time.sleep(0.1)


def receive_until(ws, predicate, limit=3000):
    """Read messages until one satisfies the predicate; return it."""
    for _ in range(limit):
        message = ws.receive_json()
        if predicate(message):
            return message
    raise AssertionError("expected message never arrived")


def is_state(message):
    return message["type"] == "state"


def test_connecting_sends_the_state_at_time_zero_with_each_boats_track(client):
    race = new_race(client, opponent=True)
    with live(client, race["race_id"]) as ws:
        first = ws.receive_json()
    assert first["type"] == "state" and first["t"] == 0 and first["done"] is False
    assert (first["scale"], first["paused"]) == (1, False)
    assert set(first["boats"]) == {"player", "computer"}
    assert first["tracks"] == {"player": [list(SEA_START)], "computer": [list(SEA_START)]}


def test_an_unknown_race_is_refused(client):
    with pytest.raises(WebSocketDisconnect) as refused:
        with live(client, "nope") as ws:
            ws.receive_json()
    assert refused.value.code == 4404


def test_the_race_runs_at_the_chosen_speed_and_finishes_with_results(client):
    race = new_race(client)
    with live(client, race["race_id"]) as ws:
        ws.send_json({"type": "speed", "scale": 300})
        done = receive_until(ws, lambda m: m["type"] == "finished")
    assert done["boats"]["player"]["status"] == "finished"
    assert done["winner"] == "player" and done["done"] is True
    assert 60 < done["boats"]["player"]["elapsed_s"] < 400      # a 0.2 nm course sailed from rest


def test_state_messages_carry_only_new_track_points_and_none_are_lost(client):
    race = new_race(client)
    collected = []
    with live(client, race["race_id"]) as ws:
        ws.send_json({"type": "speed", "scale": 300})
        while True:
            message = ws.receive_json()
            if message["type"] == "state":
                collected += message["tracks"]["player"]
            else:
                break
    server_track = client.app.state.sessions.get(race["race_id"]).race.track_since("player", 0)
    assert collected == server_track and len(collected) > 3     # the whole track, once, in order


def test_a_heading_message_steers_the_player(client):
    race = new_race(client)
    with live(client, race["race_id"]) as ws:
        start_heading = ws.receive_json()["boats"]["player"]["heading"]
        ws.send_json({"type": "speed", "scale": 60})
        ws.send_json({"type": "heading", "deg": 180})
        later = receive_until(ws, lambda m: is_state(m) and m["boats"]["player"]["heading"] > start_heading + 20)
    assert later["boats"]["player"]["heading"] <= 180.5


def test_pausing_freezes_the_clock_and_resuming_restarts_it(client):
    race = new_race(client)
    with live(client, race["race_id"]) as ws:
        ws.send_json({"type": "speed", "scale": 60})
        receive_until(ws, lambda m: is_state(m) and m["t"] > 0)
        ws.send_json({"type": "pause"})
        paused = receive_until(ws, lambda m: is_state(m) and m["paused"])
        frozen = [ws.receive_json()["t"] for _ in range(5)]
        assert frozen == [paused["t"]] * 5
        ws.send_json({"type": "resume"})
        receive_until(ws, lambda m: is_state(m) and not m["paused"] and m["t"] > paused["t"])


@pytest.mark.parametrize("bad", [
    {"type": "speed", "scale": 7},
    {"type": "heading", "deg": "north"},
    {"type": "heading"},
    {"type": "heading", "deg": float("inf")},
    {"type": "dance"},
    {"deg": 90},
])
def test_bad_messages_get_an_error_and_do_not_stop_the_race(client, bad):
    race = new_race(client)
    with live(client, race["race_id"]) as ws:
        ws.receive_json()
        ws.send_json(bad)
        error = receive_until(ws, lambda m: m["type"] == "error")
        assert error["message"]
        assert receive_until(ws, is_state)["done"] is False          # still running


def test_text_that_is_not_json_gets_an_error(client):
    race = new_race(client)
    with live(client, race["race_id"]) as ws:
        ws.receive_json()
        ws.send_text("not json")
        assert receive_until(ws, lambda m: m["type"] == "error")["message"]


def test_ending_the_race_reports_the_boats_as_ended(client):
    race = new_race(client, opponent=True)
    with live(client, race["race_id"]) as ws:
        ws.receive_json()
        ws.send_json({"type": "end"})
        done = receive_until(ws, lambda m: m["type"] == "finished")
    assert {b["status"] for b in done["boats"].values()} == {"ended"}
    assert done["winner"] is None


def test_a_new_connection_takes_over_the_race_from_the_old_one(client):
    race = new_race(client)
    with live(client, race["race_id"]) as old:
        old.receive_json()
        with live(client, race["race_id"]) as new:
            assert new.receive_json()["type"] == "state"
            with pytest.raises(WebSocketDisconnect):
                for _ in range(500):
                    old.receive_json()
            assert receive_until(new, is_state)["done"] is False


def test_reconnecting_continues_the_same_race(client):
    race = new_race(client)
    with live(client, race["race_id"]) as ws:
        ws.send_json({"type": "speed", "scale": 60})
        reached = receive_until(ws, lambda m: is_state(m) and m["t"] >= 5)["t"]
    with live(client, race["race_id"]) as ws:
        first = ws.receive_json()
    assert first["t"] >= reached                                      # the clock did not go back
    assert len(first["tracks"]["player"]) > 1                         # and the track so far is resent


def test_restarting_begins_the_same_race_again_from_time_zero(client):
    race = new_race(client)
    with live(client, race["race_id"]) as ws:
        ws.send_json({"type": "speed", "scale": 300})
        receive_until(ws, lambda m: m["type"] == "finished")
    restarted = client.post(f"/api/races/{race['race_id']}/restart").json()
    assert restarted["race_id"] == race["race_id"] and restarted["start_epoch"] == race["start_epoch"]
    with live(client, race["race_id"]) as ws:
        first = ws.receive_json()
    assert (first["t"], first["done"], first["scale"]) == (0, False, 1)
    assert first["boats"]["player"]["status"] == "sailing"


class GustyData(FakeData):
    """The fake forecast with 20 kn gusts over the 10 kn wind."""

    def wind_loader(self, bbox, hours):
        self.wind_requests.append((bbox, hours))
        south, west, north, east = bbox
        speed, direction, gust = [[self.wind_kn] * hours], [[self.wind_from] * hours], [[2 * self.wind_kn] * hours]
        return WindField([(south + north) / 2], [(west + east) / 2], T0, 3600, speed, direction, gust, bbox)


@pytest.fixture
def gusty_client():
    data = GustyData()
    app = create_app(wind_loader=data.wind_loader, coastline_loader=data.coastline_loader,
                     tile_loader=data.tile_loader, now=data.clock, tick=0.01)
    with TestClient(app) as client:
        yield client


def test_state_messages_carry_the_live_gusts(client, gusty_client):
    with live(client, new_race(client)["race_id"]) as ws:
        assert ws.receive_json()["gusts"] == []                       # no forecast gusts: no gust patches
    with live(gusty_client, new_race(gusty_client)["race_id"]) as ws:
        gusts = ws.receive_json()["gusts"]
    assert len(gusts) > 50 and set(gusts[0]) == {"lat", "lon", "radius_nm", "kn"}


def test_racing_again_brings_the_same_gusts_and_another_race_different_ones(gusty_client):
    race = new_race(gusty_client)
    with live(gusty_client, race["race_id"]) as ws:
        first = ws.receive_json()["gusts"]
        ws.send_json({"type": "speed", "scale": 300})
        receive_until(ws, lambda m: is_state(m) and m["t"] > 30)
    gusty_client.post(f"/api/races/{race['race_id']}/restart")
    with live(gusty_client, race["race_id"]) as ws:
        assert ws.receive_json()["gusts"] == first
    with live(gusty_client, new_race(gusty_client)["race_id"]) as ws:
        assert ws.receive_json()["gusts"] != first


def test_connecting_to_a_finished_race_reports_its_results_at_once(client):
    race = new_race(client)
    with live(client, race["race_id"]) as ws:
        ws.send_json({"type": "speed", "scale": 300})
        receive_until(ws, lambda m: m["type"] == "finished")
    with live(client, race["race_id"]) as ws:
        assert ws.receive_json()["done"] is True
        assert ws.receive_json()["type"] == "finished"
