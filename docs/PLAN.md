# Plan

27 issues in `docs/issues/`, created on GitHub by `scripts/create_issues.sh`.
Submission is 7 Dec, presentation 8 Dec.

## Critical path

Four issues that block other people. If one of these slips, say so on the issue
the same day rather than at standup, because somebody is sitting idle waiting.

```
#2 scaffolding ──► #3 state ──► #4 lines ──► #5 moves ──► #6 referee ──► everything
                                                  │
                                                  └──► #10 eval ──► #12 alpha-beta
```

`#2` first, because it merges every module as a stub with the signatures filled
in. After that everyone can write against a real import instead of waiting for
someone else's file to appear. `#5 moves` is the narrowest point — every agent
and the whole web layer sit behind it.

## Order of work

**Day 1 — engine.** `#1` rule decisions (everyone replies, defaults win by end
of day) and `#2` scaffolding land first, then `#3`, `#4`, `#5`, `#6` in that
order. `#7` openings and `#8` tests follow behind. Tag `v2-engine`.

**Day 2 — bots.** `#9` baselines and `#10` eval start as soon as `#5` is in.
`#11` plain minimax before `#12` alpha-beta, because `#11` produces the fixture
`#12` is checked against. `#13` MCTS last. Tag `v2-bots`.

**Day 3 — experiments.** `#14` arena first, it is the only thing the other six
depend on. Then `#15`–`#18` in parallel. **Start the long runs before going to
bed** — Table A is roughly 14,000 games and it is the one the report leads with.
`#19` and `#20` read the CSVs the others produced, so they cost almost nothing.
Tag `v2-experiments`.

**Day 4 — frontend and writing.** `#21` API, then `#22` and `#23` together.
`#26` README and report, `#27` deck. Tag `v2.0`.

The frontend going last is deliberate. It is the most visible part and the most
tempting thing to start on, but it is also the only part that cannot be
parallelised against an engine that does not exist yet, and every hour spent on
CSS before `#14` runs is an hour the experiments do not get.

## If time runs out

Cut in this order, from the top: `#25` analysis overlay, `#20` turn-cap
experiment, `#13` MCTS, `#17` Table C.

Protect these four at all costs — they are the submission:
- `#5` move generation, correct and tested
- `#12` alpha-beta, working
- `#15` Table A, the Elo ladder with confidence intervals
- `#23` a UI someone can actually play

## Commits and tags

- One feature per commit, from the person who wrote it. The TA reads the history
  to see who did what, so a single giant commit from one account looks bad
- Reference the issue in the message: `core: line detection and clearing (#4)`
- Branch per issue, PR into main, somebody else reviews. With five people on one
  repo for four days, pushing straight to main will cost more time in conflicts
  than reviews cost
- `git pull` before starting anything. The `v1/` move rewrote every path
- Tags at each milestone: `v2-engine`, `v2-bots`, `v2-experiments`, `v2.0`.
  Pushed tags are awkward to change, so do not move or rename them afterwards
- Draft a GitHub Release for `v2.0` at the end, the way `v1.0` was done

## The four tables

The report is built around these. Each has an owner and an issue.

| | What it shows | Issue |
|---|---|---|
| **A** | Elo ladder: random → greedy → minimax → alpha-beta → MCTS, with CIs | #15 |
| **B** | What each search feature bought: nodes, time, effective branching factor | #16 |
| **C** | What each eval component bought — the originality table | #17 |
| **D** | Is the game fair: P1 win rate across openings and board configs | #18 |

Minimum **384 games per cell**. At n=10 the 95% interval on a win rate is about
+/-31%, which cannot distinguish anything; 384 brings it to about +/-5%.
