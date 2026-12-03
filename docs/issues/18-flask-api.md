---
title: "web: Flask app and JSON API"
labels: area:ui, prio:P0
milestone: v2.0
assignee: KAMALESH
---

File: `v2/web/app.py`. Depends on #2 (the stubs) only.

Write the whole thing today against the stub interface: the routes, the
server-side game dict, the JSON shapes and the `events` list are all structure,
not game logic. Wire it to #6 for an opponent as soon as that lands, and swap in
#9 when it exists — the agent is just a constructor argument.

The seam between the Python engine and the browser. Keep it thin: no game logic
here, it only translates `core` into JSON. If a rule ends up implemented in
JavaScript the engine and the UI will disagree and that bug costs a day.

### Server-side state
Games live in a server-side dict keyed by `game_id`. The client holds only the
id and renders what it is told. This matters because the client must not be able
to compute legal moves itself — the server is the only authority, and sending
the legal-move list down is what lets the UI highlight destinations without
reimplementing anything.

### Endpoints
```
POST /api/game            body: config          -> {game_id, state, legal_moves}
GET  /api/game/<id>                             -> {state, legal_moves}
POST /api/game/<id>/move  body: move            -> {state, legal_moves, events}
POST /api/game/<id>/ai                          -> {state, legal_moves, events, ai_stats}
POST /api/game/<id>/undo                        -> {state, legal_moves}
GET  /api/game/<id>/record                      -> GameRecord JSON
GET  /api/game/<id>/hint                        -> {top_moves: [...], eval_by_cell: {...}}
```

### The `events` field
This is what makes the animations possible, so design it before the UI work
starts. Each move returns an ordered list of what happened: `placed`, `moved`,
`line_cleared` (with the cell list and the direction), `scored`, `reserve_gain`,
`phase_change`, `game_over`. The client animates the list in sequence. Without
this the UI can only diff two board states and the clear animation will look
wrong.

### Other
- Reject illegal moves with 400 and a readable message
- The AI move runs with a time budget and returns `ai_stats` (depth, nodes,
  time, eval) so the analysis panel in #22 has something to show
- Long AI thinks must not block the UI thread — return immediately with a job
  id and poll, or cap the budget at ~3s

### Done when
- [ ] A full game is playable through `curl` alone, no browser
- [ ] Illegal moves rejected, never applied
- [ ] Two concurrent games do not interfere
- [ ] Zero game logic in `app.py` or in any `.js` file
