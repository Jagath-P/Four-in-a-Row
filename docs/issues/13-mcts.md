---
title: "agents: MCTS / UCT"
labels: area:agents, prio:P2
milestone: v2-bots
assignee: KAMALESH
---

File: `v2/agents/mcts.py`. Depends on #5, #10. Start only after #11 is merged.

The second search family, and the most useful contrast in the report: it needs
no hand-written eval, so putting it against alpha-beta separates "our search is
good" from "our eval is good". Those are different claims and the ablation
should be able to tell them apart.

### Scope
- UCT: selection with `Q + c * sqrt(ln(N)/n)`, expansion, playout, backprop
- Budget by iterations **and** by time, so it can be matched against alpha-beta
  on equal time (the fair comparison) and on equal nodes (the interesting one)
- **Biased playouts.** Uniform-random playouts are close to useless here: with
  ~440 legal moves in phase 2, random play almost never completes a line, so
  every playout returns a near-random result. Instead sample from the top-k
  moves by `evaluate()`, or use epsilon-greedy. Report both — "we tried uniform
  playouts and they did not work, here is the win rate" is a genuine finding and
  exactly the kind of negative result that earns marks
- The turn cap M guarantees playouts terminate, so no depth limit is strictly
  needed. Add one anyway as a safety net and record how often it fires

### Done when
- [ ] Beats Random >= 95% at 1000 iterations
- [ ] Beats Greedy at 1000 iterations
- [ ] Uniform vs biased playouts measured head to head, 384 games, result written up
- [ ] Equal-time match against alpha-beta depth 3 recorded for the ladder
- [ ] `stats()` reports iterations, playout depth, tree size
