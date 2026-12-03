---
title: "agents: plain minimax with no pruning (ablation baseline)"
labels: area:agents, prio:P1
milestone: v2-bots
assignee: KAMALESH
---

File: `v2/agents/minimax.py`. Depends on #5, #10.

Fixed-depth negamax with **no** pruning and **no** transposition table. This is
deliberately the slow one: it is the baseline row of Table B (#16), and it is
also the correctness oracle for #12, since alpha-beta must return the same value
as plain minimax at the same depth. If it doesn't, alpha-beta is broken.

### Scope
- `negamax(state, depth) -> (value, best_move)`, recursing with `apply`/`undo`
- Counts every node visited and exposes it in `stats()`
- No ordering, no caching, no beam, no candidate filter. Resist the urge
- Depth as a constructor arg, so `Minimax(depth=2)` and `Minimax(depth=3)` are
  separate ladder entries

### Done when
- [ ] Beats Greedy at depth 2 over 384 games
- [ ] Node count at depth d is close to the branching factor to the power d
      (sanity check that nothing is secretly pruning)
- [ ] On 100 saved positions, records value and best move to a JSON fixture that
      #12 asserts against

That fixture is the deliverable that matters. Without it there is no way to know
whether a fast alpha-beta is fast because it prunes or fast because it is wrong.
