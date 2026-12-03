# Plan

24 issues in `docs/issues/`, created on GitHub by `scripts/create_issues.sh`.

Three working days: **3, 4 and 5 December**. Presentation is the 8th, so the 6th
and 7th are buffer, not plan. Anything that needs those two days is already late.

## The one real dependency

Almost everything in this project is independent. There is exactly one hard
chain, and it all sits inside a single issue on purpose:

```
#2 stubs  ──► everyone works in parallel from here   [DONE, already committed]
          └──► #3 core engine ──► things start actually running
```

`#3` is the config, state, line detection and move generation as one issue with
one owner, because it is a genuine chain — move generation cannot be written
before line detection, which cannot be written before the state representation.
Splitting that across three people who are each free at different hours means
two of them sit waiting. One person, one sitting.

`#2` was what made the rest parallel, and **it is already done and committed**.
Every frozen interface is written out as real code: real dataclasses with real
field names, signatures with real types, bodies that `raise NotImplementedError`
with a `TODO(#NN)` pointing at the issue that fills them in. `config.py` is fully
implemented, as are the state helpers, `wilson_ci`, the ASCII-art test fixtures,
and a smoke test that fails if anyone renames a field.

So nobody is blocked on anything this morning. Code written today will not *run*
until `#3` lands, but it gets written, and writing it is the slow part.

## What each person can do today with nothing blocking them

Once `#2` is pushed, every item below can be written without waiting on anybody.

| | Today, independent | Then |
|---|---|---|
| **Vidit** | `#3` the core engine — the critical path, start as soon as `#2` is up | `#7` eval |
| **Kamalesh** | `#4` referee, openings, GameRecord — only calls the stub interface. `#18` the Flask API — routes, the event schema, the server-side game dict, all shape and no logic | `#8`, `#9` |
| **Sarthak** | `#19` the UI design system — pure HTML/CSS against a static mock board, zero Python. Then `#12` the Elo maths, testable on a synthetic CSV | `#11`, `#15` |
| **Jagath** | `#6` baseline agents against the stub interface. `#21` the new-game and results screens | `#23` README |
| **Prashant** | `#5` the board-from-string test helper and the fixtures — pure string parsing, no engine needed | `#16`, `#24` |

The board-from-string helper is worth calling out as the first thing Prashant
does, because every test in the repo uses it:

```python
board_from_str("""
    . . . . . .
    . 1 1 1 1 .
    . . 2 . . .
""")
```

## Day by day

**Today, 3 Dec — engine day.** `#1` rule decisions settled in the morning
(reply on the issue, defaults win), `#3` the engine by tonight, `#4` written against the stubs and run the moment `#3` lands. `#5`
fixtures, `#6` baselines, `#19` CSS all proceed in parallel. Tag `v2-engine`.

**Tomorrow, 4 Dec — bots and experiments.** `#7` eval and `#9` alpha-beta are
the day's critical path; `#8` plain minimax comes first because it produces the
fixture `#9` is checked against. `#11` arena as soon as `#4` is green, then
**start the long runs before going to bed** — Table A is roughly 14,000 games
and it is the table the report leads with. Tag `v2-bots`.

**Day after, 5 Dec — frontend, results, writing.** `#20` UI interaction on top
of `#19`. Tables come out of the overnight CSVs. `#23` report, `#24` deck.
Tag `v2-experiments`, then `v2.0`.

Three days means the overnight run on the 4th is not optional. It is the only
night there is. If `#11` is not working by the evening of the 4th, drop the
ladder to 4 agents instead of 9 and run it anyway — a small ladder with real
confidence intervals beats a big one with 20 games a cell.

## If time runs out

Cut in this order, from the top:

1. `#22` analysis overlay
2. `#17` turn-cap experiment
3. `#10` MCTS — you still have three techniques without it (greedy, plain
   minimax, alpha-beta) at several depths, which is what was promised
4. `#14` Table C, trimmed to three rows instead of six
5. The pie-rule opening in `#4`, leaving alternate and 1-2-2

Protect these five. They are the submission:

- `#3` move generation, correct and tested
- `#9` alpha-beta, working
- `#12` Table A, the Elo ladder with confidence intervals
- `#20` a UI someone can actually play
- `#23` the report

## The four tables

The report is built around these.

| | What it shows | Issue |
|---|---|---|
| **A** | Elo ladder: random → greedy → minimax → alpha-beta, with CIs | #12 |
| **B** | What each search feature bought: nodes, time, effective branching factor | #13 |
| **C** | What each eval component bought — the originality table | #14 |
| **D** | Is the game fair: P1 win rate across openings and configs | #15 |

Minimum **384 games per cell**. At n=10 the 95% interval on a win rate is about
+/-31%, which cannot distinguish anything; 384 brings it to roughly +/-5%.

## Commits and tags

- One feature per commit, from the person who wrote it. The TA reads the history
  to see who did what, so one giant commit from one account looks bad
- Reference the issue: `core: line detection and clearing (#3)`
- **Push to main directly for the first day.** With three days and five people,
  PR review ceases to be worth its latency; the usual advice does not apply at
  this timescale. Pull often instead, and keep to your own files — the module
  layout in ARCHITECTURE.md exists so that two people are never in the same file
- `git pull` before starting anything. The `v1/` move rewrote every path
- Tags at each milestone: `v2-engine`, `v2-bots`, `v2-experiments`, `v2.0`.
  Pushed tags are awkward to change, so do not move or rename them after
- Draft a GitHub Release for `v2.0`, the way `v1.0` was done
