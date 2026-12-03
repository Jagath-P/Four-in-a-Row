---
title: "experiments: Table A — Elo ladder"
labels: area:experiments, prio:P0
milestone: v2-experiments
assignee: SARTHAK
---

Files: `v2/experiments/elo.py`, `exp_ladder.py`. Depends on #14.

The headline table. Round-robin every agent against every other, fit Elo, print
it as markdown straight into the report.

### Ladder entries
`random`, `greedy`, `minimax:2`, `minimax:3`, `alphabeta:2`, `alphabeta:3`,
`alphabeta:4`, `mcts:1000`, `mcts:5000` — 9 agents, 36 pairings, 384 games each
is about 14k games. Budget the compute: run the cheap pairings first so there is
a partial table even if the full run does not finish.

### Elo fitting
Maximum likelihood under the logistic model, anchored at `random = 0`.
Confidence intervals by bootstrap over games — a plain win-rate CI understates
the uncertainty in a fitted rating. **Every rating in the table carries a CI.**
A ladder without error bars is the thing a grader circles.

### Table A
| Agent | Elo +/- 95% | vs Random | vs Greedy | vs AB-d2 | nodes/move | s/move | avg plies |

Expected shape: `random < greedy < minimax:2 ~ alphabeta:2 < alphabeta:3 < alphabeta:4`,
with `minimax:d` and `alphabeta:d` **statistically tied on strength** and far
apart on time. Say that explicitly in the write-up — it is the clean statement
that alpha-beta buys depth, not better play, and most reports get it muddled.

### Done when
- [ ] `results/ladder.csv` committed, plus `results/table_a.md`
- [ ] Every rating has a bootstrap CI
- [ ] Regenerable from the committed CSV with one command, no re-running games
- [ ] A matplotlib ladder plot with error bars in `results/`
