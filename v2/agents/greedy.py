"""Depth-1 eval maximiser. TODO(#6).

Ties MUST be broken randomly. Without that, two Greedy agents play the same
game every time and a 384-game match tells you nothing.
"""
from __future__ import annotations

import random

from v2.agents.base import Budget
from v2.core.moves import Move
from v2.core.state import GameState


class GreedyAgent:
    name = "greedy"

    def __init__(self, seed: int = 0, weights: dict | None = None) -> None:
        self.rng = random.Random(seed)
        self.weights = weights

    def choose(self, state: GameState, budget: Budget) -> Move:
        raise NotImplementedError

    def stats(self) -> dict:
        raise NotImplementedError
