"""Transposition tests: different move orders reaching the same state must
produce the same Zobrist key (#5)."""
from __future__ import annotations

from v2.core.config import GameConfig, Opening
from v2.core.moves import Move, MoveKind, apply
from v2.core.state import GameState, idx
from v2.tests.conftest import board_from_str


def _play_seq(start: GameState, moves: list[Move]) -> GameState:
    s = start.copy()
    for m in moves:
        apply(s, m)
    return s


def test_phase1_alternate_transposition():
    cfg = GameConfig(N=6, K=4, P=6, opening=Opening.ALTERNATE)
    s0 = GameState.new(cfg)

    a1, a2 = idx(0, 0, 6), idx(0, 2, 6)
    b1, b2 = idx(5, 5, 6), idx(5, 3, 6)

    s_ab = _play_seq(s0, [
        Move(MoveKind.PLACE, -1, a1),
        Move(MoveKind.PLACE, -1, b1),
        Move(MoveKind.PLACE, -1, a2),
        Move(MoveKind.PLACE, -1, b2),
    ])
    s_ba = _play_seq(s0, [
        Move(MoveKind.PLACE, -1, a2),
        Move(MoveKind.PLACE, -1, b2),
        Move(MoveKind.PLACE, -1, a1),
        Move(MoveKind.PLACE, -1, b1),
    ])

    assert s_ab.board == s_ba.board
    assert s_ab.to_move == s_ba.to_move
    assert s_ab.zobrist_key == s_ba.zobrist_key == s_ab.recompute_key()


def test_phase1_one_two_two_double_turn_transposition():
    cfg = GameConfig(N=6, K=4, P=6, opening=Opening.ONE_TWO_TWO)
    s0 = GameState.new(cfg)

    p1 = idx(2, 2, 6)
    p2_a, p2_b = idx(0, 0, 6), idx(0, 5, 6)

    s1 = _play_seq(s0, [
        Move(MoveKind.PLACE, -1, p1),
        Move(MoveKind.PLACE, -1, p2_a),
        Move(MoveKind.PLACE, -1, p2_b),
    ])
    s2 = _play_seq(s0, [
        Move(MoveKind.PLACE, -1, p1),
        Move(MoveKind.PLACE, -1, p2_b),
        Move(MoveKind.PLACE, -1, p2_a),
    ])

    assert s1.board == s2.board
    assert s1.to_move == s2.to_move
    assert s1.zobrist_key == s2.zobrist_key == s1.recompute_key()


def test_phase2_move_order_transposition():
    s0 = board_from_str("""
        X . . . . .
        . X . . . .
        . . . . . .
        . . . . . .
        . . . . O .
        . . . . . O
    """)
    s0.zobrist_key = s0.recompute_key()

    x1_from, x1_to = idx(0, 0, 6), idx(0, 1, 6)
    x2_from, x2_to = idx(1, 1, 6), idx(1, 2, 6)
    o1_from, o1_to = idx(4, 4, 6), idx(4, 3, 6)
    o2_from, o2_to = idx(5, 5, 6), idx(5, 4, 6)

    s1 = _play_seq(s0, [
        Move(MoveKind.MOVE, x1_from, x1_to),
        Move(MoveKind.MOVE, o1_from, o1_to),
        Move(MoveKind.MOVE, x2_from, x2_to),
        Move(MoveKind.MOVE, o2_from, o2_to),
    ])
    s2 = _play_seq(s0, [
        Move(MoveKind.MOVE, x2_from, x2_to),
        Move(MoveKind.MOVE, o2_from, o2_to),
        Move(MoveKind.MOVE, x1_from, x1_to),
        Move(MoveKind.MOVE, o1_from, o1_to),
    ])

    assert s1.board == s2.board
    assert s1.turns_used == s2.turns_used
    assert s1.scores == s2.scores
    assert s1.to_move == s2.to_move
    assert s1.zobrist_key == s2.zobrist_key == s1.recompute_key()


def test_same_board_different_turns_or_scores_has_different_key():
    s_a = board_from_str("""
        X . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . O
    """, turns_used=(2, 2), scores=(0, 0))
    s_b = board_from_str("""
        X . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . O
    """, turns_used=(4, 4), scores=(0, 0))
    s_c = board_from_str("""
        X . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . O
    """, turns_used=(2, 2), scores=(1, 0))

    assert s_a.recompute_key() != s_b.recompute_key()
    assert s_a.recompute_key() != s_c.recompute_key()
