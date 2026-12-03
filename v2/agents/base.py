"""The agent interface. Fully implemented except where marked."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from v2.core.moves import Move
from v2.core.state import GameState


@dataclass(frozen=True)
class Budget:
    """How much thinking an agent is allowed. Only set what applies."""
    depth: int | None = None
    time_s: float | None = None
    nodes: int | None = None
    iterations: int | None = None   # MCTS

    @staticmethod
    def of_depth(d: int) -> "Budget":
        return Budget(depth=d)

    @staticmethod
    def of_time(s: float) -> "Budget":
        return Budget(time_s=s)


@runtime_checkable
class Agent(Protocol):
    """Every bot implements this. `stats()` feeds the nodes/move and s/move
    columns of every results table, so fill it in even if some fields stay 0."""
    name: str

    def choose(self, state: GameState, budget: Budget) -> Move: ...

    def stats(self) -> dict: ...


def parse_spec(spec: str) -> Agent:
    """Build an agent from a string. TODO(#6).

    One parser shared by the arena, the experiments and the web UI, so a spec
    written in a CLI flag means the same thing everywhere:

        random
        greedy
        minimax:3
        alphabeta:4
        alphabeta:4,no-tt,no-ordering
        mcts:1000
    """
    raise NotImplementedError
