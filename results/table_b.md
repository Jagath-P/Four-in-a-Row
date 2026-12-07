# Table B - search feature ablation

Cumulative variants on a fixed position set drawn from self-play. The sound variants (up to iterative deepening) must agree with plain minimax on every position; the last two trade exactness for depth and their disagreement rate is the price.

### Depth 1

_200 positions._

| Variant | nodes/move | vs plain | ms/move | b<sub>eff</sub> | TT hit rate | same value as plain minimax |
|:---|---:|---:|---:|---:|---:|:---|
| plain minimax | 124 | 1.0x | 4.2 | 124.29 | - | 100% |
| + alpha-beta | 128 | 1.0x | 4.3 | 128.38 | 0% | 100% |
| + move ordering | 125 | 1.0x | 3.9 | 125.26 | 0% | 100% |
| + transposition table | 125 | 1.0x | 3.9 | 125.26 | 0% | 100% |
| + iterative deepening | 125 | 1.0x | 3.9 | 125.26 | 0% | 100% |
| + candidate filter | 123 | 1.0x | 3.8 | 123.42 | 0% | 100%  *unsound* |
| + beam (full) | 123 | 1.0x | 3.6 | 123.42 | 0% | 100%  *unsound* |

### Depth 2

_200 positions._

| Variant | nodes/move | vs plain | ms/move | b<sub>eff</sub> | TT hit rate | same value as plain minimax |
|:---|---:|---:|---:|---:|---:|:---|
| plain minimax | 18,474 | 1.0x | 850.3 | 135.92 | - | 100% |
| + alpha-beta | 2,621 | 7.0x | 125.7 | 51.19 | 0% | 100% |
| + move ordering | 866 | 21.3x | 64.1 | 29.42 | 0% | 100% |
| + transposition table | 673 | 27.5x | 53.5 | 25.94 | 1% | 100% |
| + iterative deepening | 715 | 25.8x | 54.0 | 26.74 | 1% | 100% |
| + candidate filter | 682 | 27.1x | 54.6 | 26.12 | 1% | 100%  *unsound* |
| + beam (full) | 682 | 27.1x | 53.7 | 26.12 | 1% | 100%  *unsound* |

### Depth 3

_200 positions._

| Variant | nodes/move | vs plain | ms/move | b<sub>eff</sub> | TT hit rate | same value as plain minimax |
|:---|---:|---:|---:|---:|---:|:---|
| plain minimax | 2,808,266 | 1.0x | 125,151.3 | 141.08 | - | 100% |
| + alpha-beta | 56,288 | 49.9x | 2,513.1 | 38.32 | 0% | 100% |
| + move ordering | 21,163 | 132.7x | 1,139.5 | 27.66 | 0% | 100% |
| + transposition table | 20,167 | 139.2x | 1,036.7 | 27.22 | 16% | 100% |
| + iterative deepening | 20,023 | 140.3x | 1,033.5 | 27.15 | 13% | 100% |
| + candidate filter | 19,734 | 142.3x | 1,040.1 | 27.02 | 13% | 100%  *unsound* |
| + beam (full) | 4,017 | 699.2x | 322.1 | 15.90 | 12% | 98%  *unsound* |
