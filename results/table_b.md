# Table B - search feature ablation

Cumulative variants on a fixed position set drawn from self-play. The sound variants (up to iterative deepening) must agree with plain minimax on every position; the last two trade exactness for depth and their disagreement rate is the price.

### Depth 1

_200 positions._

| Variant | nodes/move | vs plain | ms/move | b<sub>eff</sub> | TT hit rate | same value as plain minimax |
|:---|---:|---:|---:|---:|---:|:---|
| plain minimax | 124 | 1.0x | 2.7 | 124.29 | - | 100% |
| + alpha-beta | 128 | 1.0x | 2.5 | 128.38 | 0% | 100% |
| + move ordering | 125 | 1.0x | 2.4 | 125.26 | 0% | 100% |
| + transposition table | 125 | 1.0x | 2.4 | 125.26 | 0% | 100% |
| + iterative deepening | 125 | 1.0x | 2.4 | 125.26 | 0% | 100% |
| + candidate filter | 123 | 1.0x | 2.4 | 123.42 | 0% | 100%  *unsound* |
| + beam (full) | 123 | 1.0x | 2.3 | 123.42 | 0% | 100%  *unsound* |

### Depth 2

_200 positions._

| Variant | nodes/move | vs plain | ms/move | b<sub>eff</sub> | TT hit rate | same value as plain minimax |
|:---|---:|---:|---:|---:|---:|:---|
| plain minimax | 18,474 | 1.0x | 642.8 | 135.92 | - | 100% |
| + alpha-beta | 2,621 | 7.0x | 93.2 | 51.19 | 0% | 100% |
| + move ordering | 866 | 21.3x | 47.8 | 29.42 | 0% | 100% |
| + transposition table | 673 | 27.5x | 40.9 | 25.94 | 1% | 100% |
| + iterative deepening | 715 | 25.8x | 41.9 | 26.74 | 1% | 96% |
| + candidate filter | 682 | 27.1x | 43.2 | 26.12 | 1% | 96%  *unsound* |
| + beam (full) | 682 | 27.1x | 43.5 | 26.12 | 1% | 96%  *unsound* |

### Depth 3

_200 positions._

| Variant | nodes/move | vs plain | ms/move | b<sub>eff</sub> | TT hit rate | same value as plain minimax |
|:---|---:|---:|---:|---:|---:|:---|
| plain minimax | 2,808,266 | 1.0x | 98,131.4 | 141.08 | - | 100% |
| + alpha-beta | 56,288 | 49.9x | 1,961.8 | 38.32 | 0% | 100% |
| + move ordering | 21,163 | 132.7x | 879.2 | 27.66 | 0% | 100% |
| + transposition table | 20,167 | 139.2x | 815.0 | 27.22 | 16% | 100% |
| + iterative deepening | 20,023 | 140.3x | 816.6 | 27.15 | 13% | 96% |
| + candidate filter | 19,734 | 142.3x | 811.6 | 27.02 | 13% | 96%  *unsound* |
| + beam (full) | 4,017 | 699.2x | 252.4 | 15.90 | 12% | 94%  *unsound* |
