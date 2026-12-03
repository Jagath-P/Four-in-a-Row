---
title: "agents: heuristic evaluation function"
labels: area:agents, prio:P0
milestone: v2-bots
assignee: VIDIT
---

File: `v2/agents/evaluate.py`. Depends on #3 for the per-cell window index, but
the window-scoring logic can be written today against the stub signature.

**This is where the project's originality actually lives.** Alpha-beta is
textbook and every group has it. An eval function built around the mechanics
that are specific to this game is the part the report can claim as new, and it
is also what the whole of Table C (#14) measures. Spend the most time here.

### The classic part
For every precomputed K-window: count the mover's pieces `m` and the opponent's
`o`. A window with both is dead and contributes nothing. Otherwise add
`f(m)` and subtract `f(o)`, where `f` grows steeply — something like
`[0, 1, 10, 50, 200]` for K=5 — so that being one short of a line dominates.

### The parts specific to this game
These are the terms that make it this game's eval and not Gomoku's. Each one is
an independently switchable component because #14 ablates them one at a time:

- **Score and reserve terms.** `w_s * score_diff` plus `w_h * reserve_diff`. The
  sign of `w_h` is an open empirical question and an interesting one. Clearing a
  line takes K of your pieces off the board, and each drop costs a full turn to
  bring one back — under teleport moves a reserve piece may well be worth
  *less* than a piece already placed. Let #14 find the sign rather than assuming it
- **Reachability of gaps.** A window at K-1 with one gap is only a threat if some
  piece can reach that gap. Under `teleport` any piece can, so this term is near
  constant and the eval leans on the window counts; under `one_step` it is
  decisive and must check the 8 neighbours of the gap, plus reserve adjacency if
  the drop rule is `adjacent`. Implement both paths
- **Double threats.** Two windows at K-1 whose gaps are different cells cannot
  both be blocked in one turn, so that position is close to winning. Detect and
  weight separately — this is usually the single biggest Elo jump in a
  connect-game eval
- **Mobility.** `w_m * (my_legal_moves - their_legal_moves)`. Cheap under
  teleport, meaningful under one_step
- **Blocking.** Credit for sitting in a window the opponent needs

### Mechanics
- Weights live in a plain dict loaded from `v2/agents/weights.json`, so #14 can
  swap them and a future self-play tuner can write them
- Must be fast. It is called at every leaf. Use the per-cell window index from
  #3, and consider updating window counts incrementally inside `apply`/`undo`
  if profiling says the full sweep is the bottleneck

### Done when
- [ ] Anti-symmetric: `evaluate(s, 1) == -evaluate(s, 2)` on 1000 random positions.
      A non-symmetric eval makes negamax play differently as P1 and P2 and
      silently invalidates every fairness number
- [ ] A position with K-1 and a reachable gap scores far above the same position
      with the gap unreachable (one_step config)
- [ ] A double threat scores above two separate single threats
- [ ] Every component can be switched off individually via the weights dict
- [ ] Profiled: at least 20k evals/sec on 8x8
- [ ] Greedy using it beats Random >= 90%
