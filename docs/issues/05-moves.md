---
title: "core: move generation, apply and undo"
labels: area:engine, prio:P0
milestone: v2-engine
assignee: KAMALESH
---

File: `v2/core/moves.py`. Depends on #3, #4. Blocks every agent, so it is the
critical path — shout early if it slips.

### Move type
`Move(kind, frm, to)` where kind is `PLACE | MOVE | DROP | PASS`. Keep it a
slotted class or a namedtuple; it gets allocated millions of times.

### legal_moves(state)
Phase 1:
- every empty cell, **minus** any placement that would complete K in a row
  (RULES.md), using the per-cell window index from #4 rather than a full scan
- if the result is empty, apply the Q1 decision from #1

Phase 2, exactly one of:
- `MOVE`: one of your pieces to any empty cell (`teleport`), or to one of the 8
  neighbours (`one_step`)
- `DROP`: if reserve > 0, an empty cell adjacent to one of your own pieces
  (`adjacent`), or any empty cell (`anywhere`). If you have no pieces on the
  board, anywhere
- `PASS`: only when nothing else is legal (Q2)

### apply / undo
`apply` mutates and returns an `UndoRecord`; `undo` restores the state exactly,
Zobrist key included. Not copy-on-write — see the performance note in
ARCHITECTURE.md. `apply` is also where clearing, scoring, turn counting and the
phase transition happen, in that order.

### Done when
- [ ] Property test: 1000 random self-play games, assert every returned move is
      legal, and `apply` then `undo` restores board, reserves, scores,
      turns_used and key byte-for-byte
- [ ] Invariant asserted after every apply: `on_board + reserve == P` per player
- [ ] No move is ever generated that completes a line in phase 1
- [ ] `legal_moves` is never empty (PASS backstops it)
- [ ] Move counts on a known position match a hand count, for teleport and one_step

Hand-count one position on paper and assert the exact number. It is the single
highest-value test in the project — if move generation is subtly wrong every
later experiment measures the wrong game.
