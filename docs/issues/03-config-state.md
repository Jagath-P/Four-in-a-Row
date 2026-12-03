---
title: "core: GameConfig, GameState and Zobrist hashing"
labels: area:engine, prio:P0
milestone: v2-engine
assignee: VIDIT
---

Files: `v2/core/config.py`, `v2/core/state.py`

The foundation everything else is written against, so it is worth getting the
representation right before anything depends on it.

### GameConfig
Frozen dataclass: `N, K, P, S, M, opening, move_type, drop_rule`, plus the
phase-2 first-player option from Q5. Validate on construction and raise with a
useful message:
- `6 <= N <= 10`, `4 <= K <= 6`, `P >= K + 2`, `2*P <= N*N`, `1 <= S <= 5`, `M >= 1`
- enums (not strings) for `opening`, `move_type`, `drop_rule`

### GameState
- Board: flat `list[int]` of length `N*N`, 0 empty / 1 / 2. Not a list of lists
  — the search touches this millions of times and index arithmetic is faster
- `to_move`, `phase`, `reserves: [int, int]`, `scores: [int, int]`,
  `turns_used: [int, int]`, `placements_made` for phase-1 sequencing
- `zobrist_key` maintained **incrementally** by `apply`/`undo`, never recomputed
- `__str__` that prints a readable board with coordinates — you will stare at
  this for hours while debugging, make it good

### Zobrist table
Random 64-bit ints seeded with a fixed constant for reproducibility, covering
`(cell, player)`, `to_move`, `phase`, `reserves`, `scores`, and `turns_used`.

`turns_used` and `scores` **must** be in the key. The turn cap means the same
board is a different node depending on how many turns are left; leaving them
out makes the transposition table return scores computed under a different
deadline. See ARCHITECTURE.md for why.

### Done when
- [ ] A start state constructs for every combination of the option table in RULES.md
- [ ] Each invalid config in the validation list raises
- [ ] `copy()` round-trips: equal board, equal key, mutating the copy does not touch the original
- [ ] Two states reached by different move orders have the same key (test added once #05 lands)
