---
title: "core: referee, game loop and game records"
labels: area:engine, prio:P0
milestone: v2-engine
assignee: JAGATH
---

File: `v2/core/referee.py`. Depends on #5.

The one function the UI and all seven experiments call, so its record format
decides what the experiments can measure. Get the field list agreed before
writing it.

### play_game(agent_a, agent_b, config, seed, random_opening_plies=0)
- drives phase 1 then phase 2, asks each agent for a move, validates it against
  `legal_moves` and raises on an illegal one (never silently fix it)
- terminal conditions: first to S points wins immediately; otherwise when both
  players have used M phase-2 turns, higher score wins and equal is a draw
- `random_opening_plies`: play the first n plies uniformly at random before
  handing over to the agents. Deterministic bots play identical games otherwise,
  so this is what makes a 384-game match mean anything (#14)

### GameRecord
JSON-serializable, one per game. Fields, because the experiments need all of them:
`config, seed, agent_names, winner, final_scores, plies, phase2_turns,
first_scorer, score_events [(ply, player, points)], moves [...],
per_move_time [...], per_move_nodes [...], terminal_reason (points|cap)`

`first_scorer` and `score_events` are what the snowball experiment (#19) runs
on, and `terminal_reason` is what the turn-cap experiment (#20) runs on. Cheap
to record now, expensive to re-run 10,000 games for later.

### Done when
- [ ] 1000 random-vs-random games on default config: all terminate, none crash,
      every record has a valid winner or draw
- [ ] Records round-trip through JSON and a replayed record reproduces the exact
      final state
- [ ] Same seed, same agents → identical record
- [ ] An agent returning an illegal move raises a clear error naming the move
