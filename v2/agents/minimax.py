"""Plain negamax: no pruning, no transposition table, no move ordering.

Deliberately the slow one. It is the baseline row of Table B (#13) and the
independent correctness oracle for #9 - alpha-beta with its unsound features
switched off must return exactly this value at the same depth.

The recursion mirrors the reference search in v2/tests/test_alphabeta.py, which
alpha-beta was already validated against, so the two agree by construction
rather than by coincidence.

One subtlety worth keeping: the 1-2-2 opening means a player can move twice in
a row, so the sign flip is decided by looking at whose turn it actually is
after the move, not by alternating every ply.
"""
from __future__ import annotations

import random
import time

from v2.agents.base import Budget
from v2.agents.evaluate import WIN, evaluate
from v2.core.moves import Move, apply, legal_moves, undo
from v2.core.state import GameState


class MinimaxAgent:
    def __init__(self, depth: int = 2, weights: dict | None = None,
                 seed: int = 0) -> None:
        self.depth = depth
        self.weights = weights
        self.name = f"minimax:{depth}"
        self.rng = random.Random(seed)
        self.nodes = 0
        self._time = 0.0
        self._value = 0.0

    def choose(self, state: GameState, budget: Budget) -> Move:
        depth = budget.depth if budget and budget.depth else self.depth
        self.nodes = 0
        t0 = time.perf_counter()
        player = state.to_move
        best = -float("inf")
        tied: list[Move] = []
        for move in legal_moves(state):
            rec = apply(state, move)
            nxt = state.to_move
            value = (self.negamax(state, depth - 1, player) if nxt == player
                     else -self.negamax(state, depth - 1, nxt))
            undo(state, rec)
            if value > best:
                best, tied = value, [move]
            elif value == best:
                tied.append(move)
        self._time = time.perf_counter() - t0
        self._value = best
        self._depth_reached = depth
        return self.rng.choice(tied)

    def negamax(self, state: GameState, depth: int, player: int) -> float:
        """Value of `state` to `player`, searching `depth` more plies."""
        self.nodes += 1
        if state.winner is not None and state.winner != 0:
            return WIN + depth if state.winner == player else -WIN - depth
        if depth == 0 or state.winner is not None:
            return evaluate(state, player, self.weights)
        best = -float("inf")
        for move in legal_moves(state):
            rec = apply(state, move)
            nxt = state.to_move
            value = (self.negamax(state, depth - 1, player) if nxt == player
                     else -self.negamax(state, depth - 1, nxt))
            undo(state, rec)
            if value > best:
                best = value
        return best

    def stats(self) -> dict:
        return {
            "nodes": self.nodes,
            "time_s": self._time,
            "depth_reached": getattr(self, "_depth_reached", self.depth),
            # same shape as AlphaBetaAgent, so Table B can read both uniformly
            "per_depth": [{"depth": getattr(self, "_depth_reached", self.depth),
                           "value": self._value, "nodes": self.nodes}],
        }
