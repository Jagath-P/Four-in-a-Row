"""Tests for v2/core/referee.py and v2/core/openings.py."""
from __future__ import annotations

import random

import pytest

from v2.agents.base import Budget
from v2.core.config import QUICK, STANDARD, GameConfig, Opening, Phase2First
from v2.core.moves import Move, MoveKind, apply, legal_moves
from v2.core.openings import phase2_first_player, placement_schedule
from v2.core.referee import GameRecord, play_game, replay
from v2.core.state import P1, P2, GameState, Phase


class _RandomBot:
    def __init__(self, seed: int = 0, name: str = "rand") -> None:
        self.name = name
        self.rng = random.Random(seed)
        self._nodes = 0

    def choose(self, state: GameState, budget: Budget) -> Move:
        moves = legal_moves(state)
        self._nodes = len(moves)
        return self.rng.choice(moves)

    def stats(self) -> dict:
        return {"nodes": self._nodes}


class _FirstMoveBot:
    def __init__(self, name: str = "first") -> None:
        self.name = name

    def choose(self, state: GameState, budget: Budget) -> Move:
        return legal_moves(state)[0]

    def stats(self) -> dict:
        return {"nodes": 1}


class _SwapBot(_FirstMoveBot):
    def __init__(self, name: str = "swapper") -> None:
        super().__init__(name)
        self.swapped = False

    def choose(self, state: GameState, budget: Budget) -> Move:
        if (state.config.opening is Opening.PIE
                and state.phase is Phase.PLACEMENT
                and state.placements_made == 1
                and not self.swapped):
            self.swapped = True
            return Move(MoveKind.SWAP)
        return super().choose(state, budget)


class _BadBot:
    name = "bad"

    def __init__(self, bad_move: Move) -> None:
        self.bad_move = bad_move

    def choose(self, state: GameState, budget: Budget) -> Move:
        return self.bad_move

    def stats(self) -> dict:
        return {}


def test_122_sequence_p10_literal():
    sched = placement_schedule(STANDARD)
    assert sched == [1, 2, 2, 1, 1, 2, 2, 1, 1, 2, 2, 1, 1, 2, 2, 1, 1, 2, 2, 1]


@pytest.mark.parametrize("opening", list(Opening))
@pytest.mark.parametrize("P", [6, 8, 10, 12])
def test_phase1_ends_with_p_pieces_each(opening, P):
    cfg = GameConfig(N=8, K=4, P=P, opening=opening)
    sched = placement_schedule(cfg)
    assert len(sched) == 2 * P
    assert sched.count(P1) == P
    assert sched.count(P2) == P

    state = GameState.new(cfg)
    for expected_player in sched:
        assert state.phase is Phase.PLACEMENT
        assert state.to_move == expected_player
        apply(state, legal_moves(state)[0])
    assert state.phase is Phase.MOVEMENT
    assert state.pieces_on_board(P1) + state.reserves[P1] == P
    assert state.pieces_on_board(P2) + state.reserves[P2] == P


@pytest.mark.parametrize("opening", list(Opening))
def test_phase2_first_player_options(opening):
    sched = placement_schedule(GameConfig(opening=opening))
    assert phase2_first_player(GameConfig(opening=opening, phase2_first=Phase2First.P1), sched) == P1
    assert phase2_first_player(GameConfig(opening=opening, phase2_first=Phase2First.P2), sched) == P2
    not_last = phase2_first_player(GameConfig(opening=opening, phase2_first=Phase2First.NOT_LAST), sched)
    assert not_last == 3 - sched[-1]


def test_1000_random_games_on_standard():
    for seed in range(1000):
        rec = play_game(_RandomBot(seed * 2, "a"), _RandomBot(seed * 2 + 1, "b"), STANDARD, seed=seed)
        assert rec.winner in (0, P1, P2)
        assert rec.terminal_reason in ("points", "cap")
        assert rec.plies == len(rec.moves) == len(rec.per_move_time) == len(rec.per_move_nodes)
        if rec.score_events:
            assert rec.first_scorer == rec.score_events[0][1]
        else:
            assert rec.first_scorer is None


def test_json_round_trip_and_replay():
    rec = play_game(_RandomBot(10, "a"), _RandomBot(20, "b"), QUICK, seed=42)
    restored = GameRecord.from_json(rec.to_json())
    assert restored == rec

    final = replay(restored)
    assert final.winner == rec.winner
    assert final.scores == rec.final_scores
    assert final.turns_used == rec.phase2_turns
    assert final.phase is Phase.OVER
    assert final.zobrist_key == final.recompute_key()


def test_same_seed_same_agents_identical_record():
    r1 = play_game(_RandomBot(7, "a"), _RandomBot(8, "b"), QUICK, seed=99, random_opening_plies=3)
    r2 = play_game(_RandomBot(7, "a"), _RandomBot(8, "b"), QUICK, seed=99, random_opening_plies=3)
    assert r1.winner == r2.winner
    assert r1.final_scores == r2.final_scores
    assert r1.plies == r2.plies
    assert r1.phase2_turns == r2.phase2_turns
    assert r1.first_scorer == r2.first_scorer
    assert r1.score_events == r2.score_events
    assert r1.moves == r2.moves
    assert r1.per_move_nodes == r2.per_move_nodes
    assert r1.terminal_reason == r2.terminal_reason


def test_random_opening_plies_diversifies_deterministic_bots():
    r0_a = play_game(_FirstMoveBot(), _FirstMoveBot(), QUICK, seed=1, random_opening_plies=0)
    r0_b = play_game(_FirstMoveBot(), _FirstMoveBot(), QUICK, seed=2, random_opening_plies=0)
    assert r0_a.moves == r0_b.moves

    r4_a = play_game(_FirstMoveBot(), _FirstMoveBot(), QUICK, seed=1, random_opening_plies=4)
    r4_b = play_game(_FirstMoveBot(), _FirstMoveBot(), QUICK, seed=2, random_opening_plies=4)
    assert r4_a.moves[:4] != r4_b.moves[:4]


def test_illegal_move_raises_naming_move():
    bad = Move(MoveKind.MOVE, 0, 1)  # illegal in phase 1
    with pytest.raises(ValueError, match=str(bad)):
        play_game(_BadBot(bad), _FirstMoveBot(), QUICK, seed=0)


def test_pie_rule_swap_and_replay():
    cfg = GameConfig(N=6, K=4, P=6, S=1, M=20, opening=Opening.PIE)
    rec = play_game(_FirstMoveBot("alice"), _SwapBot("bob"), cfg, seed=0)
    assert rec.moves[1]["kind"] == "swap"
    assert rec.agent_names == ("bob", "alice")
    final = replay(rec)
    assert final.winner == rec.winner
    assert final.scores == rec.final_scores
