"""Uniform random play. The Elo scale is anchored at this agent = 0."""
from __future__ import annotations

import random
import time

from v2.agents.base import Budget
from v2.core.moves import Move, legal_moves
from v2.core.state import GameState


class RandomAgent:
    name = "random"

    def __init__(self, seed: int = 0) -> None:
        # its own RNG instance, so parallel arena workers do not share state
        self.rng = random.Random(seed)
        self._time = 0.0

    def choose(self, state: GameState, budget: Budget) -> Move:
        t0 = time.perf_counter()
        move = self.rng.choice(legal_moves(state))
        self._time = time.perf_counter() - t0
        return move

    def stats(self) -> dict:
        return {"nodes": 0, "time_s": self._time, "depth_reached": 0}
