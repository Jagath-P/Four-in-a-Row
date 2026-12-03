---
title: "experiments: snowball test — does scoring first predict winning?"
labels: area:experiments, prio:P1
milestone: v2-experiments
assignee: PRASHANT
---

File: `v2/experiments/exp_snowball.py`. Depends on #14. Reads existing CSVs, so
it is cheap — no new games needed if #15 and #18 have already run.

Our scoring mechanic creates a feedback loop and the direction is not obvious,
which is exactly what makes it worth measuring.

### The question
`P(win | scored first)`. If it is well above 50%, the leader snowballs and the
game is a runaway. If well below 50%, scoring is actually a handicap.

### The reasoning that makes this interesting
Under **one_step** moves, a reserve drop reaches any legal cell while a move
reaches only a neighbour, so reserve pieces are strictly stronger and scoring
should snowball. Under **teleport**, a move already reaches anywhere, so
clearing just removes K of your pieces from the board and each drop costs a full
turn to bring one back — scoring may leave you temporarily *weaker*. The
prediction is therefore that the effect reverses sign between the two move
types. Measure it and find out.

### Breakdown
`P(win | scored first)` split by: move type (teleport / one_step), drop rule
(adjacent / anywhere), S (1, 2, 3, 5), and agent strength. All with CIs.

### Done when
- [ ] `results/snowball.csv` + a plot
- [ ] A stated verdict with a number: which way the effect goes, how large, and
      whether S should change as a result
- [ ] If it does snowball badly, open a follow-up issue proposing a fix
      (catch-up drop for the trailing player, or a smaller S)
