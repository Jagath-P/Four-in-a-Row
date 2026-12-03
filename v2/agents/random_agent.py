"""Uniform random play. The Elo scale is anchored at this agent = 0. TODO(#6)."""
from __future__ import annotations

import random

from v2.agents.base import Budget
from v2.core.moves import Move
from v2.core.state import GameState


class RandomAgent:
    name = "random"

    def __init__(self, seed: int = 0) -> None:
        # its own RNG instance, so parallel arena workers do not share state
        self.rng = random.Random(seed)

    def choose(self, state: GameState, budget: Budget) -> Move:
        raise NotImplementedError

    def stats(self) -> dict:
        return {"nodes": 0, "time_s": 0.0, "depth_reached": 0}
