---
title: "core: line detection and clearing"
labels: area:engine, prio:P0
milestone: v2-engine
assignee: VIDIT
---

File: `v2/core/lines.py`. Depends on #3.

The subtlest logic in the engine and the easiest place to hide a bug that only
shows up as the AI making inexplicable moves. Test it hard.

### Scope
- At config time, precompute the list of all K-windows (every run of K cells
  along a row, column or either diagonal). Build this as a list of **patterns**,
  not windows — the TA floated square shapes as an alternative scoring pattern,
  and if the type is a pattern from day one that becomes an afternoon's work
  later instead of a rewrite
- Also precompute, per cell, the windows containing it — the eval and the
  incremental line check both need it and it is the difference between fast and
  unusable
- `find_runs(state, player) -> list[list[int]]` returning **maximal** runs of
  length >= K
- `clear_runs(state, player, runs)` removing the union of all cells in any run,
  adding one point per run and one reserve piece per removed cell

### Rules to get right
- A run longer than K is **one** line, and the whole run is removed
- Two separate lines in one turn score 2 points
- Two crossing lines score 2 points and the shared cell is removed once
- Only the mover's own pieces form their lines
- Clears do not cascade, and this is provable, not an assumption — removing
  pieces can only shorten or split runs, never lengthen one. So **no loop**:
  find once, clear once. See the note in `docs/OPEN_QUESTIONS.md`

### Done when
Unit tests, each a hand-built board with the expected output written out:
- [ ] Exactly K in a row, in all four directions
- [ ] A run of K+1 and of K+2 → one point, whole run removed
- [ ] Two disjoint lines in one turn → 2 points
- [ ] Two crossing lines → 2 points, shared cell removed once, reserve count correct
- [ ] A line of K made of mixed pieces → 0 points
- [ ] K-1 in a row → 0 points
- [ ] Reserve gain equals the number of cells removed, every time
