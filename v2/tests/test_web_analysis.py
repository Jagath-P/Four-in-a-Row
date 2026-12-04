"""#22: what the analysis overlay is served."""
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
    return r.get_json()["game_id"]


def test_hint_carries_everything_the_overlay_draws(client, game):
    h = client.get(f"/api/game/{game}/hint").get_json()
    assert set(h) >= {"player", "eval", "top_moves", "eval_by_cell", "threats"}
    assert len(h["top_moves"]) <= 3
    assert set(h["threats"]) == {"1", "2"}


def test_threats_are_empty_cells_only(client, game):
    board = client.get(f"/api/game/{game}").get_json()["state"]["board"]
    h = client.get(f"/api/game/{game}/hint").get_json()
    for cells in h["threats"].values():
        for c in cells:
            assert board[c] == 0, f"cell {c} is occupied, cannot be a threat"


def test_threats_agree_with_the_blocked_cells_the_board_hatches(client, game):
    """During placement a cell is illegal exactly when it would complete the
    mover's line. So the mover's threats and the cells missing from the
    legal-move list have to be the same set - if they ever diverge, there are
    two definitions of a threat and the overlay is lying."""
    body = client.get(f"/api/game/{game}").get_json()
    assert body["state"]["phase"] == "placement"
    h = client.get(f"/api/game/{game}/hint").get_json()
    mover = str(body["state"]["to_move"])

    placeable = {m["to"] for m in body["legal_moves"] if m["kind"] == "place"}
    empty = {i for i, v in enumerate(body["state"]["board"]) if v == 0}
    assert set(h["threats"][mover]) == empty - placeable


def test_eval_is_reported_from_the_movers_point_of_view(client, game):
    h = client.get(f"/api/game/{game}/hint").get_json()
    state = client.get(f"/api/game/{game}").get_json()["state"]
    assert h["player"] == state["to_move"]


def test_hint_is_quiet_once_the_game_is_over(client):
    """The overlay polls on every render, so it must not blow up at the end."""
    gid = client.post("/api/game", json={"preset": "quick"}).get_json()["game_id"]
    body = client.get(f"/api/game/{gid}").get_json()
    for _ in range(400):
        if body["state"]["game_over"]:
            break
        body = client.post(f"/api/game/{gid}/move",
                           json=body["legal_moves"][0]).get_json()
    h = client.get(f"/api/game/{gid}/hint").get_json()
    assert h["top_moves"] == []
    assert h["eval_by_cell"] == {}
