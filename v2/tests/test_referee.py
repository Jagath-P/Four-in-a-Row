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
    """Always takes the pie swap. The decision is not a move (#31): the referee
    asks `wants_swap`, so returning SWAP from `choose` would be an illegal
    move, which is the point of the hook."""

    def __init__(self, name: str = "swapper", want: bool = True) -> None:
        super().__init__(name)
        self.want = want
        self.asked = 0

    def wants_swap(self, state: GameState) -> bool:
        self.asked += 1
        return self.want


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


PIE = GameConfig(N=6, K=4, P=6, S=1, M=20, opening=Opening.PIE)


def test_pie_rule_swap_and_replay():
    bob = _SwapBot("bob")
    rec = play_game(_FirstMoveBot("alice"), bob, PIE, seed=0)
    assert rec.moves[1]["kind"] == "swap"
    assert rec.agent_names == ("bob", "alice")
    assert bob.asked == 1                  # offered exactly once
    final = replay(rec)
    assert final.winner == rec.winner
    assert final.scores == rec.final_scores


def test_declining_the_pie_swap_spends_the_offer():
    """#31: the offer is resolved once. A bot that says no does not get asked
    again later in placement, and no SWAP is recorded."""
    bob = _SwapBot("bob", want=False)
    rec = play_game(_FirstMoveBot("alice"), bob, PIE, seed=0)
    assert bob.asked == 1
    assert not any(m["kind"] == "swap" for m in rec.moves)
    assert rec.agent_names == ("alice", "bob")


def test_the_swap_is_never_asked_outside_the_pie_opening():
    bob = _SwapBot("bob")
    for opening in (Opening.ALTERNATE, Opening.ONE_TWO_TWO):
        bob.asked = 0
        play_game(_FirstMoveBot("alice"), bob,
                  GameConfig(N=6, K=4, P=6, S=1, M=20, opening=opening), seed=0)
        assert bob.asked == 0, opening


def test_the_swap_is_not_a_legal_move_and_not_a_random_opening_ply():
    """#31 again, from the other side. Before the fix, SWAP was appended to the
    legal list, so `rng.choice` picked it in about 1 game in 36 - a rule firing
    by accident rather than by decision, which is what made the pie row of
    Table D unreadable."""
    s = GameState.new(PIE)
    apply(s, legal_moves(s)[0])
    assert s.placements_made == 1
    assert all(m.kind is not MoveKind.SWAP for m in legal_moves(s))

    # The outcome is now the policy's, not the dice's: with a random opening
    # covering the swap ply, a bot that wants it gets it every time and a bot
    # that does not never does.
    for seed in range(32):
        taken = play_game(_RandomBot(seed), _SwapBot(want=True), PIE,
                          seed=seed, random_opening_plies=4)
        kept = play_game(_RandomBot(seed), _SwapBot(want=False), PIE,
                         seed=seed, random_opening_plies=4)
        assert any(m["kind"] == "swap" for m in taken.moves), seed
        assert not any(m["kind"] == "swap" for m in kept.moves), seed


def test_the_random_opening_gives_the_same_number_of_board_plies_with_a_swap():
    """The SWAP occupies a slot in `moves`, so counting the random opening by
    `len(moves)` would quietly give a swapped game one fewer random ply than an
    unswapped one - and the pie row would then differ from the others for a
    reason that has nothing to do with the pie rule."""
    n = 4
    swapped = play_game(_FirstMoveBot("a"), _SwapBot("b"), PIE, seed=1,
                        random_opening_plies=n)
    kept = play_game(_FirstMoveBot("a"), _SwapBot("b", want=False), PIE, seed=1,
                     random_opening_plies=n)
    board = [m for m in swapped.moves if m["kind"] != "swap"]
    assert board[:n] == kept.moves[:n]


def test_the_default_swap_policy_reads_centrality():
    """No agent defines `wants_swap`, so the default decides: swap when the
    opening placement is above the median cell by K-windows through it."""
    from v2.agents.base import default_wants_swap

    s = GameState.new(PIE)
    apply(s, Move(MoveKind.PLACE, -1, 14))        # row 2, col 2 - central
    assert default_wants_swap(s) is True

    s = GameState.new(PIE)
    apply(s, Move(MoveKind.PLACE, -1, 0))         # a corner
    assert default_wants_swap(s) is False
