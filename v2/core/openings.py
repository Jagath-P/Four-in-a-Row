"""Phase-1 turn order. TODO(#4).

A schedule is a flat list of player ids, one entry per piece placed, length
2*P. Expressing it this way makes 1-2-2 a pure function that is trivial to
test, and keeps the branching out of the referee.
"""
from __future__ import annotations

from v2.core.config import GameConfig, Opening, Phase2First
from v2.core.state import P1, P2


def placement_schedule(config: GameConfig) -> list[int]:
    """Who places each of the 2*P pieces, in order. TODO(#4).

    ALTERNATE:    1,2,1,2,1,2,...
    ONE_TWO_TWO:  P1 places 1, then players alternate placing 2, and a player
                  with one piece left places 1. For P=10 that is
                  1, 22, 11, 22, 11, 22, 11, 22, 11, 2  -- read as turns:
                  P1:1  P2:2  P1:2  P2:2  P1:2  P2:2  P1:2  P2:2  P1:2  P2:2  P1:1
                  so P1 takes 6 turns, P2 takes 5, and both end on 10.
    PIE:          same as ALTERNATE; the swap is handled by the referee after
                  the first placement.

    Derive it, do not hardcode it, and assert `schedule.count(1) == P` and
    `schedule.count(2) == P` for every even P from K+2 to 12.
    """
    P = config.P
    if config.opening is not Opening.ONE_TWO_TWO:
        return [P1, P2] * P
    left = {P1: P - 1, P2: P}
    sched, cur = [P1], P2
    while left[P1] or left[P2]:
        n = min(2, left[cur])
        sched += [cur] * n
        left[cur] -= n
        cur = 3 - cur
    return sched


def phase2_first_player(config: GameConfig, schedule: list[int]) -> int:
    """Who takes the first turn of phase 2. TODO(#4)."""
    if config.phase2_first is Phase2First.P1:
        return P1
    if config.phase2_first is Phase2First.P2:
        return P2
    return 3 - schedule[-1]  # NOT_LAST
