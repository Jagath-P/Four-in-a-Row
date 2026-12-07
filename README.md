# Connect-K

Two players each place 10 pieces anywhere on an open 8x8 grid — no gravity —
and then start moving them. Get five of your own in a row and the line clears
like a Candy Crush match: you score a point and the cleared pieces come back to
you as reserves, to drop onto the board again later. First to 3 points wins.

That loop — **clear a line, get the pieces back, redeploy them** — is the part
that is ours. It also turns out to be the part that makes the game hard to
evaluate, because a piece is worth different amounts depending on whether it is
on the board or in your hand.

## Running it

```bash
pip install -r requirements.txt
pytest                               # 263 tests
python -m v2.web.app                 # then open http://localhost:5000
```

Pick the **demo** preset in the UI to see the scoring loop — on `quick` (S=1)
the game ends on the first completed line, before the pieces come back.

Reproduce any result in the report:

```bash
python -m v2.experiments.exp_ladder    --config small --games 384      # Table A
python -m v2.experiments.exp_search    --config small --positions 200  # Table B
python -m v2.experiments.exp_eval      --config small --games 384      # Table C
python -m v2.experiments.exp_fairness  --agent greedy --games 384      # Table D
python -m v2.experiments.exp_snowball  --from-csv results/ladder.csv
python -m v2.experiments.exp_mcts      --config small --games 384
python -m v2.experiments.exp_length    --games 384
python -m v2.experiments.exp_pie       --games 384
```

Each writes its CSV and figures into [`results/`](results/) and re-renders its
markdown table from the CSV, so `--from-csv` rebuilds a table without replaying
the games. One match between two agents:

```bash
python -m v2.experiments.arena --a alphabeta:3 --b greedy --games 384 \
    --config small --out results/x.csv
```

## The agents

Seven, all behind one interface (`choose(state, budget) -> Move`):

| Agent | Elo | What it is |
|---|---:|---|
| `alphabeta:4` | +1923 | iterative deepening, transposition table, move ordering, candidate filter, beam |
| `alphabeta:3` | +1830 | the same, three plies |
| `alphabeta:2` | +1645 | the same, two plies |
| `minimax:2` | +1640 | plain negamax, no pruning — the ablation baseline |
| `greedy` | +1499 | one ply, the eval only |
| `mcts:1000` | +1214 | UCT with eval-biased playouts |
| `random` | 0 | the anchor |

Elo from [Table A](results/table_a.md), 8,058 games, 95% bootstrap CIs. Compare
*gaps*, not levels: the scale is anchored at `random = 0`, so the absolute
numbers mean nothing on a human rating scale.

## Headline results

**Alpha-beta buys depth, not better play.** `minimax:2` and `alphabeta:2` are
statistically tied on strength (+1640 against +1645, 50.1% head to head) and
11.6x apart in time (314 ms/move against 27 ms). It plays the same move sooner,
and the depth that buys is where the strength comes from.

**The eval carries more of the ladder than the search does.** One ply of eval
and no search is +1499 over random; every search feature stacked on top adds
+424 more.

**The scoring loop rewards the leader.** P(win | scored first) is 68.7% under
teleport and 74.0% under one-step, and shrinking the target score makes it
worse. The novel part of the design is also its main flaw.

**MCTS cannot be made to work here without the eval.** The eval-free version
loses 86.5%–13.5% to the otherwise identical eval-biased one, and at equal node
counts `alphabeta:3` beats it 384 games to 0.

| | What it shows | |
|---|---|---|
| A | Elo ladder, random → MCTS → greedy → minimax → alpha-beta, with CIs | [table_a.md](results/table_a.md) |
| B | What each search feature bought: nodes, time, branching factor | [table_b.md](results/table_b.md) |
| C | What each eval component bought | [table_c.md](results/table_c.md) |
| D | Is the game fair: P1 win rate across openings and board sizes | [table_d.md](results/table_d.md) |
| | Does scoring first predict winning | [snowball.md](results/snowball.md) |
| | UCT at equal time and equal nodes, and what biased playouts cost | [mcts.md](results/mcts.md) |
| | Game length, and whether the turn cap was the right guess | [game_length.md](results/game_length.md) |
| | The pie rule, once an agent could actually elect the swap | [pie.md](results/pie.md) |

**Scope, before the numbers.** Every *strength* result above is measured on the
6x6 SMALL preset, because 8x8 at 384 games a cell is weeks of CPU. Table D is
the only experiment that touches the shipped 8x8 board, and it uses `greedy` on
both sides. Nothing here measures how strong these agents are at 8x8.

## Docs

- [**docs/REPORT.md**](docs/REPORT.md) — the write-up: state space, engine,
  agents, all four tables, and what we found including the negative results
- [RULES.md](RULES.md) — the rules, the supported configs, the known imbalance
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — module layout and interfaces
- [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md) — the five rule cases and
  how they were decided

The original Connect 4 version (minimax with alpha-beta on a 7x6 gravity board)
is in [`v1/`](v1/), tagged [`v1.0`](../../tree/v1.0). v2 keeps the search ideas
and throws away the board: no gravity, pieces that move, and a scoring loop
that returns material to the scorer.

## Who did what

| | What |
|---|---|
| **Vidit Shrimali** | the core engine — state, line detection, move generation; the heuristic evaluation function; alpha-beta with iterative deepening, transposition table, move ordering, candidate filter and beam; Table C, the eval component ablation |
| **Prashant Sati** | the referee, the opening schedules and the game record; the engine test suite and the invariant fuzz harness; the snowball experiment |
| **Sarthak** | repo scaffolding and the frozen interfaces; the rule decisions; the Agent interface with Random and Greedy; plain minimax; MCTS; the arena match runner; the Elo fit and Table A; Table B; Table D; the Flask app and JSON API; the board UI, interaction and animations; the results, replay and analysis screens; the turn-cap and pie-rule experiments; this README and the report |
| **Jagath P** | v1 — the original Connect 4 engine and notebook that v2's search is descended from; the repository itself, and integrating the v2 feature branches through pull requests |
