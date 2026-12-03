---
title: "DONE: repo scaffolding and frozen interfaces"
labels: area:infra, prio:P0
milestone: v2-engine
assignee: SARTHAK
---

**This is already committed. Open it, check the boxes, close it.** It exists so
the history shows the work and so the rest of the issues have something to point
at when they say "depends on #2".

The point of it was to make the other 22 issues parallel: every frozen interface
is written out as real code, so nobody has to wait for the engine to exist before
writing against it, and nobody has to guess at a field name.

### What landed
- `v2/` laid out per `docs/ARCHITECTURE.md`, every module importable
- **`v2/core/config.py` fully implemented** — `GameConfig` with validation,
  plus `STANDARD` (8x8, K=5, P=10, S=3, 31% occupancy) and `QUICK` (6x6, K=4,
  P=6, S=1, 33% occupancy) as the two supported configs
- Every other dataclass real, with real fields: `GameState`, `Zobrist`, `Move`,
  `MoveKind`, `UndoRecord`, `Patterns`, `GameRecord`, `Budget`, `Agent`
- Every function signed and documented with its body `raise NotImplementedError`
  and a `TODO(#NN)` naming the issue that fills it in
- `GameState.__str__`, `check_invariants`, `pieces_on_board`, `own_cells`,
  `empties`, and the `idx`/`rc`/`opponent` helpers implemented
- `elo.wilson_ci` implemented — use it for every confidence interval
- `v2/tests/conftest.py` with `parse_board` / `state_from_str`, so test
  positions are written as ASCII art. Every test in the repo should use it
- `v2/tests/test_smoke.py` asserting every frozen name and signature, so a
  rename breaks CI immediately instead of breaking four people on day three
- `requirements.txt`, `pytest.ini`, `.github/workflows/test.yml`, `results/`
- `docs/CONVENTIONS.md` — the conventions and the list of mistakes that silently produce
  wrong numbers

17 tests pass.

### Done when
- [ ] `pytest` green locally for everyone
- [ ] CI green on main
- [ ] Everyone has read `docs/CONVENTIONS.md`
- [ ] Close this issue

The hour this was going to cost goes to #19 instead.
