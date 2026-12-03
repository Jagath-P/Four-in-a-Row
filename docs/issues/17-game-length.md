---
title: "experiments: game length and turn-cap sanity"
labels: area:experiments, prio:P2
milestone: v2-experiments
assignee: PRASHANT
---

File: `v2/experiments/exp_length.py`. Depends on #11. Also reads existing CSVs.

M=50 was a guess. This checks whether it is the right guess, which matters
because M controls both how often games end in an anticlimactic cap-out and how
long every other experiment takes to run.

### Scope
- Distribution of game length in plies, as a histogram per config
- `% games ending by the cap` vs `% ending on points`
- `% draws`
- All of it as a function of M, by replaying with M in {20, 30, 50, 80, 150}
- Also: how long until the first point is scored (is phase 2 too long before
  anything happens?)

### What a good M looks like
Low enough that games finish and experiments are cheap, high enough that the cap
is not deciding the outcome. Under 10% of games hitting the cap is a reasonable
target. If 60% of games cap out, the game is really being decided by a timer and
the rules need a push toward faster scoring.

### Done when
- [ ] `results/game_length.csv` + histograms
- [ ] A recommended M per config, with the reasoning
- [ ] RULES.md default updated if the recommendation differs from 50
