---
title: "Settle the 5 open rule questions before any engine code"
labels: needs-decision, area:docs, prio:P0
milestone: v2-engine
assignee: SARTHAK
---

`docs/OPEN_QUESTIONS.md` lists five cases that RULES.md does not cover, each
with a recommendation. All five are reachable in a normal game and the engine
has to do something in each, so they decide the shape of `legal_moves()`.
Changing them after move generation is written means rewriting it.

- Q1 phase-1 deadlock (no legal placement exists)
- Q2 can a player be stuck in phase 2 (needs a PASS move)
- Q3 is clearing mandatory
- Q4 1-2-2 when P is odd
- Q5 who moves first in phase 2

**Everyone reply on this issue with agree / disagree per question.** Defaults in
the doc win if nobody objects by end of day.

### Done when
- [ ] All five answered in the thread
- [ ] RULES.md updated with the decisions
- [ ] Tagged `v2-rules-final`
