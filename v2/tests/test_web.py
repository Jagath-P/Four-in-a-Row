"""#18: the Flask JSON API."""
import pytest

pytest.importorskip("flask", reason="flask is optional for engine-only work")

from v2.web.app import create_app  # noqa: E402


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c


@pytest.fixture
def game(client):
    r = client.post("/api/game", json={"preset": "quick"})
    assert r.status_code == 201
    return r.get_json()["game_id"]


def test_presets_listed(client):
    body = client.get("/api/presets").get_json()
    assert {"standard", "small", "quick"} <= set(body)
    assert body["standard"]["N"] == 8


def test_new_game_shape(client):
    g = client.post("/api/game", json={"preset": "small"}).get_json()
    s = g["state"]
    assert s["phase"] == "placement" and s["to_move"] == 1
    assert len(s["board"]) == s["N"] ** 2 and set(s["board"]) == {0}
    assert s["winner"] is None and g["legal_moves"]
    assert g["can_undo"] is False


def test_custom_config_and_validation(client):
    ok = client.post("/api/game", json={"config": {"N": 7, "K": 5, "P": 10}})
    assert ok.status_code == 201 and ok.get_json()["state"]["N"] == 7
    for bad, msg in [({"N": 3}, "N must be"), ({"P": 9}, "even")]:
        r = client.post("/api/game", json={"config": bad})
        assert r.status_code == 400 and msg in r.get_json()["error"]
    r = client.post("/api/game", json={"config": {"nope": 1}})
    assert r.status_code == 400 and "unknown config" in r.get_json()["error"]
    r = client.post("/api/game", json={"preset": "bogus"})
    assert r.status_code == 400


def test_unknown_game_is_404(client):
    assert client.get("/api/game/nope").status_code == 404
    assert client.post("/api/game/nope/move", json={}).status_code == 404


def test_illegal_and_malformed_moves_are_rejected(client, game):
    r = client.post(f"/api/game/{game}/move", json={"kind": "place", "to": 9999})
    assert r.status_code == 400 and "illegal" in r.get_json()["error"]
    r = client.post(f"/api/game/{game}/move", json={"kind": "bogus"})
    assert r.status_code == 400 and "malformed" in r.get_json()["error"]
    # and the rejected move must not have been applied
    s = client.get(f"/api/game/{game}").get_json()["state"]
    assert s["placements_made"] == 0


def test_legal_move_advances_and_emits_events(client, game):
    first = client.get(f"/api/game/{game}").get_json()["legal_moves"][0]
    body = client.post(f"/api/game/{game}/move", json=first).get_json()
    assert body["state"]["placements_made"] == 1
    assert body["can_undo"] is True
    assert [e["type"] for e in body["events"]] == ["placed"]
    assert body["events"][0]["cell"] == first["to"]


def test_undo_restores_exactly(client, game):
    before = client.get(f"/api/game/{game}").get_json()["state"]
    mv = client.get(f"/api/game/{game}").get_json()["legal_moves"][0]
    client.post(f"/api/game/{game}/move", json=mv)
    after = client.post(f"/api/game/{game}/undo").get_json()
    assert after["state"] == before
    assert after["can_undo"] is False
    assert client.post(f"/api/game/{game}/undo").status_code == 400


def test_ai_requires_configuration(client, game):
    r = client.post(f"/api/game/{game}/ai")
    assert r.status_code == 400 and "no AI" in r.get_json()["error"]


def test_full_game_against_the_ai_emits_every_event_type(client):
    g = client.post("/api/game", json={"preset": "quick", "opponent": "greedy",
                                       "ai_side": 2}).get_json()
    gid, seen, plies = g["game_id"], set(), 0
    while plies < 300:
        s = client.get(f"/api/game/{gid}").get_json()
        if s["state"]["game_over"]:
            break
        if s["state"]["to_move"] == 2:
            r = client.post(f"/api/game/{gid}/ai", json={"time_s": 0.2})
        else:
            r = client.post(f"/api/game/{gid}/move", json=s["legal_moves"][0])
        assert r.status_code == 200, r.get_json()
        seen |= {e["type"] for e in r.get_json()["events"]}
        plies += 1
    assert {"placed", "moved", "phase_change", "line_cleared", "scored",
            "reserve_gain", "game_over"} <= seen
    final = client.get(f"/api/game/{gid}").get_json()["state"]
    assert final["winner"] in (0, 1, 2)
    assert client.post(f"/api/game/{gid}/move", json={"kind": "pass"}).status_code == 400


def test_ai_stats_are_reported(client):
    g = client.post("/api/game", json={"preset": "quick",
                                       "opponent": "alphabeta:2",
                                       "ai_side": 1}).get_json()
    body = client.post(f"/api/game/{g['game_id']}/ai",
                       json={"time_s": 0.3}).get_json()
    st = body["ai_stats"]
    for k in ("nodes", "depth_reached", "wall_time_s", "spec", "move"):
        assert k in st
    assert st["spec"] == "alphabeta:2"


def test_line_cleared_event_carries_the_geometry(client):
    """The clear animation needs the actual line, not just the union."""
    g = client.post("/api/game", json={"preset": "quick", "opponent": "greedy",
                                       "ai_side": 2}).get_json()
    gid, cleared = g["game_id"], None
    for _ in range(300):
        s = client.get(f"/api/game/{gid}").get_json()
        if s["state"]["game_over"]:
            break
        r = (client.post(f"/api/game/{gid}/ai", json={"time_s": 0.2})
             if s["state"]["to_move"] == 2
             else client.post(f"/api/game/{gid}/move", json=s["legal_moves"][0]))
        for e in r.get_json()["events"]:
            if e["type"] == "line_cleared":
                cleared = e
    assert cleared is not None, "no line was ever cleared"
    assert len(cleared["cells"]) >= 4 and cleared["player"] in (1, 2)


def test_hint_and_record(client, game):
    mv = client.get(f"/api/game/{game}").get_json()["legal_moves"][0]
    client.post(f"/api/game/{game}/move", json=mv)
    h = client.get(f"/api/game/{game}/hint").get_json()
    assert len(h["top_moves"]) == 3 and h["eval_by_cell"]
    assert all("value" in m for m in h["top_moves"])
    rec = client.get(f"/api/game/{game}/record").get_json()
    assert rec["plies"] == 1 and rec["config"]["N"] == 6


def test_two_games_do_not_interfere(client):
    a = client.post("/api/game", json={"preset": "quick"}).get_json()["game_id"]
    b = client.post("/api/game", json={"preset": "small"}).get_json()["game_id"]
    mv = client.get(f"/api/game/{a}").get_json()["legal_moves"][0]
    client.post(f"/api/game/{a}/move", json=mv)
    assert client.get(f"/api/game/{b}").get_json()["state"]["placements_made"] == 0
    assert client.get(f"/api/game/{a}").get_json()["state"]["placements_made"] == 1


def test_no_game_logic_in_the_web_layer():
    """The rule that keeps the engine and the UI from disagreeing."""
    import pathlib
    src = pathlib.Path("v2/web/app.py").read_text()
    for banned in ("def find_runs", "def legal_moves", "K - 1", "in_bounds("):
        assert banned not in src, f"{banned!r} suggests rules leaked into the web layer"


def test_ui_contract_blocked_cells_and_drops_actually_occur(client):
    """The UI teaches two rules purely through highlighting, so both have to
    show up in the legal-move list or the teaching never fires:

    1. during placement, some empty cells are illegal (they would complete a
       line) - the UI hatches those and explains why on hover
    2. in movement, once a player has reserve pieces, `drop` moves appear -
       the highlight is the whole explanation of the adjacency rule
    """
    g = client.post("/api/game", json={"preset": "small", "opponent": "greedy",
                                       "ai_side": 2}).get_json()
    gid = g["game_id"]
    saw_blocked = saw_drop = False
    for _ in range(300):
        s = client.get(f"/api/game/{gid}").get_json()
        st, legal = s["state"], s["legal_moves"]
        if st["game_over"]:
            break
        if st["phase"] == "placement":
            empty = {i for i, v in enumerate(st["board"]) if v == 0}
            placeable = {m["to"] for m in legal if m["kind"] == "place"}
            if empty - placeable:
                saw_blocked = True
        if any(m["kind"] == "drop" for m in legal):
            saw_drop = True
        r = (client.post(f"/api/game/{gid}/ai", json={"time_s": 0.2})
             if st["to_move"] == 2
             else client.post(f"/api/game/{gid}/move", json=legal[0]))
        assert r.status_code == 200
    assert saw_blocked, "no illegal placement cell ever appeared"
    assert saw_drop, "no drop move ever became available"


def test_every_legal_move_kind_is_one_the_client_renders(client):
    """If the engine ever returns a kind the client does not know, the board
    silently stops responding. Pin the vocabulary."""
    import pathlib
    js = pathlib.Path("v2/web/static/js/app.js").read_text()
    g = client.post("/api/game", json={"preset": "small", "opponent": "greedy",
                                       "ai_side": 2}).get_json()
    gid, kinds = g["game_id"], set()
    for _ in range(300):
        s = client.get(f"/api/game/{gid}").get_json()
        if s["state"]["game_over"]:
            break
        kinds |= {m["kind"] for m in s["legal_moves"]}
        r = (client.post(f"/api/game/{gid}/ai", json={"time_s": 0.2})
             if s["state"]["to_move"] == 2
             else client.post(f"/api/game/{gid}/move", json=s["legal_moves"][0]))
        assert r.status_code == 200
    assert kinds <= {"place", "move", "drop", "pass"}
    for k in kinds:
        assert f'"{k}"' in js, f"client has no branch for move kind {k!r}"
