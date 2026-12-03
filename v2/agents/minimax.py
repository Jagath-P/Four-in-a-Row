"""Plain negamax, no pruning, no table. TODO(#8).

Deliberately the slow one. It is the baseline row of Table B (#13) and the
correctness oracle for #9: alpha-beta must return the same value at the same
depth. No ordering, no caching, no beam. Resist the urge.
"""
from __future__ import annotations

from v2.agents.base import Budget
from v2.core.moves import Move
from v2.core.state import GameState


class MinimaxAgent:
    def __init__(self, depth: int = 2, weights: dict | None = None, seed: int = 0) -> None:
        self.depth = depth
        self.weights = weights
        self.name = f"minimax:{depth}"
        self.nodes = 0

    def choose(self, state: GameState, budget: Budget) -> Move:
        raise NotImplementedError

    def negamax(self, state: GameState, depth: int, player: int) -> float:
        """TODO(#8). Count every node visited into self.nodes."""
        raise NotImplementedError

    def stats(self) -> dict:
        raise NotImplementedError
