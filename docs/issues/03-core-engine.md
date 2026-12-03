---
title: "core: the whole game engine — config, state, lines, moves"
labels: area:engine, prio:P0
milestone: v2-engine
assignee: VIDIT
---

Files: `v2/core/config.py`, `state.py`, `lines.py`, `moves.py`. Depends on #2
only (the stubs). **Blocks every other issue in the repo.**

This was originally three separate issues owned by three people. It is one issue
with one owner because it is a hard dependency chain — move generation cannot be
written before line detection, which cannot be written before the state
representation — and splitting a chain across three people who are each busy at
different hours of the day means two of them wait. One person, one sitting,
today. Everyone else is working against the stubs from #2 in the meantime.

Target is around 600-700 lines. Do it in the order below and commit after each
part, so if you run out of time the group can see exactly where it stopped.

---

## Part 1 — `config.py`

Frozen dataclass: `N, K, P, S, M, opening, move_type, drop_rule, phase2_first`.
Validate on construction with useful messages: `6 <= N <= 10`, `4 <= K <= 6`,
`P >= K+2`, `P` even, `2*P <= N*N`, `1 <= S <= 5`, `M >= 1`. Enums, not strings,
for the three mode fields.

Ship two named configs and mark everything else experimental:
`STANDARD = 8x8, K=5, P=10, S=3, M=50, teleport, adjacent drops` and
`QUICK = 6x6, K=4, P=8, S=1, M=30`. See #1 — restricting the shipped options is
what makes three of the four open rule questions unreachable.

## Part 2 — `state.py`

- Board as a flat `list[int]` of length `N*N`, 0 empty / 1 / 2. Not nested lists;
  the search touches this millions of times and flat index arithmetic is faster
- `to_move`, `phase`, `reserves: [int,int]`, `scores: [int,int]`,
  `turns_used: [int,int]`, `placements_made`
- Zobrist key maintained **incrementally** by apply/undo, never recomputed.
  The table covers `(cell, player)`, `to_move`, `phase`, `reserves`, `scores`
  and `turns_used`, seeded from a fixed constant
- `__str__` printing a readable board with coordinates. You will stare at this
  for hours while debugging; make it good

`turns_used` and `scores` **must** be in the key. The turn cap means the same
board is a different node depending on how many turns remain, so leaving them
out makes the transposition table hand back a score computed under a different
deadline. That does not crash — it just makes the bot play nonsense and you will
spend a day blaming the eval function.

## Part 3 — `lines.py`

- At config time precompute every K-window (runs of K cells along rows, columns
  and both diagonals), **and** a per-cell index of the windows containing it.
  The eval calls this constantly; without the index it is unusably slow
- Build the precomputed list as **patterns**, not windows. Only lines are
  enabled, but the TA floated square shapes, and a pattern type from day one
  makes that an afternoon later instead of a rewrite
- `find_runs(state, player)` returning **maximal** runs of length >= K
- `clear_runs(state, player, runs)` removing the union of all cells in any run,
  one point per run, one reserve piece per cell removed

Rules to get right: a run longer than K is **one** line and the whole run goes;
two disjoint lines in one turn score 2; two crossing lines score 2 and the shared
cell is removed once; only the mover's own pieces count.

**No loop in `clear_runs`.** Clears cannot cascade and this is provable, not an
assumption: removing pieces can only shorten or split runs, never lengthen one.
Find once, clear once.

## Part 4 — `moves.py`

`Move(kind, frm, to)` with kind `PLACE | MOVE | DROP | PASS`. Slotted class or
namedtuple — it gets allocated millions of times.

`legal_moves(state)`:
- Phase 1: every empty cell, minus placements that would complete K, checked via
  the per-cell window index rather than a full board scan. If the result is
  empty, apply the #1 fallback
- Phase 2, exactly one of: `MOVE` a piece to any empty cell (`teleport`) or to
  one of 8 neighbours (`one_step`); `DROP` from reserve onto an empty cell
  adjacent to one of your own (`adjacent`) or anywhere (`anywhere`), and
  anywhere if you have no pieces on the board; `PASS` only when nothing else is
  legal
- Never return an empty list

`apply(state, move) -> UndoRecord` mutates in place and is where clearing,
scoring, turn counting and the phase transition happen, in that order.
`undo(state, rec)` restores everything exactly, Zobrist key included. Not
copy-on-write: a depth-4 search visits millions of nodes and copying the board
at each one is the difference between depth 4 and depth 2.

---

## Done when

- [ ] A start state constructs for `STANDARD` and `QUICK`, and each invalid
      config in the Part 1 list raises
- [ ] Line tests, each a hand-built board with the expected result written out:
      exactly K in all four directions; a run of K+1 and K+2 scoring once with
      the whole run removed; two disjoint lines scoring 2; two crossing lines
      scoring 2 with the shared cell removed once; a mixed-colour line scoring 0;
      K-1 scoring 0; reserve gain equal to cells removed every time
- [ ] Property test, 1000 random self-play games: every generated move is legal,
      and `apply` then `undo` restores board, reserves, scores, turns_used and
      the Zobrist key byte for byte
- [ ] Invariant asserted after every apply: `on_board + reserve == P` per player
- [ ] No phase-1 move ever completes a line
- [ ] **One position hand-counted on paper**, with the exact legal-move count
      asserted, for teleport and for one_step

That last one is the highest-value test in the project. If move generation is
subtly wrong, every experiment afterwards measures the wrong game and the tables
look completely plausible.
