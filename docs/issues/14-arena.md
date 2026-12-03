---
title: "experiments: arena match runner"
labels: area:experiments, prio:P0
milestone: v2-experiments
assignee: SARTHAK
---

File: `v2/experiments/arena.py`. Depends on #6, #9.

Every table in the report comes out of this one harness, so it lands before any
individual experiment. Four things it must get right, because all four are ways
to produce numbers that look fine and mean nothing:

1. **Random openings.** Deterministic bots play the identical game every time.
   Pass `random_opening_plies=2..4` so each game differs. Without this, a
   384-game match is one game reported 384 times
2. **Colour swapping.** Play every pairing an even number of games with sides
   swapped. P1 has an advantage in this game family, so an unswapped match
   measures the advantage, not the agents
3. **Sample size.** Standard error on a win rate is `sqrt(p(1-p)/n)`, so n=10
   gives roughly +/-31% at 95% and cannot distinguish anything. n=384 gives
   about +/-5%. **384 games minimum per cell**, and that is the floor not the
   target. Low-depth bots are fast — run it overnight
4. **Seeding.** Every game's seed recorded in the CSV, each worker with its own
   RNG, so any surprising game can be replayed exactly

### Scope
- `run_match(agent_a_spec, agent_b_spec, config, n_games, seed) -> list[GameRecord]`
- Agent specs as strings so experiments and the CLI share one parser:
  `random`, `greedy`, `minimax:3`, `alphabeta:4`, `alphabeta:4,no-tt`, `mcts:1000`
- `multiprocessing.Pool` over games, worker count configurable
- Results flattened to CSV, one row per game, every GameRecord field plus the
  agent specs and config. **Append, never overwrite** — a crashed 10-hour run
  that loses its results is the worst outcome in this milestone
- Progress printed with an ETA
- CLI: `python -m v2.experiments.arena --a alphabeta:3 --b mcts:1000 --games 384 --config 8x8k5 --out results/ladder.csv`

### Done when
- [ ] 384 random-vs-random games in under 2 minutes on 4 workers
- [ ] Same seed → identical CSV
- [ ] Colour swap verified: exactly half the games have each agent as P1
- [ ] Killing it mid-run leaves a valid partial CSV that a resume continues
