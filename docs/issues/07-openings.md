---
title: "core: openings — 1-2-2, alternate, pie rule"
labels: area:engine, prio:P1
milestone: v2-engine
assignee: PRASHANT
---

File: `v2/core/openings.py`. Depends on #5.

Phase-1 turn order is a strategy object, not an `if` chain inside the referee,
because the fairness experiment (#18) swaps between all three and that is one of
the headline rows of the report.

### The three openings
- **alternate**: 1 piece each, turn about. The naive baseline the other two are
  measured against
- **1-2-2**: P1 places 1, then players alternate placing 2, and a player with
  only 1 piece left places 1. For P=10 that is `1, 22, 22, 22, 22, 22, 1` — P1
  takes 6 turns, P2 takes 5, both end on 10. Must work for odd P too (Q4 in
  `docs/OPEN_QUESTIONS.md`), so derive the sequence, do not hardcode it
- **pie rule**: P1 makes the first placement, then P2 chooses either to continue
  as P2 or to swap sides. Needs a `SWAP` pseudo-move that agents can return, and
  a UI prompt (#24)

Also implement the Q5 config option for who moves first in phase 2.

### Done when
- [ ] For every opening and every P from K+2 to 12, both players finish phase 1
      with exactly P pieces placed or forfeited
- [ ] 1-2-2 sequence for P=10 matches the one written above, asserted literally
- [ ] Odd P (test P=7 and P=9) produces a valid sequence
- [ ] Pie rule: swapping and not swapping both produce a legal phase-2 start state
