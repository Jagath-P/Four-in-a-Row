---
title: "experiments: Table D — fairness across openings and board configs"
labels: area:experiments, prio:P1
milestone: v2-experiments
assignee: SARTHAK
---

File: `v2/experiments/exp_fairness.py`. Depends on #7, #14.

Is the game we invented actually fair? The question cannot be answered by
reasoning, only measured, and measuring it is the part of the report that is
about *our game design* rather than about textbook search.

### Grid
- Openings: `alternate`, `1-2-2`, `pie`
- Phase-2 first player: the Q5 options
- Configs: `(N,K)` over `6x6 K=4`, `7x7 K=5`, `8x8 K=5`, `9x9 K=5`, `10x10 K=6`
- Agent: `alphabeta:3` on both sides, 384 games per cell, colours swapped

### Table D
| N x N | K | opening | phase2 first | P1 win% +/- CI | draw% | cap-hit% |

Plus a heatmap of P1 win rate over the `(N,K)` grid, one panel per opening.

### What this is testing
Connect 4 is a first-player win and so is Gomoku on 15x15, so the prior is
strongly that P1 is favoured here too. The claim worth making is that **1-2-2
measurably shrinks the gap**, with a CI tight enough to back it. If 1-2-2 turns
out not to help, report that — a measured negative result about your own design
reads far better than an unsupported assertion that the game is balanced.

Also check occupancy: at 2P/N^2 below ~25% the players build lines in separate
corners and never interact, and above ~40% under `one_step` nothing can move.
Report win rate against occupancy and use it to justify the default config.

### Done when
- [ ] `results/fairness.csv` + `results/table_d.md`
- [ ] Heatmap figure per opening
- [ ] A one-paragraph verdict: is it fair, which opening is fairest, which
      config we ship as the default and why
