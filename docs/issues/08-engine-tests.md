---
title: "Engine test suite and invariant harness"
labels: area:engine, prio:P1
milestone: v2-engine
assignee: PRASHANT
---

File: `v2/tests/`. Depends on #5, #6.

The per-issue tests cover each module. This issue covers the things that only
break when the modules are combined, which is where the bugs that ruin
experiments actually live.

### Scope
- `conftest.py` with fixtures: the default config, a few named configs
  (`6x6k4`, `8x8k5`, `10x10k6`), and a board-from-string helper so tests can be
  written as ASCII art:
  ```
  board_from_str("""
      . . . . . .
      . 1 1 1 1 .
      . . 2 . . .
  """)
  ```
  This helper will get used by every test in the repo — make it pleasant
- `test_invariants.py`: a fuzz run of N random games across all configs,
  asserting after every single ply:
  - `on_board + reserve == P` for both players
  - `scores[i] < S` (or the game ended)
  - `turns_used[i] <= M`
  - the incremental Zobrist key equals a from-scratch recomputation
  - `legal_moves()` is non-empty
- `test_transpositions.py`: two different move orders reaching the same
  position produce the same key
- A `--fuzz-games` pytest option so CI runs 200 and anyone can run 50,000 locally

### Done when
- [ ] Fuzz passes 5,000 games across at least 4 configs with every invariant on
- [ ] Suite runs in under 60s in CI
- [ ] The board-from-string helper is used by at least the #4 and #5 tests

The incremental-key check is the one that matters most. A Zobrist bug does not
crash, it just silently corrupts the transposition table, and you will blame the
eval function for two days.
