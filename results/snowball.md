# Snowball test: P(win | scored first)

Measured across symmetric self-play matches (95% Wilson CI).

| Move type | Drop rule | S | Agent | Scored / Total | P(win | scored first) (95% CI) |
|:---|:---|---:|:---|---:|:---|
| `one_step` | `adjacent` | 1 | `alphabeta:2` | 656/768 | 100.0% (99.4-100.0%) |
| `one_step` | `adjacent` | 1 | `greedy` | 378/384 | 100.0% (99.0-100.0%) |
| `one_step` | `adjacent` | 1 | `random` | 289/384 | 100.0% (98.7-100.0%) |
| `one_step` | `adjacent` | 2 | `alphabeta:2` | 592/768 | 77.0% (73.5-80.2%) |
| `one_step` | `adjacent` | 2 | `greedy` | 378/384 | 75.9% (71.4-80.0%) |
| `one_step` | `adjacent` | 2 | `random` | 290/384 | 83.4% (78.7-87.3%) |
| `one_step` | `adjacent` | 3 | `alphabeta:2` | 572/768 | 71.2% (67.3-74.7%) |
| `one_step` | `adjacent` | 3 | `greedy` | 372/384 | 71.2% (66.4-75.6%) |
| `one_step` | `adjacent` | 3 | `random` | 320/384 | 88.3% (84.3-91.4%) |
| `one_step` | `adjacent` | 5 | `alphabeta:2` | 606/768 | 68.3% (64.5-71.9%) |
| `one_step` | `adjacent` | 5 | `greedy` | 376/384 | 61.2% (56.2-66.0%) |
| `one_step` | `adjacent` | 5 | `random` | 288/384 | 87.3% (83.0-90.7%) |
| `one_step` | `anywhere` | 1 | `alphabeta:2` | 654/768 | 100.0% (99.4-100.0%) |
| `one_step` | `anywhere` | 1 | `greedy` | 382/384 | 100.0% (99.0-100.0%) |
| `one_step` | `anywhere` | 1 | `random` | 280/384 | 100.0% (98.6-100.0%) |
| `one_step` | `anywhere` | 2 | `alphabeta:2` | 580/768 | 73.8% (70.1-77.2%) |
| `one_step` | `anywhere` | 2 | `greedy` | 372/384 | 72.6% (67.8-76.9%) |
| `one_step` | `anywhere` | 2 | `random` | 291/384 | 87.1% (82.8-90.5%) |
| `one_step` | `anywhere` | 3 | `alphabeta:2` | 610/768 | 68.0% (64.2-71.6%) |
| `one_step` | `anywhere` | 3 | `greedy` | 375/384 | 71.6% (66.8-75.9%) |
| `one_step` | `anywhere` | 3 | `random` | 291/384 | 87.6% (83.3-90.9%) |
| `one_step` | `anywhere` | 5 | `alphabeta:2` | 620/768 | 62.7% (58.9-66.5%) |
| `one_step` | `anywhere` | 5 | `greedy` | 377/384 | 67.2% (62.4-71.8%) |
| `one_step` | `anywhere` | 5 | `random` | 284/384 | 88.2% (83.9-91.5%) |
| `teleport` | `adjacent` | 1 | `alphabeta:2` | 356/384 | 100.0% (98.9-100.0%) |
| `teleport` | `adjacent` | 1 | `greedy` | 384/384 | 100.0% (99.0-100.0%) |
| `teleport` | `adjacent` | 1 | `random` | 311/384 | 100.0% (98.8-100.0%) |
| `teleport` | `adjacent` | 2 | `alphabeta:2` | 352/384 | 69.3% (64.3-73.9%) |
| `teleport` | `adjacent` | 2 | `greedy` | 384/384 | 54.4% (49.4-59.3%) |
| `teleport` | `adjacent` | 2 | `random` | 314/384 | 84.2% (79.8-87.8%) |
| `teleport` | `adjacent` | 3 | `alphabeta:2` | 349/384 | 71.8% (66.8-76.2%) |
| `teleport` | `adjacent` | 3 | `greedy` | 384/384 | 61.5% (56.5-66.2%) |
| `teleport` | `adjacent` | 3 | `random` | 315/384 | 81.7% (77.1-85.6%) |
| `teleport` | `adjacent` | 5 | `alphabeta:2` | 353/384 | 66.0% (60.9-70.8%) |
| `teleport` | `adjacent` | 5 | `greedy` | 384/384 | 65.6% (60.7-70.2%) |
| `teleport` | `adjacent` | 5 | `random` | 306/384 | 81.2% (76.5-85.2%) |
| `teleport` | `anywhere` | 1 | `alphabeta:2` | 358/384 | 100.0% (98.9-100.0%) |
| `teleport` | `anywhere` | 1 | `greedy` | 384/384 | 100.0% (99.0-100.0%) |
| `teleport` | `anywhere` | 1 | `random` | 316/384 | 100.0% (98.8-100.0%) |
| `teleport` | `anywhere` | 2 | `alphabeta:2` | 350/384 | 70.3% (65.3-74.8%) |
| `teleport` | `anywhere` | 2 | `greedy` | 384/384 | 52.9% (47.9-57.8%) |
| `teleport` | `anywhere` | 2 | `random` | 322/384 | 82.5% (77.9-86.2%) |
| `teleport` | `anywhere` | 3 | `alphabeta:2` | 339/384 | 62.4% (57.1-67.4%) |
| `teleport` | `anywhere` | 3 | `greedy` | 384/384 | 59.9% (54.9-64.7%) |
| `teleport` | `anywhere` | 3 | `random` | 318/384 | 82.7% (78.2-86.5%) |
| `teleport` | `anywhere` | 5 | `alphabeta:2` | 380/422 | 61.6% (56.6-66.3%) |
| `teleport` | `anywhere` | 5 | `greedy` | 384/384 | 59.9% (54.9-64.7%) |
| `teleport` | `anywhere` | 5 | `random` | 303/384 | 82.8% (78.2-86.7%) |

## Verdict (S >= 2)

- **teleport**: P(win | scored first) = **68.7%** (95% CI 67.5%-69.8%, n=6305; +18.7 pp vs 50%)
- **one_step**: P(win | scored first) = **74.0%** (95% CI 73.0%-75.0%, n=7594; +24.0 pp vs 50%)

Both move types snowball (`one_step` 74.0%, `teleport` 68.7%): scoring first is a substantial advantage in both.
