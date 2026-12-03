"""Depth-1 eval maximiser: the rung of the ladder that shows the eval is worth
something on its own, before any search is layered on top.

Ties are broken randomly. Without that, two Greedy agents play an identical
game every time and a 384-game match tells you nothing.
"""
from __future__ import annotations

import random
import time

from v2.agents.base import Budget
from v2.agents.evaluate import WIN, evaluate
from v2.core.moves import Move, apply, legal_moves, undo
from v2.core.state import GameState


class GreedyAgent:
    name = "greedy"

    def __init__(self, seed: int = 0, weights: dict | None = None) -> None:
        self.rng = random.Random(seed)
        self.weights = weights
        self._nodes = 0
        self._time = 0.0

    def choose(self, state: GameState, budget: Budget) -> Move:
        t0 = time.perf_counter()
        player = state.to_move
        best = -float("inf")
        tied: list[Move] = []
        for move in legal_moves(state):
            rec = apply(state, move)
            self._nodes += 1
            if state.winner is not None:
                # 0 is a draw; a decided game dominates any heuristic score
                value = (0.0 if state.winner == 0
                         else WIN if state.winner == player else -WIN)
            else:
                value = evaluate(state, player, self.weights)
            undo(state, rec)
            if value > best:
                best, tied = value, [move]
            elif value == best:
                tied.append(move)
        self._time = time.perf_counter() - t0
        return self.rng.choice(tied)

    def stats(self) -> dict:
        return {"nodes": self._nodes, "time_s": self._time, "depth_reached": 1}
