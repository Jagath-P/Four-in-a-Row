---
title: "agents: Agent interface, Random and Greedy baselines"
labels: area:agents, prio:P1
milestone: v2-bots
assignee: JAGATH
---

Files: `v2/agents/base.py`, `random_agent.py`, `greedy.py`. Depends on #2 (the
stubs) to write, #3 to run.

`RandomAgent` only calls `legal_moves`, so it can be written and tested the
moment the stubs are up. `GreedyAgent` needs `evaluate` from #7 to score well,
but it can be written against the signature and verified against a placeholder
eval that returns the piece-count difference.

The bottom two rungs of the Elo ladder. Random anchors the Elo scale at 0, and
Greedy is what proves the eval function is worth anything.

### base.py
The `Agent` protocol from ARCHITECTURE.md, plus a `Budget` type carrying either
a time limit, a node limit or a fixed depth, and a `stats()` dict every agent
fills in (`nodes`, `time_s`, `depth_reached`). The experiments read `stats()`
for the nodes/move and s/move columns in every table, so every agent must fill
it even if some fields stay zero.

### RandomAgent
Uniform over `legal_moves()`, seeded from its own `random.Random` instance so
games are reproducible and parallel workers do not share state.

### GreedyAgent
Depth-1: apply each legal move, call `evaluate()`, keep the best, break ties
randomly. Random tie-breaking is not a detail — without it two Greedy agents
play the same game every time and the match tells you nothing.

### Done when
- [ ] Both play full games under every config in the option table
- [ ] Neither ever returns an illegal move across 1000 games
- [ ] Greedy beats Random at >= 90% over 384 games (if not, the eval in #7 is wrong, not this)
- [ ] Same seed → same game
