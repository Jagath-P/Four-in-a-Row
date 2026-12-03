---
title: "Settle the open rule questions, and cut the config options that cause them"
labels: needs-decision, area:engine, prio:P0
milestone: v2-engine
assignee: SARTHAK
---

`docs/OPEN_QUESTIONS.md` lists five rule cases RULES.md does not cover. Each one
needs the engine to do *something*, and each one shapes `legal_moves()`, so they
have to be settled before #3 starts rather than patched afterwards.

The good news is that most of them are not really rule problems, they are
**option-surface problems**. Three of the four become unreachable if we ship
fewer configurations, and that is the fix: decide the rules, then shrink the
option table so the awkward cases cannot occur in the first place.

## The decision that removes most of the risk

Ship two supported configs and mark the rest experimental:

- **STANDARD** — 8x8, K=5, P=10, S=3, M=50, teleport moves, adjacent drops
- **QUICK** — 6x6, K=4, P=8, S=1, M=30 (for the demo, and for fast experiments)

With that, on STANDARD:

| Question | Status on STANDARD |
|---|---|
| Q1 phase-1 deadlock | essentially unreachable: 20 of 64 cells filled, and every empty cell being illegal needs four of your own pieces aligned next to all of them |
| Q2 stuck in phase 2 | **provably impossible**: teleport reaches any empty cell and there are always 44 of them |
| Q4 1-2-2 with odd P | **impossible**: validate `P` even in `GameConfig` |
| Q3 mandatory clearing | a one-line decision, no edge case either way |
| Q5 phase-2 first player | not a bug, a fairness question. One config flag, measured by #15 |

Only Q1 still needs a fallback, and a three-line one is enough: if no legal
placement exists, the player forfeits that piece to their reserve and play
passes on. It will almost never fire on STANDARD and it fires occasionally on
QUICK, which is fine — forfeiting to reserve is a sane outcome, not a crash.

Q2 still needs the `PASS` move implemented, because `one_step` stays available
as an experimental option and because the search must never be handed an empty
move list. It is five lines.

## What everyone needs to do

**Reply on this issue with agree / disagree.** The recommendations in
`docs/OPEN_QUESTIONS.md` win by default if nobody objects within a few hours —
#3 cannot start until this is closed and #3 blocks the whole repo.

### Done when
- [ ] All five questions answered in the thread
- [ ] RULES.md updated: the decisions, plus STANDARD and QUICK as the supported
      configs with the rest marked experimental
- [ ] Tagged `v2-rules-final`
