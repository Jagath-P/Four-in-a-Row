# Game length and the turn cap (#17)

Mirror matches, colours irrelevant (both sides are the same agent), 3 random opening plies, every M played out rather than replayed. Agents: `greedy`.

| Config | Move type | Agent | M | Games | Plies mean/med/p90/max | Ended on points | Ended at cap (95% CI) | Draws | First point at ply | Never scored |
|:---|:---|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `small` | `one_step` | `greedy` | 20 | 384 | 25.0 / 22 / 34 / 56 | 97.7% | 2.3% (1-4%) | 2.3% | 19.4 | 1.8% |
| `small` | `one_step` | `greedy` | 30 | 384 | 24.5 / 22 / 30 / 76 | 98.7% | 1.3% (1-3%) | 1.0% | 18.8 | 1.0% |
| `small` | `one_step` | `greedy` | 50 | 384 | 25.9 / 22 / 32 / 116 | 98.4% | 1.6% (1-3%) | 1.6% | 19.4 | 1.6% |
| `small` | `one_step` | `greedy` | 80 | 384 | 25.7 / 22 / 32 / 176 | 99.0% | 1.0% (0-3%) | 0.8% | 19.0 | 0.8% |
| `small` | `teleport` | `greedy` | 20 | 384 | 21.8 / 21 / 25 / 39 | 100.0% | 0.0% (0-1%) | 0.0% | 17.3 | 0.0% |
| `small` | `teleport` | `greedy` | 30 | 384 | 21.7 / 21 / 24 / 38 | 100.0% | 0.0% (0-1%) | 0.0% | 17.3 | 0.0% |
| `small` | `teleport` | `greedy` | 50 | 384 | 21.9 / 21 / 25 / 41 | 100.0% | 0.0% (0-1%) | 0.0% | 17.3 | 0.0% |
| `small` | `teleport` | `greedy` | 80 | 384 | 21.8 / 21 / 25 / 35 | 100.0% | 0.0% (0-1%) | 0.0% | 17.3 | 0.0% |

## Recommended M

The rule from the issue: the cap should decide under 10% of games, and subject to that, smaller M is better because every experiment in the repo pays for it.

- **`small` / `one_step` / `greedy`: M = 20** - 2.3% of games end at the cap (1-4%), 2.3% drawn, mean length 25 plies.
- **`small` / `teleport` / `greedy`: M = 20** - 0.0% of games end at the cap (0-1%), 0.0% drawn, mean length 22 plies.

## Was M = 50 the right guess?

- `small` / `one_step`: yes. At M = 50 the cap ends 1.6% of games and the mean game is 26 plies, against a cap that allows 100 phase-2 plies alone.
- `small` / `teleport`: yes. At M = 50 the cap ends 0.0% of games and the mean game is 22 plies, against a cap that allows 100 phase-2 plies alone.
