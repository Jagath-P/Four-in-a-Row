# Game rules (v2)

A two-player connect game on a fixed grid, played in two phases: place, then move. Lines that get completed are cleared like in Candy Crush and score a point. The cleared pieces come back as reserves you can drop in later.

## Board and pieces

- Square board, N x N (default 8 x 8)
- Each player has P pieces (default 10)
- A line is K or more of your own pieces in a row: horizontal, vertical or diagonal (default K = 5)

## Phase 1: placement

- Players place pieces on any empty cell; nothing drops with gravity
- Turn order is 1-2-2: P1 places 1 piece, then each player places 2 per turn, and P1's final turn is 1 piece, so both players end with P on the board
- You cannot complete a line during placement; a placement that would make K in a row is illegal
- Phase 1 ends when all 2P pieces are on the board. The player who did not place last moves first in phase 2

## Phase 2: movement

Each turn you do exactly one of these:

1. Move: pick up one of your pieces and put it on any empty cell
2. Drop: if you have reserve pieces, place one on an empty cell next to one of your own pieces (any of the 8 neighbours). If you have no pieces on the board, you can drop anywhere

## Clearing and scoring

- After your turn, if you have K or more in a row, that line is removed and you score 1 point
- A run longer than K counts as one line, and the whole run is removed
- If one turn makes two lines, each scores 1 point, and every piece in either line is removed
- Removed pieces go to the scorer's reserve
- Only your own pieces can form your lines

## End of game

- First player to S points wins immediately (default S = 3)
- Each player gets at most M turns in phase 2 (default M = 50). When both have used them up, the player with more points wins, and equal points is a draw

## Options (chosen before the game starts)

| Option | Default | Allowed |
|---|---|---|
| Board size N | 8 | 6 to 10 |
| Line length K | 5 | 4 to 6 |
| Pieces per player P | 10 | at least K + 2 |
| Points to win S | 3 | 1 to 5 |
| Turn cap M | 50 | any |
| Opening | 1-2-2 | 1-2-2, alternate, pie rule |
| Move type | teleport | teleport, one step (king move) |
| Drop rule | adjacent | adjacent, anywhere |

## Inspiration

- Teeko, Nine Men's Morris: place pieces, then move them
- Gomoku: five in a row on an open grid
- Connect6: the 1-2-2 opening to balance first-move advantage
- Shogi and Crazyhouse: putting pieces back in from a reserve
- Candy Crush: completed matches disappear
- Pie rule (Hex, Twixt): optional opening balance
