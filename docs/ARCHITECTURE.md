# Architecture

Module layout for v2. Every issue names the files it owns, so two people should
never be editing the same file at the same time. Python 3.10+, standard library
only in `v2/core` and `v2/agents` (numpy allowed, nothing else).

```
v2/
  core/
    config.py        GameConfig: N, K, P, S, M, opening, move_type, drop_rule + validation
    state.py         GameState: board, to_move, phase, reserves, scores, turns_used; Zobrist key
    lines.py         precomputed K-windows; find_runs(); clear_runs()
    moves.py         Move; legal_moves(); apply(); undo()
    openings.py      phase-1 turn-order drivers (1-2-2, alternate, pie)
    referee.py       play_game(); GameRecord + JSON (de)serialization
  agents/
    base.py          Agent protocol: name, choose(state, budget) -> Move, stats
    random_agent.py
    greedy.py
    evaluate.py      heuristic eval + weight dict loading
    minimax.py       plain negamax, no pruning (ablation baseline)
    alphabeta.py     negamax + alpha-beta + iterative deepening + TT + move ordering
    mcts.py          UCT with eval-biased playouts
  experiments/
    arena.py         match runner: n games, colour swap, random openings, seeded, CSV out
    elo.py           Elo fit + confidence intervals
    exp_ladder.py    Table A
    exp_search.py    Table B
    exp_eval.py      Table C
    exp_fairness.py  Table D
    exp_snowball.py
    exp_length.py
  web/
    app.py           Flask app + JSON API
    static/
      css/           hand-written CSS, one design system, no framework
      js/            board rendering, interaction, animations
    templates/
  tests/
results/             committed CSVs and figures that the report cites
docs/
```

## The one rule everybody has to follow

`v2/core` knows nothing about agents, the web layer, or experiments. Agents
import from `core` only. The web layer imports `core` and `agents`. Experiments
import everything. No cycles, no imports pointing back up.

## Interfaces that are frozen

**These are already committed as real code in `v2/`.** Fill in the bodies; never
rename a field or change a signature. Other people's code is already written
against these names, and `v2/tests/test_smoke.py` asserts them, so a rename
fails CI immediately. If one genuinely has to change, say so on the owning issue
first.

```python
# core/moves.py
legal_moves(state: GameState) -> list[Move]
apply(state: GameState, move: Move) -> UndoRecord     # mutates state
undo(state: GameState, rec: UndoRecord) -> None       # restores it exactly

# agents/base.py
class Agent(Protocol):
    name: str
    def choose(self, state: GameState, budget: Budget) -> Move: ...
    def stats(self) -> dict          # nodes, time_s, depth_reached, ...

# core/referee.py
play_game(agent_a, agent_b, config, seed, random_opening_plies=0) -> GameRecord

# agents/evaluate.py
evaluate(state: GameState, player: int, weights: dict) -> float
```

`apply`/`undo` instead of copying the state is not a premature optimization. A
depth-4 alpha-beta search touches millions of nodes, and copying a board plus
reserves at every one of them is the difference between depth 4 and depth 2.

## Why `turns_used` is part of the state and the hash

The turn cap M makes the game tree finite, which is what lets minimax and MCTS
terminate. But it also means the same board can be a win or a draw depending on
how many turns are left, so two positions that look identical are not the same
node. If `turns_used` is left out of the Zobrist key, the transposition table
will hand back a score computed under a different deadline and the search will
play nonsense. Same for `scores` and `reserves`.

## Performance budget

Phase 2 with teleport moves gives up to `P * empties` moves per turn, which is
around 440 on 8x8. Plain alpha-beta in Python will not get past depth 2 against
that. Two filters, both in `alphabeta.py`, both switchable so they can be
ablated:

- **Candidate filter**: only consider destinations within 2 cells of any piece
  on the board. This is what Gomoku engines do, and it cuts the branching
  factor by roughly 5x without losing anything that matters.
- **Beam**: below the top 2 plies, sort moves by a shallow eval and search only
  the best ~20.

Target: depth 4 in under 5 seconds per move on 8x8.
