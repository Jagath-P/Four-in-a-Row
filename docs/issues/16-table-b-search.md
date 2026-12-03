---
title: "experiments: Table B — search feature ablation (pruning payoff)"
labels: area:experiments, prio:P1
milestone: v2-experiments
assignee: KAMALESH
---

File: `v2/experiments/exp_search.py`. Depends on #11, #12.

What each search feature actually bought. Measured on a **fixed set of 200
saved positions** rather than in games, so every variant searches exactly the
same inputs and the comparison is clean.

### Variants, cumulative
| Variant | nodes/move | s/move | b_eff | same move as plain minimax |
|---|---|---|---|---|
| plain minimax | | | | (baseline) |
| + alpha-beta | | | | should be 100% |
| + move ordering | | | | should be 100% |
| + transposition table | | | | should be 100% |
| + candidate filter | | | | may drop |
| + beam (full) | | | | may drop |

At depths 1-4. `b_eff = nodes^(1/d)`, the effective branching factor — the
number that shows pruning working in one figure.

The last column is the point of the table. The first four variants are sound and
must agree with plain minimax on every position; if one doesn't, it is a bug and
this experiment is how you find it. The last two are deliberately unsound, and
the disagreement rate is the price paid for the depth.

Also record **TT hit rate per depth**. This game transposes heavily in phase 2
because moves commute, so expect an unusually high rate — a good concrete
finding to call out.

### Done when
- [ ] `results/positions_200.json` committed (generated from real self-play games, not random boards)
- [ ] `results/table_b.md` + `results/search_ablation.csv`
- [ ] A `b_eff` vs depth plot, one line per variant
- [ ] The four sound variants verified at 100% agreement, or a bug filed
