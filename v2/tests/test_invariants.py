"""Fuzz tests for engine invariants across configs (#5)."""
from __future__ import annotations

import random

from v2.core.config import (PRESETS, QUICK, STANDARD, DropRule, GameConfig,
                            MoveType, Opening, Phase2First)
from v2.core.moves import apply, legal_moves, undo
from v2.core.state import P1, P2, GameState, Phase

CONFIGS = [
    STANDARD,
    QUICK,
    PRESETS["large"],
    GameConfig(N=6, K=4, P=6, S=2, M=25, opening=Opening.ALTERNATE),
    GameConfig(N=6, K=4, P=6, S=2, M=25, move_type=MoveType.ONE_STEP),
    GameConfig(N=7, K=4, P=8, S=3, M=30, drop_rule=DropRule.ANYWHERE,
               phase2_first=Phase2First.P1),
    GameConfig(N=8, K=5, P=10, S=3, M=40, opening=Opening.PIE,
               phase2_first=Phase2First.P2),
]


def _assert_invariants(state: GameState) -> None:
    cfg = state.config
    assert state.zobrist_key == state.recompute_key()
    moves = legal_moves(state)
    assert len(moves) > 0

    for p in (P1, P2):
        assert state.turns_used[p] <= cfg.M
        if state.phase is Phase.PLACEMENT:
            assert state.pieces_on_board(p) + state.reserves[p] <= cfg.P
        else:
            assert state.pieces_on_board(p) + state.reserves[p] == cfg.P
        if state.winner is None:
            assert state.scores[p] < cfg.S
        else:
            assert state.scores[p] <= cfg.S

    state.check_invariants()


def test_fuzz_invariants_across_configs(fuzz_games: int) -> None:
    rng = random.Random(2026)
    for g in range(fuzz_games):
        cfg = CONFIGS[g % len(CONFIGS)]
        state = GameState.new(cfg)
        _assert_invariants(state)
        while state.winner is None:
            moves = legal_moves(state)
            move = rng.choice(moves)
            rec = apply(state, move)
            _assert_invariants(state)
            if rng.random() < 0.05:
                snap = (state.board[:], state.to_move, state.phase,
                        state.reserves[:], state.scores[:],
                        state.turns_used[:], state.placements_made,
                        state.zobrist_key, state.winner)
                undo(state, rec)
                _assert_invariants(state)
                apply(state, move)
                assert (state.board[:], state.to_move, state.phase,
                        state.reserves[:], state.scores[:],
                        state.turns_used[:], state.placements_made,
                        state.zobrist_key, state.winner) == snap
        assert state.phase is Phase.OVER
