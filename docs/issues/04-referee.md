---
title: "core: referee, openings and game records"
labels: area:engine, prio:P0
milestone: v2-engine
assignee: KAMALESH
---

Files: `v2/core/referee.py`, `v2/core/openings.py`. Depends on #2 (the stubs),
not on #3.

**Write this against the stubs, today, before the real engine lands.** It only
ever calls `legal_moves`, `apply` and `undo`, all of which exist as signatures
after #2. It will not run until #3 is merged, and that is fine — write it, write
its tests, and run them the moment #3 appears.

## `openings.py`

Phase-1 turn order as a strategy object, not an `if` chain inside the referee,
because the fairness experiment (#15) swaps between all three.

- **alternate**: one piece each, turn about. The naive baseline
- **1-2-2**: P1 places 1, then players alternate placing 2, and a player with
  one piece left places 1. For P=10: `1, 22, 22, 22, 22, 22, 1` — P1 takes 6
  turns, P2 takes 5, both finish on 10. Derive the sequence, do not hardcode it
- **pie rule**: P1 places once, then P2 either continues or swaps sides. Needs a
  `SWAP` pseudo-move and a UI prompt (#21). Lowest priority of the three

Also the `phase2_first` option from #1 (`p1 | p2 | not-last`).

## `referee.py`

`play_game(agent_a, agent_b, config, seed, random_opening_plies=0)`

- Drives phase 1 then phase 2, validates every agent move against `legal_moves`
  and **raises** on an illegal one. Never silently correct it — an agent quietly
  having its moves fixed is how you get experiments that measure nothing
- Terminal: first to S points wins immediately; otherwise when both players have
  used M phase-2 turns, higher score wins and equal is a draw
- `random_opening_plies` plays the first n plies uniformly at random before
  handing over. Deterministic bots play identical games otherwise, so this is
  the thing that makes a 384-game match mean anything (#11)

## `GameRecord`

JSON-serializable, one per game. Agree this field list before writing it,
because it decides what every experiment can measure:

```
config, seed, agent_names, winner, final_scores, plies, phase2_turns,
first_scorer, score_events [(ply, player, points)], moves [...],
per_move_time [...], per_move_nodes [...], terminal_reason (points|cap)
```

`first_scorer` and `score_events` are what the snowball experiment (#16) runs on;
`terminal_reason` is what #17 runs on. Recording them now is free. Discovering
they are missing after a 10,000-game overnight run is not.

## Done when

- [ ] 1000 random-vs-random games on `STANDARD`: all terminate, none crash,
      every record has a valid winner or draw
- [ ] Records round-trip through JSON, and replaying one reproduces the exact
      final state
- [ ] Same seed and same agents produce an identical record
- [ ] An illegal agent move raises an error naming the move
- [ ] For every opening and every even P from K+2 to 12, both players finish
      phase 1 with exactly P pieces placed
- [ ] The 1-2-2 sequence for P=10 asserted literally against the one above
