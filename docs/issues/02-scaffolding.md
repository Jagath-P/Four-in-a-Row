---
title: "Repo scaffolding and interface stubs — do this in the first hour"
labels: area:infra, prio:P0
milestone: v2-engine
assignee: SARTHAK
---

**This is the issue that makes everything else parallel.** Until it lands, four
people are blocked on one person finishing the engine. Once it lands, everybody
can write real code against a real import that type-checks and can be called,
and only the running of it waits on #3.

Nothing here is hard. It is about an hour of work. Do it before anything else
today, push straight to main, and tell the group in the chat.

### Scope
- `v2/` as laid out in `docs/ARCHITECTURE.md`, following the import direction
  rule. Every module exists as an importable file
- **Every function and class in the four frozen interfaces written out in full**
  — real signatures, real type hints, real docstrings, body
  `raise NotImplementedError`. `GameConfig`, `GameState`, `Move`, `UndoRecord`,
  `Agent`, `Budget`, `GameRecord` are **real dataclasses with real fields**, not
  stubs, because downstream code constructs them and reads their attributes:
  ```python
  def legal_moves(state: GameState) -> list[Move]:
      """Every legal move for state.to_move. Never empty (PASS backstops it)."""
      raise NotImplementedError
  ```
  Getting the field names right matters more than anything else in this issue.
  Downstream code is written against them, and renaming `turns_used` tomorrow
  breaks four people at once
- `requirements.txt`: flask, numpy, pytest, matplotlib. Nothing else without
  discussion; `core` and `agents` stay standard library plus numpy
- `pytest.ini` with `testpaths = v2/tests`
- `.github/workflows/test.yml` running pytest on push and PR
- `results/.gitkeep`, and `.gitignore` for `__pycache__`, `.pytest_cache`, `*.pyc`

### Done when
- [ ] `python -c "import v2.core.moves, v2.agents.base, v2.web.app"` works
- [ ] `pytest` runs green on an empty suite, CI green on main
- [ ] Every name in the frozen-interfaces section of ARCHITECTURE.md exists
- [ ] Posted in the group chat that main is ready to build on
