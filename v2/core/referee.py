"""The referee and the game record. TODO(#4).

Write this against the stubs before #3 lands - it only ever calls
`legal_moves`, `apply` and `undo`.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from v2.core.config import STANDARD, GameConfig
from v2.core.state import GameState


@dataclass
class GameRecord:
    """One finished game. Every experiment reads this, so the field list is
    fixed - adding a field later means re-running 10,000 games to fill it."""
    config: dict
    seed: int
    agent_names: tuple[str, str]           # (player 1, player 2)
    winner: int | None                     # 1, 2, or 0 for a draw
    final_scores: list[int]                # length 3, index 0 unused
    plies: int                             # total moves played, both phases
    phase2_turns: list[int]                # length 3, index 0 unused
    first_scorer: int | None               # who scored first; None if nobody did
    score_events: list[tuple[int, int, int]] = field(default_factory=list)  # (ply, player, points)
    moves: list[dict] = field(default_factory=list)
    per_move_time: list[float] = field(default_factory=list)
    per_move_nodes: list[int] = field(default_factory=list)
    terminal_reason: str = "points"        # "points" | "cap"

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, s: str) -> "GameRecord":
        return cls(**json.loads(s))


def play_game(agent_a, agent_b, config: GameConfig = STANDARD, seed: int = 0,
              random_opening_plies: int = 0) -> GameRecord:
    """Play one game: `agent_a` is player 1, `agent_b` is player 2. TODO(#4).

    Validate every agent move against `legal_moves` and raise on an illegal
    one, naming the move. Never silently correct it - an agent quietly having
    its moves fixed is how you get experiments that measure nothing.

    `random_opening_plies` plays the first n plies uniformly at random before
    handing over. Deterministic agents play an identical game otherwise, so
    this is what makes a 384-game match mean anything (#11).
    """
    raise NotImplementedError


def replay(record: GameRecord) -> GameState:
    """Re-apply a record's moves and return the final state. TODO(#4)."""
    raise NotImplementedError
