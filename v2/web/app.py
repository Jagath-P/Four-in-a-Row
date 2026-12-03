"""Flask app and JSON API. TODO(#18).

Keep this thin: no game logic here, it only translates `core` into JSON. If a
rule ends up implemented in JavaScript the engine and the UI will disagree, and
that bug costs a day nobody has.

Games live in a server-side dict keyed by game_id; the client holds only the id
and renders what it is told. Sending the legal-move list down is what lets the
UI highlight destinations without reimplementing any rule.

Endpoints:
  POST /api/game                  {config}  -> {game_id, state, legal_moves}
  GET  /api/game/<id>                       -> {state, legal_moves}
  POST /api/game/<id>/move        {move}    -> {state, legal_moves, events}
  POST /api/game/<id>/ai                    -> {state, legal_moves, events, ai_stats}
  POST /api/game/<id>/undo                  -> {state, legal_moves}
  GET  /api/game/<id>/record                -> GameRecord JSON
  GET  /api/game/<id>/hint                  -> {top_moves, eval_by_cell}

The `events` list is what makes the animations possible, so design it before
#20 starts. Ordered, one entry per thing that happened:
  {"type": "placed"|"moved"|"dropped"|"line_cleared"|"scored"|"reserve_gain"
           |"phase_change"|"game_over", ...}
#20 plays them in sequence. Without it the client can only diff two board
states and the clear animation will look wrong.
"""
from __future__ import annotations

GAMES: dict[str, object] = {}


def create_app():
    """TODO(#18)."""
    raise NotImplementedError


if __name__ == "__main__":
    create_app().run(debug=True)
