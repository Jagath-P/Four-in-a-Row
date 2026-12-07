# MCTS (#10) - `mcts:1000` on `small`

Every row is a match with colours swapped each game and 3 random opening plies; the win rate counts from the MCTS side and carries a 95% Wilson interval. `nodes/move` and `ms/move` are MCTS / opponent.

| Match | Budget | Games | Win rate, MCTS side (95% CI) | W-D-L | nodes/move | ms/move |
|:---|:---|---:|:---|:---|---:|---:|
| `mcts:1000` vs `random` | native | 384 | 99.5% (98-100%) | 382-0-2 | 12,222 / 0 | 2012 / 0 |
| `mcts:1000` vs `greedy` | native | 384 | 17.4% (14-22%) | 67-0-317 | 12,419 / 166 | 2004 / 2 |
| `mcts:1000` vs `mcts:1000,uniform` | native | 384 | 86.5% (83-90%) | 332-0-52 | 12,104 / 48,540 | 1788 / 1485 |
| `mcts:1000` vs `alphabeta:3`, 150 ms/move | 150 ms/move | 384 | 0.0% (0-1%) | 0-0-384 | 874 / 1,702 | 130 / 118 |
| `mcts:129` vs `alphabeta:3`, equal nodes | native | 384 | 0.0% (0-1%) | 0-0-384 | 1,691 / 1,517 | 241 / 97 |

## Per-move search stats

24 phase-2 positions, 1000 iterations each.

| Agent | Tree nodes | Mean playout plies | nodes/move | ms/move | Depth cap fired |
|:---|---:|---:|---:|---:|---:|
| `mcts biased` | 1,001 | 11.9 | 11,881 | 789 | 0.0% |
| `mcts uniform` | 1,001 | 31.2 | 31,236 | 366 | 0.0% |
| `alphabeta:3` | - | - | 5,641 | 172 | - |

## Tuning sweep

UCT has one free parameter and one obvious dial, so both are swept against `greedy` rather than asserted. 128 games a cell.

| MCTS variant | Games | Score vs `greedy` (95% CI) | W-D-L | ms/move |
|:---|---:|:---|:---|---:|
| `mcts:1000,c=1.41421` | 128 | 13.3% (8-20%) | 17-0-111 | 1834 |
| `mcts:1000,c=0.7` | 128 | 26.6% (20-35%) | 34-0-94 | 1808 |
| `mcts:1000,c=0.35` | 128 | 39.1% (31-48%) | 50-0-78 | 1744 |
| `mcts:1000,c=0.15` | 128 | 36.7% (29-45%) | 47-0-81 | 2191 |
| `mcts:1000,c=0.05` | 128 | 30.5% (23-39%) | 39-0-89 | 2227 |
| `mcts:3000` | 128 | 43.0% (35-52%) | 55-0-73 | 5076 |
| `mcts:8000` | 128 | 75.0% (67-82%) | 96-0-32 | 13151 |

## What it says

- **Beats `random` 99.5%** (98-100%), so the search is doing something. #10 asked for >= 95%: met.
- **Loses to `greedy`** at 17.4% (14-22%). Greedy is the eval maximised one ply, so this is the comparison that says whether the tree adds anything the eval did not already have.
- **Biased playouts are worth +36.5 pp** against the otherwise identical uniform agent: 86.5% (83-90%) over 384 games. Uniform playouts were the reason to bring MCTS in at all - they need no eval, so a uniform-playout win would be a claim about search alone. They do not win, and the fix is to feed the eval back into the playout policy, which gives up exactly the independence that was the point.
- **Why**: a uniform playout runs 31 plies against 12 biased, because random play almost never completes a line and the game is decided by the turn cap on points instead. The result comes back close to a coin flip whatever the position, which is what the tree then learns from.
- **The exploration constant is worth more than the textbook says.** `c` = 1.41421 scores 13.3% and `c` = 0.35 scores 39.1%, a +25.8 pp spread on disjoint intervals. `sqrt(2)` is the right constant for UCB1 rewards in [0, 1] and it is the worst of the values tested here: the exploration term it produces is around 4 while the whole value range is 1, so it spreads a small budget evenly over a very wide root instead of committing. The shipped default stays at `sqrt(2)` so the ladder rung is the textbook agent, and this is the measurement that says what that choice costs.
- **It is short of playouts, not short of tuning.** Score against `greedy` goes 43.0% at 3000 iterations, 75.0% at 8000 iterations. The curve is still climbing, so the gap is a sample-size problem at the root: with up to `P * empties` moves there, a thousand playouts give each root move about five samples, and five samples of one sampled game is not a reason to prefer one move over another.
- **It can beat `greedy`, but not at a price worth paying.** `mcts:8000` wins 75.0% (67-82%) at 13,151 ms/move against `greedy`'s 2 ms. That is the honest form of #10's second acceptance criterion: not met at 1000 iterations, met at 8000, and at that point `alphabeta:3` is still stronger and still 135x cheaper per move (97 ms at its native depth).
- **At equal time** (150 ms/move) alpha-beta wins 100.0%. It spends 1,702 nodes/move to MCTS's 874, and every one of its nodes is an exact minimax value where every MCTS node is one ply of one sampled game.
- **At equal nodes** (`mcts:129`, calibrated to alpha-beta's 1,662 nodes/move; in the match itself MCTS spent 1,691 and alpha-beta 1,517) MCTS wins 0.0% (0-1%). This is the comparison that prices a node: the two searches are allowed the same number of `apply()` calls and the result says which spends them better.
