---
title: "agents: alpha-beta with iterative deepening, TT and move ordering"
labels: area:agents, prio:P0
milestone: v2-bots
assignee: VIDIT
---

File: `v2/agents/alphabeta.py`. Depends on #10, #11.

The main agent, and the top of the ladder. Every feature below is an
independently switchable flag, because Table B (#16) turns them on one at a time
and reports what each one bought.

### Features, in the order they should be built
1. **Alpha-beta** on top of negamax. Must return the same value as #11 at the
   same depth — that is the only correctness test that exists for search
2. **Move ordering.** Takes the cost from roughly `b^d` to `b^(d/2)`, so it is
   worth more than everything else here combined. Order: the TT move first,
   then moves that immediately complete a line, then moves that block an
   opponent line, then killer moves, then shallow-eval order
3. **Transposition table.** Zobrist-keyed dict storing `(depth, flag, value,
   best_move)` with exact/lower/upper bound flags. This game transposes
   constantly — in phase 2 any two moves can be played in either order and reach
   the same board — so the TT should pay off unusually well here. Say that in
   the report, with the numbers from #16 behind it. Bound the size and evict
   oldest
4. **Iterative deepening.** Search depth 1, 2, 3... until the time budget runs
   out, returning the best move from the last completed depth. Feeds the TT with
   good ordering from the previous iteration, which is most of why ordering works
5. **Candidate filter.** Only consider destinations within 2 cells of any piece
   on the board (Gomoku engines do this). Cuts branching roughly 5x
6. **Beam.** Below the top 2 plies, search only the best ~20 moves by shallow eval

Features 5 and 6 are not sound — they can miss the best move. That is fine and
worth being upfront about in the report: they trade exactness for depth, and
Table B shows the trade. Keep them off by default in the correctness tests.

### Done when
- [ ] With features 2-6 off, matches the #11 fixture exactly on all 100 positions
- [ ] With ordering + TT on, same best move as #11 on those positions with at
      least 5x fewer nodes at depth 3
- [ ] Reaches depth 4 within 5s per move on 8x8 with everything on
- [ ] Respects a time budget — never overruns it by more than 10%
- [ ] `stats()` reports nodes, time, depth reached, TT hit rate, per depth
- [ ] Beats plain Minimax at equal depth on time-to-move by a wide margin, and
      ties it on result
