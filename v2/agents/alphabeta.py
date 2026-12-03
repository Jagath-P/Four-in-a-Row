"""Alpha-beta with iterative deepening, a transposition table and move
ordering. The main agent. TODO(#9).

Every feature is an independently switchable flag because Table B (#13) turns
them on one at a time and reports what each one bought. Build them in the order
of the flags below.

Features 5 and 6 (candidate filter, beam) are NOT sound - they can miss the
best move. That is a deliberate trade of exactness for depth, and Table B
reports the price. Keep them off in the correctness tests against #8.
"""
from __future__ import annotations

from dataclasses import dataclass

from v2.agents.base import Budget
from v2.core.moves import Move
from v2.core.state import GameState

EXACT, LOWER, UPPER = 0, 1, 2


@dataclass
class TTEntry:
    depth: int
    flag: int       # EXACT / LOWER / UPPER
    value: float
    best: Move | None


class AlphaBetaAgent:
    def __init__(self, depth: int = 3, weights: dict | None = None, seed: int = 0,
                 ordering: bool = True, tt: bool = True, iterative: bool = True,
                 candidate_filter: bool = True, beam: int | None = 20,
                 candidate_radius: int = 2) -> None:
        self.depth = depth
        self.weights = weights
        self.ordering = ordering
        self.tt_enabled = tt
        self.iterative = iterative
        self.candidate_filter = candidate_filter
        self.beam = beam
        self.candidate_radius = candidate_radius
        self.name = f"alphabeta:{depth}"
        self.table: dict[int, TTEntry] = {}
        self.nodes = 0

    def choose(self, state: GameState, budget: Budget) -> Move:
        """Iterative deepening to the budget, returning the best move from the
        last *completed* depth. TODO(#9)."""
        raise NotImplementedError

    def search(self, state: GameState, depth: int, alpha: float, beta: float,
               player: int) -> float:
        """TODO(#9)."""
        raise NotImplementedError

    def order_moves(self, state: GameState, moves: list[Move],
                    tt_move: Move | None, depth: int) -> list[Move]:
        """TT move, then immediate scoring moves, then blocks, then killers,
        then shallow-eval order. Worth more than everything else here
        combined: it takes the cost from about b^d to about b^(d/2). TODO(#9)."""
        raise NotImplementedError

    def candidates(self, state: GameState, moves: list[Move]) -> list[Move]:
        """Restrict destinations to within `candidate_radius` of any piece on
        the board, the way Gomoku engines do. Unsound but cuts branching about
        5x. TODO(#9)."""
        raise NotImplementedError

    def stats(self) -> dict:
        """Must include: nodes, time_s, depth_reached, tt_hits, tt_size."""
        raise NotImplementedError
