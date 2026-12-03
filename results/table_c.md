# Table C - eval component ablation

Each variant plays the full eval, colours swapped every game. Score counts a draw as half. 95% Wilson interval.

## teleport

| Eval variant | games | win% vs full (95% CI) | Elo delta (95% CI) |
|---|---|---|---|
| full | 384 | 51.3% (46.3-56.3) | +9 (-26 to +44) |
| material only (window counts, nothing else) | 384 | 2.1% (1.1-4.1) | -669 (-788 to -550) |
| - double-threat term | 384 | 52.0% (47.0-56.9) | +14 (-21 to +48) |
| - gap reachability | 384 | 54.0% (49.0-59.0) | +28 (-7 to +63) |
| - mobility term | 384 | 22.3% (18.4-26.7) | -217 (-259 to -176) |
| - reserve value term | 384 | 52.0% (47.0-56.9) | +14 (-21 to +48) |
| - score differential term | 384 | 0.5% (0.1-1.9) | -912 (-1138 to -687) |

## one_step

| Eval variant | games | win% vs full (95% CI) | Elo delta (95% CI) |
|---|---|---|---|
| full | 384 | 48.4% (43.5-53.4) | -11 (-46 to +24) |
| material only (window counts, nothing else) | 384 | 10.5% (7.9-14.0) | -371 (-428 to -315) |
| - double-threat term | 384 | 46.7% (41.8-51.7) | -23 (-57 to +12) |
| - gap reachability | 384 | 52.2% (47.2-57.2) | +15 (-19 to +50) |
| - mobility term | 384 | 49.2% (44.3-54.2) | -5 (-40 to +29) |
| - reserve value term | 384 | 49.6% (44.6-54.6) | -3 (-37 to +32) |
| - score differential term | 384 | 4.6% (2.9-7.1) | -528 (-611 to -446) |

## Reserve weight sweep (teleport)

| w_h | games | win% vs full (95% CI) |
|---|---|---|
| -60 | 384 | 50.7% (45.7-55.6) |
| -30 | 384 | 47.1% (42.2-52.1) |
| -15 | 384 | 51.3% (46.3-56.3) |
