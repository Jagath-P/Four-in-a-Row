---
title: "experiments: Table C — eval component ablation"
labels: area:experiments, prio:P1
milestone: v2-experiments
assignee: VIDIT
---

File: `v2/experiments/exp_eval.py`. Depends on #10, #12, #14.

The ablation that defends the original part of the project. Table B shows the
search works, which every group can show. This one shows the *eval* works, and
the eval is the part that is specific to this game.

Each variant is the full eval with one component zeroed in the weights dict,
played as `alphabeta:3` against the full eval, 384 games, colours swapped.

| Eval variant | win% vs full +/- CI | Elo delta |
|---|---|---|
| full | 50% | 0 |
| material only (window counts, nothing else) | | |
| - double-threat term | | |
| - gap reachability | | |
| - mobility term | | |
| - reserve value term | | |
| - score differential term | | |

### What to look for
- **Double-threat** should be the biggest single contributor. If it isn't,
  something is wrong with #10
- **Reachability** should matter a lot under `one_step` and barely at all under
  `teleport`. Run both and report the contrast — it is a clean demonstration
  that eval design depends on the rules, and it is a result nobody else will have
- **Reserve term sign.** Genuinely unknown. Clearing costs K pieces off the
  board and each drop costs a turn to bring one back, so reserve pieces may be
  worth less than placed ones. Sweep `w_h` over negative and positive values and
  report where the win rate peaks. If it lands negative, that is the most
  interesting single sentence in the report

### Done when
- [ ] `results/table_c.md` + `results/eval_ablation.csv`
- [ ] Every row 384+ games with a CI
- [ ] Run under both `teleport` and `one_step`
- [ ] `w_h` sweep plotted, with the best value written back into `weights.json`
