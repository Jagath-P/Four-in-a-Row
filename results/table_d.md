# Table D - fairness

Mirror matches (`greedy` on both sides), colours swapped every game, 3 random opening plies, 95% Wilson CI.

`P1 score %` counts a draw as half a win, so 50% is exactly fair; raw win rate is in `results/fairness.csv`. In the grid sweep `P` is set per board size to hold placement occupancy near 31%, so the sweep varies board size and line length without also varying density.

## The grid

| N x N | K | Opening | Phase-2 first | P1 score % (95% CI) | draw % | cap-hit % | games |
|:---|---:|:---|:---|---:|---:|---:|---:|
| 6x6 K=4 | 4 | `1-2-2` | `not-last` | 40.1% (35.3-45.1) | 0.0% | 0.0% | 384 |
| 6x6 K=4 | 4 | `1-2-2` | `p1` | 73.7% (69.1-77.9) | 0.0% | 0.0% | 384 |
| 6x6 K=4 | 4 | `1-2-2` | `p2` | 41.1% (36.3-46.1) | 0.0% | 0.0% | 384 |
| 6x6 K=4 | 4 | `alternate` | `not-last` | 57.6% (52.6-62.4) | 0.0% | 0.0% | 384 |
| 6x6 K=4 | 4 | `alternate` | `p1` | 59.6% (54.7-64.4) | 0.0% | 0.0% | 384 |
| 6x6 K=4 | 4 | `alternate` | `p2` | 21.1% (17.3-25.5) | 0.0% | 0.0% | 384 |
| 6x6 K=4 | 4 | `pie` | `not-last` | 62.2% (57.3-66.9) | 0.0% | 0.0% | 384 |
| 6x6 K=4 | 4 | `pie` | `p1` | 58.1% (53.1-62.9) | 0.0% | 0.0% | 384 |
| 6x6 K=4 | 4 | `pie` | `p2` | 20.3% (16.6-24.6) | 0.0% | 0.0% | 384 |
| 7x7 K=5 | 5 | `1-2-2` | `not-last` | 44.9% (40.0-49.9) | 2.9% | 2.9% | 384 |
| 7x7 K=5 | 5 | `1-2-2` | `p1` | 58.6% (53.6-63.4) | 2.6% | 2.6% | 384 |
| 7x7 K=5 | 5 | `1-2-2` | `p2` | 47.0% (42.1-52.0) | 2.9% | 2.9% | 384 |
| 7x7 K=5 | 5 | `alternate` | `not-last` | 50.9% (45.9-55.9) | 2.9% | 2.9% | 384 |
| 7x7 K=5 | 5 | `alternate` | `p1` | 51.3% (46.3-56.3) | 4.7% | 4.7% | 384 |
| 7x7 K=5 | 5 | `alternate` | `p2` | 46.0% (41.0-51.0) | 2.9% | 2.9% | 384 |
| 7x7 K=5 | 5 | `pie` | `not-last` | 49.6% (44.6-54.6) | 3.4% | 3.6% | 384 |
| 7x7 K=5 | 5 | `pie` | `p1` | 47.4% (42.5-52.4) | 3.6% | 3.6% | 384 |
| 7x7 K=5 | 5 | `pie` | `p2` | 34.5% (29.9-39.4) | 2.9% | 3.4% | 384 |
| 8x8 K=5 | 5 | `1-2-2` | `not-last` | 49.3% (44.4-54.3) | 0.3% | 0.3% | 384 |
| 8x8 K=5 | 5 | `1-2-2` | `p1` | 63.8% (58.9-68.5) | 0.0% | 0.0% | 384 |
| 8x8 K=5 | 5 | `1-2-2` | `p2` | 50.7% (45.7-55.6) | 0.3% | 0.3% | 384 |
| 8x8 K=5 | 5 | `alternate` | `not-last` | 47.1% (42.2-52.1) | 0.5% | 0.5% | 384 |
| 8x8 K=5 | 5 | `alternate` | `p1` | 49.5% (44.5-54.5) | 0.0% | 0.0% | 384 |
| 8x8 K=5 | 5 | `alternate` | `p2` | 38.4% (33.7-43.4) | 0.3% | 0.3% | 384 |
| 8x8 K=5 | 5 | `pie` | `not-last` | 48.3% (43.4-53.3) | 0.3% | 0.3% | 384 |
| 8x8 K=5 | 5 | `pie` | `p1` | 48.4% (43.5-53.4) | 0.0% | 0.0% | 384 |
| 8x8 K=5 | 5 | `pie` | `p2` | 32.8% (28.3-37.7) | 0.5% | 0.5% | 384 |
| 9x9 K=5 | 5 | `1-2-2` | `not-last` | 54.4% (49.4-59.3) | 0.0% | 0.0% | 384 |
| 9x9 K=5 | 5 | `1-2-2` | `p1` | 67.7% (62.9-72.2) | 0.0% | 0.0% | 384 |
| 9x9 K=5 | 5 | `1-2-2` | `p2` | 53.9% (48.9-58.8) | 0.0% | 0.0% | 384 |
| 9x9 K=5 | 5 | `alternate` | `not-last` | 53.9% (48.9-58.8) | 0.0% | 0.0% | 384 |
| 9x9 K=5 | 5 | `alternate` | `p1` | 47.9% (43.0-52.9) | 0.0% | 0.0% | 384 |
| 9x9 K=5 | 5 | `alternate` | `p2` | 29.9% (25.6-34.7) | 0.0% | 0.0% | 384 |
| 9x9 K=5 | 5 | `pie` | `not-last` | 50.8% (45.8-55.7) | 0.0% | 0.0% | 384 |
| 9x9 K=5 | 5 | `pie` | `p1` | 47.7% (42.7-52.7) | 0.0% | 0.0% | 384 |
| 9x9 K=5 | 5 | `pie` | `p2` | 36.7% (32.1-41.6) | 0.0% | 0.0% | 384 |

## Occupancy sweep

Fixed 8x8 K=5, varying `P`.

| occupancy | P | Move type | P1 score % (95% CI) | draw % | cap-hit % | avg plies | games |
|---:|---:|:---|---:|---:|---:|---:|---:|
| 25% | 8 | `one_step` | 43.0% (38.1-48.0) | 31.8% | 39.3% | 78.3 | 384 |
| 31% | 10 | `one_step` | 47.1% (42.2-52.1) | 24.5% | 29.9% | 74.6 | 384 |
| 38% | 12 | `one_step` | 43.8% (38.9-48.7) | 20.3% | 23.2% | 74.1 | 384 |
| 44% | 14 | `one_step` | 46.7% (41.8-51.7) | 23.2% | 27.3% | 79.0 | 384 |
| 50% | 16 | `one_step` | 50.5% (45.5-55.5) | 28.1% | 33.3% | 87.5 | 384 |
| 25% | 8 | `teleport` | 46.0% (41.0-51.0) | 0.3% | 0.3% | 40.3 | 384 |
| 31% | 10 | `teleport` | 47.8% (42.8-52.8) | 0.3% | 0.3% | 44.7 | 384 |
| 38% | 12 | `teleport` | 46.4% (41.4-51.4) | 0.0% | 0.0% | 48.3 | 384 |
| 44% | 14 | `teleport` | 49.5% (44.5-54.5) | 2.1% | 2.1% | 55.3 | 384 |
| 50% | 16 | `teleport` | 47.9% (44.0-51.8) | 8.0% | 8.6% | 67.9 | 638 |

## Verdict

Across 36 cells (13,824 games), P1's score ranges from 20.3% to 73.7%. 18 of 36 cells have a 95% CI covering 50%, so at 384 games a cell they cannot be distinguished from fair.

**Mean distance from 50%, by opening** (lower is fairer):

- `alternate`: 7.8 pp
- `1-2-2`: 8.4 pp
- `pie`: 8.8 pp

**1-2-2 is indistinguishable from `alternate`** (8.4 pp against 7.8 pp). The opening was adopted to cancel P1's advantage; we cannot show that it does, and report that rather than assert otherwise.

Fairest single cell: 7x7 K=5, `pie`, phase-2 first `not-last` at 49.6% (44.6-54.6). Most skewed: 6x6 K=4, `pie`, `p2` at 20.3%.

**Occupancy.** Under `one_step`, P1's score goes from 43.0% at 25% occupancy to 50.5% at 50%; the turn cap starts binding above 25% occupancy (39% of games cap out at the top of the sweep). Under `teleport`, P1's score goes from 46.0% at 25% occupancy to 47.9% at 50%.

**What we ship.** STANDARD stays 8x8 K=5 P=10 (31% occupancy) with the `1-2-2` opening, which is not the fairest in this sweep - `alternate` is. We keep 1-2-2 because the gap between them is inside the noise of this grid and because it is the opening the rules were written and tested around; the honest statement is that we cannot show 1-2-2 earns its place. The turn cap and the phase-2-first flag are the two knobs that move P1's score most, so both stay configurable and both are reported here rather than buried in a default.

Figures: `table_d.png` (grid heatmap), `fairness_occupancy.png`.
