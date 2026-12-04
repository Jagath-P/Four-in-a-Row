"""#21: replay frames, the pie-rule swap, and the rated agent picker."""
import pytest

pytest.importorskip("flask", reason="flask is optional for engine-only work")

from v2.web.app import create_app  # noqa: E402


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c


def _play_out(client, game_id, limit=400):
    """Play a whole game by always taking the first legal move."""
    body = client.get(f"/api/game/{game_id}").get_json()
    for _ in range(limit):
        if body["state"]["game_over"]:
            break
        move = body["legal_moves"][0]
        body = client.post(f"/api/game/{game_id}/move", json=move).get_json()
    return body


def test_replay_frames_end_where_the_live_game_ended(client):
    """The results screen steps through these frames, so the last one has to
    be the position the game actually finished in."""
    gid = client.post("/api/game", json={"preset": "quick"}).get_json()["game_id"]
    final = _play_out(client, gid)["state"]

    rep = client.get(f"/api/game/{gid}/replay").get_json()
    assert rep["plies"] == len(rep["frames"]) - 1      # frame 0 is the empty board
    assert rep["frames"][0]["state"]["board"].count(0) == \
        rep["frames"][0]["state"]["N"] ** 2
    last = rep["frames"][-1]["state"]
    assert last["board"] == final["board"]
    assert last["scores"] == final["scores"]
    assert last["winner"] == final["winner"]


def test_every_frame_is_a_real_position(client):
    gid = client.post("/api/game", json={"preset": "quick"}).get_json()["game_id"]
    _play_out(client, gid)
    frames = client.get(f"/api/game/{gid}/replay").get_json()["frames"]
    for i, f in enumerate(frames):
        assert f["ply"] == i
        s = f["state"]
        # piece count is conserved: on the board plus in reserve is P each
        for p in ("1", "2"):
            assert s["on_board"][p] + s["reserves"][p] <= s["P"]


def test_score_events_line_up_with_the_frames(client):
    gid = client.post("/api/game", json={"preset": "quick"}).get_json()["game_id"]
    _play_out(client, gid)
    rep = client.get(f"/api/game/{gid}/replay").get_json()
    for ev in rep["score_events"]:
        frame = rep["frames"][ev["ply"]]
        assert frame["state"]["scores"][str(ev["player"])] == ev["total"]
        assert any(e["type"] == "scored" for e in frame["events"])


def test_pie_swap_is_offered_once_and_exchanges_sides(client):
    gid = client.post("/api/game", json={
        "config": {"N": 6, "K": 4, "P": 6, "S": 1, "M": 30,
                   "opening": "pie", "move_type": "teleport",
                   "drop_rule": "adjacent", "phase2_first": "not-last"},
        "opponent": "greedy", "ai_side": 2,
    }).get_json()

    assert gid["can_swap"] is False          # nothing placed yet
    first = gid["legal_moves"][0]
    body = client.post(f"/api/game/{gid['game_id']}/move",
                       json=first).get_json()
    assert body["can_swap"] is True          # exactly one piece down

    swapped = client.post(f"/api/game/{gid['game_id']}/swap").get_json()
    assert swapped["ai_specs"] == {"1": "greedy"}    # the AI changed sides
    assert swapped["can_swap"] is False              # the choice is spent

    again = client.post(f"/api/game/{gid['game_id']}/swap")
    assert again.status_code == 400


def test_swap_is_rejected_when_the_opening_is_not_pie(client):
    gid = client.post("/api/game", json={"preset": "quick"}).get_json()
    assert gid["can_swap"] is False
    r = client.post(f"/api/game/{gid['game_id']}/swap")
    assert r.status_code == 400


def test_a_swapped_game_still_replays(client):
    """SWAP is recorded but is not a board move, so the replay has to carry it
    as a frame without trying to apply it."""
    gid = client.post("/api/game", json={
        "config": {"N": 6, "K": 4, "P": 6, "S": 1, "M": 30,
                   "opening": "pie", "move_type": "teleport",
                   "drop_rule": "adjacent", "phase2_first": "not-last"},
    }).get_json()["game_id"]
    body = client.get(f"/api/game/{gid}").get_json()
    client.post(f"/api/game/{gid}/move", json=body["legal_moves"][0])
    client.post(f"/api/game/{gid}/swap")
    final = _play_out(client, gid)["state"]

    rep = client.get(f"/api/game/{gid}/replay").get_json()
    assert any(f["move"] and f["move"]["kind"] == "swap" for f in rep["frames"])
    assert rep["frames"][-1]["state"]["board"] == final["board"]


def test_agent_picker_lists_every_spec(client):
    body = client.get("/api/agents").get_json()
    specs = [a["spec"] for a in body["agents"]]
    assert specs == ["random", "greedy", "minimax:2", "alphabeta:2",
                     "alphabeta:3", "alphabeta:4"]
    assert all(a["label"] for a in body["agents"])


def test_agent_picker_survives_a_missing_table_a(client, monkeypatch):
    """The ladder may not have been run yet. That is not an error - the picker
    just shows no rating."""
    monkeypatch.setattr("v2.web.app.TABLE_A", "results/does-not-exist.csv")
    body = client.get("/api/agents").get_json()
    assert all(a["elo"] is None for a in body["agents"])
