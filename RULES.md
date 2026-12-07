# Game rules (v2)

A two-player connect game on a fixed grid, played in two phases: place, then move. Lines that get completed are cleared like in Candy Crush and score a point. The cleared pieces come back as reserves you can drop in later.

## Board and pieces

- Square board, N x N (default 8 x 8)
- Each player has P pieces (default 10)
- A line is K or more of your own pieces in a row: horizontal, vertical or diagonal (default K = 5)

## Phase 1: placement

- Players place pieces on any empty cell; nothing drops with gravity
- Turn order is 1-2-2: P1 places 1 piece, then each player places 2 per turn, and P1's final turn is 1 piece, so both players end with P on the board
- The 1-2-2 schedule is defined for every even P: P1 places 1, then both players alternate placing 2, and a player with only 1 piece left places 1. P is required to be even (`GameConfig` rejects an odd P), which is what keeps the schedule from breaking
- You cannot complete a line during placement; a placement that would make K in a row is illegal
- **If you have no legal placement at all**, you pass that placement and the piece goes to your reserve, where it is usable in phase 2. Phase 1 still ends when neither player has a legal placement left
- Phase 1 ends when all 2P pieces are on the board. Who moves first in phase 2 is the `phase2_first` option below

## Phase 2: movement

Each turn you do exactly one of these:

1. Move: pick up one of your pieces and put it on any empty cell
2. Drop: if you have reserve pieces, place one on an empty cell next to one of your own pieces (any of the 8 neighbours). If you have no pieces on the board, you can drop anywhere
3. Pass: **only** when neither of the above is legal. It still consumes one of your M turns

Pass cannot occur under `teleport` moves: the board holds 2P pieces and at least N^2 - 2P empty cells, so some move always exists. It is reachable under `one step` moves, where all of your pieces can be boxed in and an `adjacent` drop can have nowhere to go.

## Clearing and scoring

- Clearing is mandatory and automatic. You cannot decline it to sit on a completed line as a standing threat
- After your turn, if you have K or more in a row, that line is removed and you score 1 point
- A run longer than K counts as one line, and the whole run is removed
- If one turn makes two lines, each scores 1 point, and every piece in either line is removed
- Removed pieces go to the scorer's reserve
- Only your own pieces can form your lines

## End of game

- First player to S points wins immediately (default S = 3)
- Each player gets at most M turns in phase 2 (default M = 50). When both have used them up, the player with more points wins, and equal points is a draw
  - M = 50 is generous rather than tight. On SMALL, #17 swept M over 20, 30, 50
    and 80 at 384 games each: phase 2 uses 3.2 turns per player under teleport
    and 4.8 under one-step, so no game came near even the smallest cap. The
    default is left at 50 because that sweep covers 6x6 only, and the one
    measurement that touches 8x8 points the other way - Table D saw 29.9% of
    one-step games there decided by the cap

## Options (chosen before the game starts)

| Option | Default | Allowed |
|---|---|---|
| Board size N | 8 | 6 to 10 |
| Line length K | 5 | 4 to 6 |
| Pieces per player P | 10 | even, at least K + 2, and 2P <= N^2 |
| Points to win S | 3 | 1 to 5 |
| Turn cap M | 50 | at least 1 |
| Opening | 1-2-2 | 1-2-2, alternate, pie rule |
| Move type | teleport | teleport, one step (king move) |
| Drop rule | adjacent | adjacent, anywhere |
| Phase-2 first player | not-last | p1, p2, not-last (whoever did not place the final piece) |

## Supported configurations

The option table above is a large space and the awkward rule cases all live in
its corners. Two configurations are **supported** — they are what the game
ships as and what the demo runs. Everything else is **experimental**: it is
implemented and the experiments deliberately sweep it, but it is not the game.

| | N | K | P | S | M | Opening | Moves | Drops | Use |
|---|---|---|---|---|---|---|---|---|---|
| **STANDARD** | 8 | 5 | 10 | 3 | 50 | 1-2-2 | teleport | adjacent | the game |
| **DEMO** | 6 | 4 | 6 | 2 | 30 | 1-2-2 | teleport | adjacent | the presentation |
| QUICK | 6 | 4 | 6 | 1 | 30 | 1-2-2 | teleport | adjacent | shortest legal game |
| SMALL | 6 | 4 | 8 | 2 | 30 | 1-2-2 | teleport | adjacent | experiments |

DEMO is what the presentation runs on, and QUICK is not, which took checking
against the claim that QUICK "shows the whole arc of a game". At S=1 the first
completed line wins outright, so the game ends on the clear and nobody ever
sees the cleared pieces return as reserves and get redeployed - the one
mechanic this game has that others do not. S=1 is also the most lopsided
setting in the repo: the 1-2-2 schedule ends on P1, so `not-last` hands P2 the
opening phase-2 move and with it the game, at 12.8% P1.

DEMO is the same board at S=2. Two clears are needed, so the reserve loop runs
in every game (4.2 redeploys a game over 60 sampled), and P1 wins 40.4%
(37.0-43.9, 768 games). Still P2-favoured for the same turn-order reason, and
the demo should be run knowing that rather than on a different opening chosen
to flatter it. SMALL is the cheap
experiment preset: measured at 50.3% P1 (45.3-55.2, 384 games), 21.7 plies
average, no draws, and the turn cap never binds - 0 of 1,536 teleport games
reached it across four values of M (#17).

On STANDARD the awkward cases are not reachable in practice. Phase-1 deadlock
needs every one of the 44 empty cells to be line-completing for you; being
stuck in phase 2 is impossible, because teleport reaches any of those 44 cells;
and an odd P is rejected outright. All three keep defined behaviour anyway,
because the experimental configs do reach them.

## Known imbalance

Scoring first predicts winning: measured across symmetric self-play on SMALL
with S >= 2, P(win | scored first) is 74.0% under `one step` and 68.7% under
`teleport` (`results/snowball.md`). The scoring loop returns the cleared pieces
to the scorer as reserves, and a reserve drop reaches any legal cell while a
one-step move reaches only a neighbour, so the pieces come back stronger than
they left. Lowering S makes this worse, not better (at S=1 it is 100% by
construction). A catch-up drop for the trailing player is the proposed fix and
is deferred — see issue #30. It is a rule change, so it is not being made
after the tables were run.

## Inspiration

- Teeko, Nine Men's Morris: place pieces, then move them
- Gomoku: five in a row on an open grid
- Connect6: the 1-2-2 opening to balance first-move advantage
- Shogi and Crazyhouse: putting pieces back in from a reserve
- Candy Crush: completed matches disappear
- Pie rule (Hex, Twixt): optional opening balance
