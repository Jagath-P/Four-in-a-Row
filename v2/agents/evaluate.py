"""The heuristic evaluation function. TODO(#7).

This is where the project's originality lives. Alpha-beta is textbook and every
group has it; an eval built around *this* game's mechanics is the part the
report can claim as new, and the whole of Table C (#14) measures it.

Every term is separately switchable via the weights dict, because #14 ablates
them one at a time. Do not hardcode any weight.
"""
from __future__ import annotations

from v2.core.state import GameState

#: Component weights. #14 zeroes these one at a time; a self-play tuner could
#: later write this file. The sign of `reserve` is an open question - under
#: teleport, clearing costs you K pieces off the board and each drop costs a
#: whole turn to bring one back, so a reserve piece may be worth *less* than a
#: placed one. #14 sweeps it.
DEFAULT_WEIGHTS: dict[str, float] = {
    "window": 1.0,          # the classic count-per-window term
    "window_f": [0, 1, 10, 50, 200, 1000],  # value of having n pieces in a window
    "double_threat": 300.0,
    "reachability": 1.0,    # scales windows whose gap no piece can reach
    "mobility": 2.0,
    "reserve": 15.0,
    "score": 10000.0,
    "block": 0.5,
}

WIN = 1_000_000.0


def evaluate(state: GameState, player: int,
             weights: dict | None = None) -> float:
    """Score the position from `player`'s point of view. TODO(#7).

    MUST be anti-symmetric: `evaluate(s, 1) == -evaluate(s, 2)` for every
    state. A non-symmetric eval makes the bot play differently as P1 than as
    P2, which silently invalidates every number in the fairness table (#15).
    Assert it over 1000 random positions.

    Terms, each gated on its weight:
      window        for each shape containing only `player`'s pieces, add
                    window_f[count]; subtract the same for the opponent. A
                    shape containing both is dead and scores nothing.
      reachability  a shape at K-1 is only a threat if some piece can reach the
                    gap. Under TELEPORT any piece can, so this is near
                    constant; under ONE_STEP it is decisive and must check the
                    gap's 8 neighbours plus reserve adjacency. Implement both.
      double_threat two shapes at K-1 whose gaps are different cells cannot
                    both be blocked in one turn. Usually the single biggest
                    Elo contributor in a connect-game eval.
      mobility      len(legal_moves(me)) - len(legal_moves(them))
      reserve       reserve difference; see the note on DEFAULT_WEIGHTS
      score         points difference, dominating everything else
      block         credit for occupying a shape the opponent needs
    """
    raise NotImplementedError


def evaluate_cells(state: GameState, player: int,
                   weights: dict | None = None) -> dict[int, float]:
    """Per-empty-cell eval, for the UI heatmap overlay (#22). TODO(#7)."""
    raise NotImplementedError
