"""The referee and the game record."""
from __future__ import annotations

import json
import random
import time
from dataclasses import asdict, dataclass, field

from v2.agents.base import Budget, wants_swap
from v2.core.config import STANDARD, GameConfig, Opening
from v2.core.moves import Move, MoveKind, apply, legal_moves
from v2.core.state import P1, P2, GameState, Phase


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
        d = json.loads(s)
        d["agent_names"] = tuple(d["agent_names"])
        d["score_events"] = [tuple(e) for e in d.get("score_events", [])]
        return cls(**d)


def play_game(agent_a, agent_b, config: GameConfig = STANDARD, seed: int = 0,
              random_opening_plies: int = 0, budget: Budget | None = None) -> GameRecord:
    """Play one game: `agent_a` is player 1, `agent_b` is player 2.

    Validates every agent move against `legal_moves` and raises on an illegal
    one, naming the move.

    Under the pie opening the player to move after the first placement is asked
    whether it wants to swap sides - see `agents.base.wants_swap`. A taken swap
    is recorded in `moves` as a SWAP so a record still replays, and it counts
    towards `plies` the way every recorded entry does, but it is not a board
    move: `apply()` rejects it and the random opening never chooses it.
    """
    state = GameState.new(config)
    rng = random.Random(seed)
    move_budget = budget if budget is not None else Budget()
    agents = {P1: agent_a, P2: agent_b}
    pie_offered = config.opening is not Opening.PIE   # nothing to offer
    board_plies = 0        # the random opening counts board moves, not the swap

    moves: list[dict] = []
    per_move_time: list[float] = []
    per_move_nodes: list[int] = []
    score_events: list[tuple[int, int, int]] = []
    first_scorer: int | None = None

    while state.winner is None:
        player = state.to_move
        if (not pie_offered and state.phase is Phase.PLACEMENT
                and state.placements_made == 1):
            # Asked of the agent, never drawn from `legal_moves` and never left
            # to the random opening. The swap exchanges which agent sits on
            # which side, which no GameState can express, so it is not a move -
            # see #31, and `agents.base.wants_swap`. Offered once: declining
            # spends it.
            pie_offered = True
            if wants_swap(agents[player], state):
                moves.append(Move(MoveKind.SWAP).to_dict())
                per_move_time.append(0.0)
                per_move_nodes.append(0)
                agents[P1], agents[P2] = agents[P2], agents[P1]
                continue

        legal = legal_moves(state)
        if board_plies < random_opening_plies:
            move = rng.choice(legal)
            dt = 0.0
            nodes = 0
        else:
            agent = agents[player]
            t0 = time.perf_counter()
            move = agent.choose(state, move_budget)
            dt = time.perf_counter() - t0
            if move not in legal:
                raise ValueError(
                    f"Illegal move {move!s} by player {player} ({agent.name})"
                )
            st = agent.stats() or {}
            nodes = int(st.get("nodes", 0))

        moves.append(move.to_dict())
        per_move_time.append(dt)
        per_move_nodes.append(nodes)
        board_plies += 1

        rec = apply(state, move)
        if rec.points:
            if first_scorer is None:
                first_scorer = player
            score_events.append((len(moves), player, rec.points))

    reason = "points" if max(state.scores) >= config.S else "cap"
    return GameRecord(
        config=config.to_dict(),
        seed=seed,
        agent_names=(agents[P1].name, agents[P2].name),
        winner=state.winner,
        final_scores=state.scores[:],
        plies=len(moves),
        phase2_turns=state.turns_used[:],
        first_scorer=first_scorer,
        score_events=score_events,
        moves=moves,
        per_move_time=per_move_time,
        per_move_nodes=per_move_nodes,
        terminal_reason=reason,
    )


def replay(record: GameRecord) -> GameState:
    """Re-apply a record's moves and return the final state."""
    cfg = GameConfig.from_dict(record.config)
    state = GameState.new(cfg)
    for raw in record.moves:
        move = Move.from_dict(raw)
        if move.kind is MoveKind.SWAP:
            continue
        apply(state, move)
    return state
