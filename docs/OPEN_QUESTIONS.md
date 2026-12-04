# Open rule questions

> **All five are settled (#1). Every recommendation below was taken as written,
> nobody objected, and all five are implemented and tested.** RULES.md is now
> the authority on the decisions; this file is kept for the reasoning behind
> them, which the report uses.
>
> | | Decision | Where it lives |
> |---|---|---|
> | Q1 | No legal placement: pass, the piece forfeits to your reserve | `legal_moves` returns `PASS_MOVE` in placement; `apply` credits the reserve |
> | Q2 | `PASS`, legal only when nothing else is, consumes a turn | `MoveKind.PASS`; unreachable under `teleport` |
> | Q3 | Clearing is mandatory and automatic | `clear_runs`, called from `apply` |
> | Q4 | P must be even | `GameConfig.__post_init__` rejects odd P |
> | Q5 | A config option, measured rather than asserted | `Phase2First`, swept in Table D (#15) |
>
> Supported configurations are STANDARD and QUICK; everything else is
> experimental. See RULES.md.

RULES.md is good enough to start on, but these cases are not covered and the
engine has to do *something* in each of them. Every one of them is reachable in
a normal game, not a theoretical edge case. Decide them before the engine is
written; changing them afterwards means rewriting move generation.

Each item has a recommendation so this can be settled in one sitting.

## The cheap fix: ship fewer options

Before reading the five questions, note that most of them are an option-surface
problem rather than a rules problem. The option table in RULES.md allows a large
space of configurations, and the awkward cases all live in its corners. Shipping
two supported configs makes three of the four unreachable:

- **STANDARD** — 8x8, K=5, P=10, S=3, M=50, teleport moves, adjacent drops
- **QUICK** — 6x6, K=4, P=8, S=1, M=30, for the demo and for fast experiments

On STANDARD, Q2 is provably impossible, Q4 is impossible if `GameConfig`
validates `P` as even, and Q1 is close enough to impossible that a three-line
fallback covers it. Everything else stays available as an experimental option
for the fairness experiment to sweep, it just is not what the game ships as.

Decide the rules anyway — the engine still needs defined behaviour, and the
experiments deliberately run the experimental configs. But the amount of careful
edge-case work needed drops a lot.

---

### Q1. Phase 1 deadlock: a player has no legal placement

RULES.md says a placement that would complete K in a row is illegal. On a
crowded board every empty cell can be illegal. This is not rare: on 6x6 with
K=4 and P=10, 20 of 36 cells are filled by the end of placement, and the last
few placements are very constrained.

- **Recommended**: the player passes that placement and forfeits the piece to
  their reserve. Phase 1 still ends when no legal placements remain for either
  player, and the extra piece is usable in phase 2. No special-casing anywhere.
- Alternative: allow the line-completing placement, but it neither scores nor
  clears. Cheap to implement, but it puts a dead K-line on the board that the
  eval function has to understand, which is worse.

### Q2. Can a player be stuck in phase 2?

With teleport moves, never — the board has 2P ≤ 20 pieces and at least 16 empty
cells, so some move always exists. With one-step (king) moves, every one of your
pieces can be boxed in, and if the drop rule is `adjacent` your reserve may have
nowhere to go either.

- **Recommended**: add a `PASS` move, legal only when no other move is legal. It
  consumes one of your M turns. Needed anyway so the search never sees an empty
  move list.

### Q3. Is clearing mandatory?

Unstated. If it were optional, a player could sit on a completed line as a
permanent threat, which makes the game much harder to evaluate.

- **Recommended**: mandatory and automatic. Lines clear at the end of the turn
  that completes them, always.

### Q4. 1-2-2 when P is odd

The sequence only works out evenly for even P. With P = 10 it is
`1, 2,2, 2,2, 2,2, 2,2, 2,2, 1` — P1 gets 6 turns, P2 gets 5, both end with 10
pieces. But RULES.md allows any P ≥ K+2, so P=7 is legal and the pattern breaks.

- **Recommended**: general rule — P1 places 1, then both alternate placing 2,
  and any player who has fewer than 2 pieces left places just 1. Works for every
  P. Write it as a test, not as a comment.

### Q5. Who moves first in phase 2?

RULES.md says the player who did not place last. Under 1-2-2 with even P, P2
always places last, so **P1 moves first in both phases**. The 1-2-2 opening
exists specifically to cancel P1's first-move advantage, and this may hand part
of it straight back.

- **Recommended**: make it a config option (`phase2_first: p1 | p2 | not-last`)
  and let the fairness experiment decide. This is a free extra row in the
  ablation table and it is exactly the kind of thing the report should measure
  rather than assert.

---

## Two things that do *not* need deciding

Worth writing into the report, because they look like problems and are not.

**Clears cannot cascade.** In Candy Crush a clear drops new pieces in and can
trigger another match. Here it cannot. A run is a maximal set of consecutive
own pieces along a line; removing pieces can only shorten or split runs, never
lengthen one. So no clear can create a new run of K, for either player. One
clear per turn, provably. This is why `clear_runs()` needs no loop.

**Piece count is conserved.** For each player, `pieces_on_board + reserve == P`
at all times (plus any pieces forfeited under Q1). Assert this after every
`apply` in the test suite — it catches most clearing and undo bugs immediately.

---

## Deferred, only if time allows

- Square / other shapes as scoring patterns instead of just lines. The TA
  raised this. It generalizes cleanly if `lines.py` precomputes a list of
  *patterns* rather than a list of *windows*, so build it that way from the
  start even though only lines are enabled.
- Cross-shaped double lines scoring 2 are already in RULES.md and should stay.
