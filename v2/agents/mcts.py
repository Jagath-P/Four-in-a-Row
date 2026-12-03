"""UCT. TODO(#10). P2 - cut this before anything else.

Needs no eval, so putting it against alpha-beta separates "our search is good"
from "our eval is good". Those are different claims and the report should be
able to tell them apart.

Uniform random playouts are close to useless here: with ~440 legal moves in
phase 2, random play almost never completes a line, so every playout returns a
near-random result. Bias the playouts by sampling the top-k moves by eval, and
report the uniform-vs-biased comparison - "we tried uniform playouts and they
did not work, here is the win rate" is a real finding.
"""
from __future__ import annotations

import math

from v2.agents.base import Budget
from v2.core.moves import Move
from v2.core.state import GameState

C_UCT = math.sqrt(2)


class MCTSAgent:
    def __init__(self, iterations: int = 1000, c: float = C_UCT, seed: int = 0,
                 biased_playouts: bool = True, playout_top_k: int = 5,
                 weights: dict | None = None) -> None:
        self.iterations = iterations
        self.c = c
        self.biased_playouts = biased_playouts
        self.playout_top_k = playout_top_k
        self.weights = weights
        self.name = f"mcts:{iterations}"

    def choose(self, state: GameState, budget: Budget) -> Move:
        raise NotImplementedError

    def stats(self) -> dict:
        """Must include: iterations, tree_size, mean_playout_depth, time_s."""
        raise NotImplementedError
