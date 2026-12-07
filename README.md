# Connect-K

Two players each place 10 pieces anywhere on an open 8x8 grid — no gravity —
and then start moving them. Get five of your own in a row and the line clears
like a Candy Crush match: you score a point and the cleared pieces come back to
you as reserves, to drop onto the board again later. First to 3 points wins.

That loop — **clear a line, get the pieces back, redeploy them** — is the part
that is ours. It also turns out to be the part that makes the game hard to
evaluate, because a piece is worth different amounts depending on whether it is
on the board or in your hand.

<!-- TODO(#23): screenshot goes here. Run `python -m v2.web.app`, start a QUICK
     game, play into phase 2 so the reserve trays have pieces in them, turn the
     Analysis toggle on, and save the shot as results/screenshot.png. Then
     replace this comment with:
     ![The board, mid-game](results/screenshot.png) -->

## Quickstart

```bash
pip install -r requirements.txt
pytest                               # 263 tests
python -m v2.web.app                 # then open http://localhost:5000
```

Reproduce any table in the report:

```bash
python -m v2.experiments.exp_ladder    --config small --games 384   # Table A
python -m v2.experiments.exp_search    --config small --positions 200  # Table B
python -m v2.experiments.exp_eval      --config small --games 384   # Table C
python -m v2.experiments.exp_fairness  --agent greedy --games 384   # Table D
python -m v2.experiments.exp_snowball  --from-csv results/ladder.csv
python -m v2.experiments.exp_mcts      --config small --games 384   # MCTS
python -m v2.experiments.exp_length    --games 384                  # turn cap
python -m v2.experiments.exp_pie       --games 384                  # pie rule
```

Every one of those writes its CSV and figures into [`results/`](results/) and
re-renders its markdown table from the CSV, so `--from-csv` rebuilds a table
without replaying the games.

One match between two agents:

```bash
python -m v2.experiments.arena --a alphabeta:3 --b greedy --games 384 \
    --config small --out results/x.csv
```

## Configuration

| Option | Default | Allowed |
|---|---|---|
| Board size N | 8 | 6 to 10 |
| Line length K | 5 | 4 to 6 |
| Pieces per player P | 10 | even, at least K+2, and 2P <= N^2 |
| Points to win S | 3 | 1 to 5 |
| Turn cap M | 50 | at least 1 |
| Opening | 1-2-2 | 1-2-2, alternate, pie rule |
| Move type | teleport | teleport, one step (king move) |
| Drop rule | adjacent | adjacent, anywhere |
| Phase-2 first player | not-last | p1, p2, not-last |

Two configurations are **supported**; the rest are experimental, implemented
and swept by the experiments but not what the game ships as.

| | N | K | P | S | M | Use |
|---|---|---|---|---|---|---|
| **STANDARD** | 8 | 5 | 10 | 3 | 50 | the game |
| **DEMO** | 6 | 4 | 6 | 2 | 30 | the presentation |
| QUICK | 6 | 4 | 6 | 1 | 30 | shortest legal game |
| SMALL | 6 | 4 | 8 | 2 | 30 | experiments |

**Why 8x8 with 10 pieces each, with teleport moves**, is the shipped default.
It puts 31% of the board under pieces after placement. [Table
D](results/table_d.md) measures P1's score as flat in density — every teleport
cell sits between 46% and 50% — so occupancy turns out not to drive fairness.
What it drives is whether games finish: at 31% occupancy, teleport draws 0.3%
of games and hits the turn cap in 0.3%, while one-step movement at the same
density draws 24.5% and is decided by the turn cap in 29.9%. Teleport is the
rule under which the game reliably reaches a real conclusion.

**DEMO is what to present on, and QUICK is not**, which took checking. QUICK
is S=1, so the first completed line wins outright: the game ends *on* the clear
and an audience never sees the cleared pieces come back as reserves and get
redeployed — the one mechanic this game has that Gomoku does not, and the thing
the deck spends the most time on. QUICK is also the most lopsided setting in
the repo at 12.8% P1, so a human playing P1 loses almost regardless of skill.
DEMO is the same board at S=2: the reserve loop runs in **every** game (4.2
redeploys a game, 60/60 sampled), and P1 wins 40.4% (37.0-43.9, 768 games) —
still P2-favoured, because 1-2-2 ends on P1 and `not-last` hands P2 the first
phase-2 move, but no longer decided by that alone.

SMALL is the cheap experiment preset — balanced at 50.3% P1, ~22 plies a game,
and about 70x faster than STANDARD at the same search depth, which is what
makes 384 games per cell affordable everywhere.

## What the AI does

Seven agents, all behind one `Agent` interface (`choose(state, budget) -> Move`):

| Agent | Elo | What it is |
|---|---:|---|
| `alphabeta:4` | +1923 | iterative deepening, transposition table, move ordering, candidate filter, beam |
| `alphabeta:3` | +1830 | the same, three plies |
| `alphabeta:2` | +1645 | the same, two plies |
| `minimax:2` | +1640 | plain negamax, no pruning — the ablation baseline |
| `greedy` | +1499 | one ply, the eval only |
| `mcts:1000` | +1214 | UCT, eval-biased playouts — the only agent not built on the eval |
| `random` | 0 | the anchor |

Elo is from [Table A](results/table_a.md), 8,058 games, 95% bootstrap CIs.

The headline result is the pair in the middle: **`minimax:2` and
`alphabeta:2` are statistically tied on playing strength** (+1640 vs +1645,
50.1% head to head) **and 11.6x apart in time** (314 ms/move against 27 ms).
Alpha-beta does not play better than minimax; it plays the same move sooner,
and the depth that buys is where the strength comes from.

The other row to read is `mcts:1000`. It is the most expensive agent here —
1,985 ms/move — and it finishes 285 Elo *below* one ply of the eval. It is also
the only agent whose strength is not inherited from `evaluate()`, which is what
makes it worth keeping: see [results/mcts.md](results/mcts.md).

## Results

| | What it shows | |
|---|---|---|
| A | Elo ladder, random → greedy → MCTS → minimax → alpha-beta, with CIs | [table_a.md](results/table_a.md) |
| B | What each search feature bought: nodes, time, branching factor | [table_b.md](results/table_b.md) |
| C | What each eval component bought | [table_c.md](results/table_c.md) |
| D | Is the game fair: P1 win rate across openings and configs | [table_d.md](results/table_d.md) |
| | Does scoring first predict winning | [snowball.md](results/snowball.md) |
| | UCT at equal time and equal nodes, and what biased playouts cost | [mcts.md](results/mcts.md) |
| | Game length, and whether the turn cap M was the right guess | [game_length.md](results/game_length.md) |
| | The pie rule, once an agent could actually elect the swap | [pie.md](results/pie.md) |

**Read the scope note before the numbers.** Every *strength* result above —
the ladder, both ablations, MCTS, the snowball and the turn cap — is measured
on the 6x6 SMALL preset, because 8x8 at 384 games a cell is weeks of CPU.
Table D is the only experiment that touches the shipped 8x8 board, and it uses
`greedy` on both sides. So nothing here measures how strong these agents are at
8x8; [§5 of the report](docs/REPORT.md) says so at the top and explains why.

The write-up is [**docs/REPORT.md**](docs/REPORT.md).

## Docs

- [RULES.md](RULES.md) — the rules, the supported configs, the known imbalance
- [docs/REPORT.md](docs/REPORT.md) — the submission write-up
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — module layout and the frozen interfaces
- [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md) — the five rule cases and how they were decided
- [docs/CONVENTIONS.md](docs/CONVENTIONS.md) — read this before writing any code here
- [docs/PLAN.md](docs/PLAN.md) — milestones and the critical path
- [docs/issues/](docs/issues/) — the 24 work items

The original Connect 4 version (minimax with alpha-beta on a 7x6 gravity
board) is in [`v1/`](v1/), tagged [`v1.0`](../../tree/v1.0). v2 keeps the
search ideas and throws away the board: no gravity, pieces that move, and a
scoring loop that returns material to the scorer.

## Who did what

| | Issues | |
|---|---|---|
| **Vidit** | #3, #7, #9, #14 | the core engine — state, lines, move generation; the heuristic eval; alpha-beta with iterative deepening, TT, ordering, filter and beam; Table C |
| **Kamalesh** | #4, #8, #10, #13, #18, #20 | referee, openings and game records; plain minimax; MCTS; Table B; the Flask app and JSON API; board interaction and animations |
| **Sarthak** | #1, #2, #11, #12, #15, #19 | repo scaffolding and the frozen interfaces; the rule decisions; the arena match runner; Table A and the Elo maths; Table D; the UI design system |
| **Jagath** | #6, #21, #22, #23 | the Agent interface, Random and Greedy; new game, results and replay screens; the analysis overlay; this README and the report |
| **Prashant** | #5, #16, #17, #24 | the engine test suite and the invariant fuzz harness; the snowball experiment; game length and turn-cap sanity; the presentation deck |

## Working on this repo

Start with [docs/CONVENTIONS.md](docs/CONVENTIONS.md) — it lists the frozen
interfaces and the mistakes that produce plausible wrong numbers rather than
errors. Then read the issue you were assigned in [`docs/issues/`](docs/issues/).
Run `pytest` before you push.
