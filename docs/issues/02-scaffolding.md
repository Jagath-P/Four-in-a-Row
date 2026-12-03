---
title: "Repo scaffolding: v2/ package, requirements, pytest, CI"
labels: area:infra, prio:P0
milestone: v2-engine
assignee: SARTHAK
---

Unblocks everyone, so it lands first. Layout is specified in
`docs/ARCHITECTURE.md` — follow it exactly, including the import direction rule.

### Scope
- `v2/` package with the directory tree from ARCHITECTURE.md, every module a
  stub containing only the frozen signatures and `raise NotImplementedError`
- `requirements.txt`: flask, numpy, pytest, matplotlib. Nothing else without
  discussion — `v2/core` and `v2/agents` stay standard-library + numpy
- `pytest.ini` with `testpaths = v2/tests`
- `.github/workflows/test.yml` running pytest on push and PR
- `results/.gitkeep`
- Update `.gitignore` for `__pycache__`, `.pytest_cache`, `*.pyc`

### Done when
- [ ] `pytest` runs green on an empty suite
- [ ] CI badge green on main
- [ ] Every module in ARCHITECTURE.md exists as an importable stub

Merging the stubs first means nobody has to wait for anyone else's file to
exist before they can write against it.
