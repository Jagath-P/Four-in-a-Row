# Conventions

Read this before writing any code in this repo. It is the shortest path to not
breaking somebody else's work.

## What this is

A two-player connect game and the AI agents that play it, for a college AI
course. Players place P pieces each on an open N x N grid (no gravity), then
move them around to make K in a row. A completed line clears like Candy Crush,
scores a point, and the cleared pieces return to the scorer's reserve to be
dropped back in later. First to S points wins, with a cap of M turns each.

Full rules: `RULES.md`. Decisions still open: `docs/OPEN_QUESTIONS.md`.
Module layout: `docs/ARCHITECTURE.md`. Schedule: `docs/PLAN.md`.

Deadline is tight (3 working days). Nobody has time to re-prompt or debug an
integration mismatch, so the rules below are not style preferences — they are
the things that cause a mismatch.

## How work is assigned

Every task is one file in `docs/issues/NN-*.md`, matching GitHub issue `#NN`.
Each issue names the exact files it owns, its scope, and its acceptance
criteria.

**Working on something means: read `docs/issues/NN-*.md`, implement exactly the
files it lists, satisfy exactly its acceptance criteria, stop.** If the issue
and this file disagree, the issue wins. If the issue is unclear, do not guess at
a design — the answer is almost always already written in
`docs/ARCHITECTURE.md`.

Do not edit files belonging to another issue. The layout exists so five people
can work at once; a helpful drive-by fix in someone else's file is a merge
conflict they have to resolve at 2am.

## The interfaces are frozen

`v2/` is already scaffolded. Every dataclass has its real fields and every
function its real signature; unimplemented bodies `raise NotImplementedError`
with a `TODO(#NN)` naming the issue that fills them in.

**Fill the bodies in. Never rename a field, change a signature, or alter a
dataclass.** Other people have already written code against these names.
`v2/tests/test_smoke.py` asserts them and will fail if you do.

If a signature genuinely has to change, say so on the owning issue first. Do
not just change it.

## Conventions

- Python 3.10+. `v2/core` and `v2/agents` use the standard library plus numpy,
  nothing else. Do not add a dependency to `requirements.txt` without asking
- Players are the ints 1 and 2, `0` is empty
- Per-player lists (`reserves`, `scores`, `turns_used`) have **length 3 with
  index 0 unused**, so `scores[player]` needs no off-by-one
- Cells are **flat indices** into `board`, `0 .. N*N-1`. Use `idx(r, c, N)` and
  `rc(i, N)` from `v2.core.state`. The board is never a list of lists
- Tests build positions with `state_from_str` / `parse_board` from
  `v2/tests/conftest.py`, as ASCII art. Use it rather than hand-building boards
- Type hints on everything public. Comments explain *why*, not *what*

## Things that silently produce wrong results

These do not crash. They produce plausible-looking numbers that are wrong, and
the numbers are what gets graded. Each one has burned a project before.

1. **`turns_used` and `scores` must be in the Zobrist key.** The turn cap means
   the same board is a different search node depending on how many turns
   remain. Leave them out and the transposition table returns values computed
   under a different deadline, and the bot plays nonsense while looking fine
2. **`evaluate(s, 1)` must equal `-evaluate(s, 2)`.** A non-symmetric eval makes
   the bot play differently as P1 than as P2, which invalidates every number in
   the fairness table
3. **`apply` / `undo` must restore the state exactly, key included.** Mutate and
   reverse; never deep-copy per node. A depth-4 search visits millions of nodes
4. **Matches need ≥ 384 games, colours swapped every game, and 2-4 random
   opening plies.** Standard error on a win rate is `sqrt(p(1-p)/n)`: n=10 is
   about ±31% at 95% and can distinguish nothing. Deterministic bots play one
   identical game n times without the random opening. And P1 has an advantage,
   so an unswapped match measures that instead of the agents
5. **Break ties between equal-scoring moves randomly**, with a per-agent
   `random.Random(seed)` instance, never the global `random`
6. **`legal_moves` must never return an empty list.** `PASS` backstops it
7. **Clearing does not cascade, and `clear_runs` must not loop.** Removing
   pieces can only shorten or split runs, never lengthen one, so no clear can
   create a new run. This is provable, not an assumption
8. **No game rule may be implemented in JavaScript.** The server sends the
   legal-move list; the client renders it. Two implementations of a rule will
   disagree

## Commands

```bash
pip install -r requirements.txt
pytest                             # must be green before every commit
pytest --fuzz-games 50000          # heavy invariant run, do this once
python -m v2.web.app               # dev server
python -m v2.experiments.arena --a alphabeta:3 --b greedy --games 384 --out results/x.csv
```

## Commits

- One feature per commit, in the voice of the person who wrote it
- Reference the issue: `core: line detection and clearing (#3)`
- **Never add a `Co-Authored-By` trailer, and never mention AI tooling of any
  kind in a commit message, commit body, code comment, PR, or any file in this
  repo.** The history is graded as the team's own work, and the team has cleared
  its tooling with the TA separately. This is not optional. If your tool adds a
  co-author trailer by default, strip it before committing
- `git pull` before starting. Run `pytest` before pushing
- Tags mark milestones: `v2-engine`, `v2-bots`, `v2-experiments`, `v2.0`. Do not
  move or rename a tag that has been pushed

## What the project is actually graded on

Not the number of rules. The depth of the AI work and the quality of the
experiments. Four tables carry the report:

| | Shows | Issue |
|---|---|---|
| A | Elo ladder: random → greedy → minimax → alpha-beta, with CIs | #12 |
| B | What each search feature bought: nodes, time, branching factor | #13 |
| C | What each eval component bought — the original part | #14 |
| D | Is the game fair: P1 win rate across openings and configs | #15 |

So when trading off: a correct engine and a defensible table beat an extra
feature. If something has to give, `docs/PLAN.md` has the cut list.
