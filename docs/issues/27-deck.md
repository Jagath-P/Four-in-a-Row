---
title: "docs: presentation deck and demo script"
labels: area:docs, prio:P1
milestone: v2.0
assignee: PRASHANT
---

Depends on #24, #26. The thing actually being graded in the room.

### Deck
1. The problem with "another Connect 4", and what we changed
2. The rules in one slide — a diagram of the two phases, not a wall of bullets
3. Where each mechanic came from (the lineage slide from #26)
4. Why it cannot be solved: the 10^22 vs Connect 4's 4.5x10^12 comparison
5. The engine and the search, one slide each
6. The eval function — the originality slide, spend the most time here
7. Table A, the Elo ladder with error bars
8. Table B, what pruning bought: same strength, a fraction of the nodes
9. Table C, what the eval components bought
10. Table D, is the game fair
11. Findings including the negative ones
12. Future work

### Demo script
Written down and rehearsed, because live demos go wrong:
- Use the **Quick** preset (6x6, K=4, S=1). A full 8x8 game is too slow for the room
- A pre-recorded replay JSON of a good game as a fallback, loaded through the
  replay feature. If the live demo breaks, play the replay and keep talking
- Have the analysis overlay ready for "is it really searching?"
- Know your answer to "is this fair?" — it is Table D, with a number

### Done when
- [ ] Deck done 24h before the presentation, not the night before
- [ ] Demo rehearsed end to end at least twice, on the actual presentation machine
- [ ] Fallback replay recorded and committed
- [ ] Everyone can answer questions on the part they built
