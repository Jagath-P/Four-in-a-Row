"""Flask app and JSON API.

Deliberately thin: this module translates `core` into JSON and nothing else.
No game rule is implemented here, and none is implemented in JavaScript - the
server sends the legal-move list down and the client renders it. Two
implementations of a rule will disagree, and that bug costs a day nobody has.

Games live in a server-side dict keyed by game_id; the client holds only the
id. That is what lets the UI highlight legal destinations without knowing any
rules.
"""
from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field

from flask import Flask, jsonify, request, send_from_directory

from v2.agents.base import Budget, parse_spec
from v2.agents.evaluate import evaluate, evaluate_cells
from v2.core.config import PRESETS, STANDARD, GameConfig
from v2.core.lines import find_runs
from v2.core.moves import (Move, MoveKind, UndoRecord, apply, legal_moves,
                           undo)
from v2.core.state import EMPTY, P1, P2, GameState, Phase

MAX_GAMES = 200          # evict oldest beyond this, so a long demo cannot leak
DEFAULT_AI_TIME = 2.0    # seconds; the UI must never feel frozen


@dataclass
class Session:
    game_id: str
    state: GameState
    agents: dict[int, object] = field(default_factory=dict)   # side -> Agent
    specs: dict[int, str] = field(default_factory=dict)
    history: list[UndoRecord] = field(default_factory=list)
    moves: list[dict] = field(default_factory=list)
    created: float = field(default_factory=time.time)
    touched: float = field(default_factory=time.time)


GAMES: dict[str, Session] = {}


# --------------------------------------------------------------------------
# serialisation
# --------------------------------------------------------------------------

def state_json(s: GameState) -> dict:
    c = s.config
    return {
        "board": list(s.board),
        "N": c.N, "K": c.K, "P": c.P, "S": c.S, "M": c.M,
        "opening": c.opening.value, "move_type": c.move_type.value,
        "drop_rule": c.drop_rule.value,
        "to_move": s.to_move,
        "phase": s.phase.value,
        "reserves": {"1": s.reserves[P1], "2": s.reserves[P2]},
        "scores": {"1": s.scores[P1], "2": s.scores[P2]},
        "turns_used": {"1": s.turns_used[P1], "2": s.turns_used[P2]},
        "turns_left": {"1": max(0, c.M - s.turns_used[P1]),
                       "2": max(0, c.M - s.turns_used[P2])},
        "on_board": {"1": s.pieces_on_board(P1), "2": s.pieces_on_board(P2)},
        "placements_made": s.placements_made,
        "placements_total": 2 * c.P,
        "winner": s.winner,
        "game_over": s.winner is not None,
    }


def moves_json(s: GameState) -> list[dict]:
    if s.winner is not None:
        return []
    return [m.to_dict() for m in legal_moves(s)]


def session_json(sess: Session, events: list[dict] | None = None,
                 ai_stats: dict | None = None) -> dict:
    out = {
        "game_id": sess.game_id,
        "state": state_json(sess.state),
        "legal_moves": moves_json(sess.state),
        "ai_sides": sorted(sess.specs),
        "ai_specs": {str(k): v for k, v in sess.specs.items()},
        "can_undo": bool(sess.history),
    }
    if events is not None:
        out["events"] = events
    if ai_stats is not None:
        out["ai_stats"] = ai_stats
    return out


# --------------------------------------------------------------------------
# events: the ordered list the client animates
# --------------------------------------------------------------------------

def events_for(before: GameState, rec: UndoRecord, after: GameState) -> list[dict]:
    """What visibly happened, in order, so the client can animate it.

    The cleared runs are recovered by putting the cleared pieces back on a
    copy of the board and asking `find_runs` again. That keeps the line
    geometry available for the animation without reimplementing any rule here.
    """
    ev: list[dict] = []
    m = rec.move
    if m.kind is MoveKind.PLACE:
        ev.append({"type": "placed", "cell": m.to, "player": rec.player})
    elif m.kind is MoveKind.MOVE:
        ev.append({"type": "moved", "frm": m.frm, "to": m.to,
                   "player": rec.player})
    elif m.kind is MoveKind.DROP:
        ev.append({"type": "dropped", "cell": m.to, "player": rec.player})
    elif m.kind is MoveKind.PASS:
        ev.append({"type": "passed", "player": rec.player})

    if rec.cleared:
        probe = after.copy()
        for cell, player in rec.cleared:
            probe.board[cell] = player
        runs = find_runs(probe, rec.player)
        if runs:
            for run in runs:
                ev.append({"type": "line_cleared", "cells": list(run),
                           "player": rec.player})
        else:
            ev.append({"type": "line_cleared",
                       "cells": [c for c, _ in rec.cleared],
                       "player": rec.player})
        ev.append({"type": "scored", "player": rec.player,
                   "points": rec.points,
                   "total": after.scores[rec.player]})
        ev.append({"type": "reserve_gain", "player": rec.player,
                   "count": len(rec.cleared),
                   "total": after.reserves[rec.player]})

    if before.phase is not after.phase:
        ev.append({"type": "phase_change", "phase": after.phase.value})
    if before.winner is None and after.winner is not None:
        ev.append({"type": "game_over", "winner": after.winner,
                   "reason": "points" if any(
                       after.scores[p] >= after.config.S for p in (P1, P2))
                   else "cap"})
    return ev


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _config_from(payload: dict) -> GameConfig:
    preset = (payload or {}).get("preset")
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"unknown preset {preset!r}; "
                             f"expected one of {', '.join(sorted(PRESETS))}")
        return PRESETS[preset]
    cfg = (payload or {}).get("config")
    if not cfg:
        return STANDARD
    base = STANDARD.to_dict()
    unknown = set(cfg) - set(base)
    if unknown:
        raise ValueError(f"unknown config field(s): {', '.join(sorted(unknown))}")
    base.update(cfg)
    return GameConfig.from_dict(base)       # validates, raises ValueError


def _get(game_id: str) -> Session:
    sess = GAMES.get(game_id)
    if sess is None:
        raise KeyError(game_id)
    sess.touched = time.time()
    return sess


def _apply(sess: Session, move: Move) -> list[dict]:
    before = sess.state.copy()
    rec = apply(sess.state, move)
    sess.history.append(rec)
    sess.moves.append(move.to_dict())
    return events_for(before, rec, sess.state)


def _evict() -> None:
    while len(GAMES) > MAX_GAMES:
        oldest = min(GAMES, key=lambda k: GAMES[k].touched)
        del GAMES[oldest]


# --------------------------------------------------------------------------
# app
# --------------------------------------------------------------------------

def create_app() -> Flask:
    app = Flask(__name__, static_folder="static", template_folder="templates")

    @app.errorhandler(KeyError)
    def _no_game(e):
        return jsonify({"error": "no such game"}), 404

    @app.errorhandler(ValueError)
    def _bad(e):
        return jsonify({"error": str(e)}), 400

    @app.get("/")
    def index():
        return send_from_directory(app.template_folder, "index.html")

    @app.get("/api/presets")
    def presets():
        return jsonify({name: c.to_dict() | {"occupancy": round(c.occupancy, 3)}
                        for name, c in PRESETS.items()})

    @app.post("/api/game")
    def new_game():
        payload = request.get_json(silent=True) or {}
        config = _config_from(payload)
        sess = Session(game_id=secrets.token_urlsafe(9),
                       state=GameState.new(config))
        spec = payload.get("opponent")
        if spec:
            side = int(payload.get("ai_side", P2))
            if side not in (P1, P2):
                raise ValueError(f"ai_side must be 1 or 2, got {side}")
            sess.agents[side] = parse_spec(spec, seed=secrets.randbelow(10 ** 6))
            sess.specs[side] = spec
        GAMES[sess.game_id] = sess
        _evict()
        return jsonify(session_json(sess, events=[])), 201

    @app.get("/api/game/<game_id>")
    def get_game(game_id):
        return jsonify(session_json(_get(game_id)))

    @app.post("/api/game/<game_id>/move")
    def post_move(game_id):
        sess = _get(game_id)
        if sess.state.winner is not None:
            raise ValueError("the game is over")
        payload = request.get_json(silent=True) or {}
        try:
            move = Move.from_dict(payload)
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"malformed move: {payload!r}") from None
        if move not in legal_moves(sess.state):
            raise ValueError(f"illegal move: {move!s}")
        events = _apply(sess, move)
        return jsonify(session_json(sess, events=events))

    @app.post("/api/game/<game_id>/ai")
    def ai_move(game_id):
        sess = _get(game_id)
        if sess.state.winner is not None:
            raise ValueError("the game is over")
        side = sess.state.to_move
        agent = sess.agents.get(side)
        if agent is None:
            raise ValueError(f"no AI configured for player {side}")
        payload = request.get_json(silent=True) or {}
        budget = Budget.of_time(float(payload.get("time_s", DEFAULT_AI_TIME)))
        t0 = time.perf_counter()
        move = agent.choose(sess.state, budget)
        elapsed = time.perf_counter() - t0
        if move not in legal_moves(sess.state):
            raise ValueError(f"agent {sess.specs[side]} returned an illegal "
                             f"move: {move!s}")
        events = _apply(sess, move)
        stats = dict(agent.stats() or {})
        stats["wall_time_s"] = round(elapsed, 4)
        stats["spec"] = sess.specs[side]
        stats["move"] = move.to_dict()
        stats.pop("per_depth", None)        # keep the payload small
        return jsonify(session_json(sess, events=events, ai_stats=stats))

    @app.post("/api/game/<game_id>/undo")
    def undo_move(game_id):
        sess = _get(game_id)
        if not sess.history:
            raise ValueError("nothing to undo")
        undo(sess.state, sess.history.pop())
        sess.moves.pop()
        return jsonify(session_json(sess, events=[]))

    @app.get("/api/game/<game_id>/record")
    def record(game_id):
        sess = _get(game_id)
        s = sess.state
        return jsonify({
            "config": s.config.to_dict(),
            "agent_specs": {str(k): v for k, v in sess.specs.items()},
            "moves": sess.moves,
            "winner": s.winner,
            "final_scores": [0, s.scores[P1], s.scores[P2]],
            "plies": len(sess.moves),
        })

    @app.get("/api/game/<game_id>/hint")
    def hint(game_id):
        sess = _get(game_id)
        s = sess.state
        if s.winner is not None:
            return jsonify({"top_moves": [], "eval_by_cell": {}})
        player = s.to_move
        scored = []
        for m in legal_moves(s):
            rec = apply(s, m)
            v = evaluate(s, player)
            undo(s, rec)
            scored.append((v, m))
        scored.sort(key=lambda x: -x[0])
        cells = evaluate_cells(s, player)
        return jsonify({
            "player": player,
            "eval": evaluate(s, player),
            "top_moves": [{"move": m.to_dict(), "value": round(v, 2)}
                          for v, m in scored[:3]],
            "eval_by_cell": {str(c): round(v, 2) for c, v in cells.items()},
        })

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
