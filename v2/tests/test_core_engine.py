"""Engine tests for #3: state, line detection, move generation, apply/undo."""
import random

import pytest

from v2.core.config import QUICK, STANDARD, DropRule, GameConfig, MoveType
from v2.core.lines import (build_patterns, clear_runs, find_runs, patterns_for,
                           would_complete_line)
from v2.core.moves import Move, MoveKind, apply, legal_moves, neighbours_for, undo
from v2.core.openings import placement_schedule
from v2.core.state import EMPTY, P1, P2, GameState, Phase, idx
from v2.tests.conftest import state_from_str


def snapshot(s: GameState) -> tuple:
    return (tuple(s.board), s.to_move, s.phase, tuple(s.reserves), tuple(s.scores),
            tuple(s.turns_used), s.placements_made, s.zobrist_key, s.winner)


def keyed(s: GameState) -> GameState:
    s.zobrist_key = s.recompute_key()
    return s


# ---- state ------------------------------------------------------------------

@pytest.mark.parametrize("cfg", [STANDARD, QUICK])
def test_start_state(cfg):
    s = GameState.new(cfg)
    assert s.board == [EMPTY] * cfg.cells and s.to_move == P1
    assert s.phase is Phase.PLACEMENT and s.winner is None
    assert s.zobrist_key == s.recompute_key() != 0
    c = s.copy()
    c.board[0] = P1
    assert s.board[0] == EMPTY


def test_turns_and_scores_change_the_key():
    s = GameState.new(STANDARD)
    k = s.recompute_key()
    s.turns_used[P1] = 1
    assert s.recompute_key() != k
    s.turns_used[P1] = 0
    s.scores[P2] = 1
    assert s.recompute_key() != k


@pytest.mark.parametrize("P", [6, 8, 10, 12])
def test_one_two_two_schedule(P):
    sched = placement_schedule(GameConfig(N=8, K=4, P=P))
    assert sched.count(P1) == P and sched.count(P2) == P and sched[0] == P1
    turns = []
    for p in sched:
        if turns and turns[-1][0] == p:
            turns[-1][1] += 1
        else:
            turns.append([p, 1])
    assert [n for _, n in turns] == [1] + [2] * (P - 1) + [1]


# ---- patterns ---------------------------------------------------------------

def test_patterns_and_index():
    pats = build_patterns(STANDARD)
    # 8x8, K=5: 4 per row/col line, 16 per diagonal direction
    assert len(pats) == 8 * 4 * 2 + 16 * 2
    for cell, shapes in enumerate(pats.by_cell):
        assert all(cell in pats.shapes[si] for si in shapes)
    assert sum(len(b) for b in pats.by_cell) == len(pats) * 5
    assert patterns_for(STANDARD) is patterns_for(STANDARD)


# ---- lines ------------------------------------------------------------------

LINES = {
    "row": """
        . . . . . .
        . X X X X .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .""",
    "col": """
        . . . . . .
        . . X . . .
        . . X . . .
        . . X . . .
        . . X . . .
        . . . . . .""",
    "diag": """
        X . . . . .
        . X . . . .
        . . X . . .
        . . . X . .
        . . . . . .
        . . . . . .""",
    "anti": """
        . . . . . .
        . . . . . X
        . . . . X .
        . . . X . .
        . . X . . .
        . . . . . .""",
}


def score_by_clearing(s: GameState, player: int = P1) -> tuple[int, int]:
    """(points, cells removed), checking reserve gain == cells removed."""
    before_res, before_on = s.reserves[player], s.pieces_on_board(player)
    pts = clear_runs(s, player, find_runs(s, player))
    removed = before_on - s.pieces_on_board(player)
    assert s.reserves[player] - before_res == removed
    assert s.zobrist_key == s.recompute_key()
    return pts, removed


@pytest.mark.parametrize("name", sorted(LINES))
def test_exactly_k_each_direction(name):
    s = keyed(state_from_str(LINES[name]))
    assert score_by_clearing(s) == (1, 4)
    assert s.pieces_on_board(P1) == 0 and s.scores[P1] == 1


@pytest.mark.parametrize("extra", [1, 2])
def test_long_run_scores_once_and_goes_whole(extra):
    row = ["X"] * (4 + extra) + ["."] * (8 - 4 - extra)
    board = "\n".join([" ".join(row)] + [" ".join("." * 8)] * 7)
    s = keyed(state_from_str(board, K=4))
    assert len(find_runs(s, P1)) == 1
    assert score_by_clearing(s) == (1, 4 + extra)


def test_two_disjoint_lines_score_two():
    s = keyed(state_from_str("""
        X X X X . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . X X X X"""))
    assert score_by_clearing(s) == (2, 8)


def test_two_crossing_lines_share_a_cell():
    s = keyed(state_from_str("""
        . . X . . .
        . . X . . .
        X X X X . .
        . . X . . .
        . . . . . .
        . . . . . ."""))
    assert score_by_clearing(s) == (2, 7)


def test_mixed_and_short_lines_score_nothing():
    s = keyed(state_from_str("""
        X X O X . .
        . . . . . .
        X X X . . .
        . . . . . .
        . . . . . .
        . . . . . ."""))
    assert score_by_clearing(s) == (0, 0)
    assert find_runs(s, P2) == []


def test_only_movers_pieces_count():
    s = keyed(state_from_str("""
        O O O O . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . ."""))
    assert score_by_clearing(s, P1) == (0, 0)


def test_scoring_through_apply_and_undo():
    s = keyed(state_from_str("""
        X X X . . .
        . . . X . .
        . . . . . .
        . . . O . .
        . . . . . .
        . . . . O O""", turns_used=(3, 3), S=3))
    before = snapshot(s)
    rec = apply(s, Move(MoveKind.MOVE, idx(1, 3, 6), idx(0, 3, 6)))
    assert s.scores[P1] == 1 and s.reserves[P1] == 4 and s.pieces_on_board(P1) == 0
    assert s.turns_used[P1] == 4 and s.to_move == P2 and s.winner is None
    assert s.zobrist_key == s.recompute_key()
    undo(s, rec)
    assert snapshot(s) == before


def test_reaching_s_ends_the_game():
    s = keyed(state_from_str("""
        X X X . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . O O""", reserves=(1, 0), scores=(0, 0), S=1))
    apply(s, Move(MoveKind.DROP, -1, 3))
    assert s.winner == P1 and s.phase is Phase.OVER


def test_turn_cap_ends_the_game():
    s = keyed(state_from_str("""
        X . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . O""", to_move=P2, scores=(1, 0), turns_used=(5, 4), M=5))
    apply(s, Move(MoveKind.MOVE, 35, 34))
    assert s.winner == P1 and s.phase is Phase.OVER


# ---- move generation --------------------------------------------------------

HAND = """
    . . . . . .
    . X . . . .
    . . . . . .
    . . . O . .
    . . . . . .
    X . . . . O"""


def kinds(moves):
    out = {}
    for m in moves:
        out[m.kind] = out.get(m.kind, 0) + 1
    return out


def test_hand_counted_teleport():
    # 2 pieces x 32 empties = 64 moves; drops next to (1,1): 8, next to (5,0): 3
    s = state_from_str(HAND, reserves=(1, 0))
    assert kinds(legal_moves(s)) == {MoveKind.MOVE: 64, MoveKind.DROP: 11}


def test_hand_counted_one_step():
    # (1,1) has 8 free neighbours, (5,0) has 3; drops as above
    s = state_from_str(HAND, reserves=(1, 0), move_type=MoveType.ONE_STEP)
    assert kinds(legal_moves(s)) == {MoveKind.MOVE: 11, MoveKind.DROP: 11}


def test_hand_counted_drop_anywhere_and_no_reserve():
    s = state_from_str(HAND, reserves=(1, 0), drop_rule=DropRule.ANYWHERE)
    assert kinds(legal_moves(s)) == {MoveKind.MOVE: 64, MoveKind.DROP: 32}
    assert kinds(legal_moves(state_from_str(HAND))) == {MoveKind.MOVE: 64}


def test_drop_anywhere_with_no_pieces_on_board():
    s = state_from_str("""
        . . . . . .
        . . . . . .
        . . . . . .
        . . . O . .
        . . . . . .
        . . . . . O""", reserves=(2, 0))
    assert kinds(legal_moves(s)) == {MoveKind.DROP: 34}


def test_boxed_in_means_pass():
    s = state_from_str("""
        X O . . . .
        O O . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .""", move_type=MoveType.ONE_STEP)
    assert legal_moves(s) == [Move(MoveKind.PASS)]


def test_phase1_excludes_line_completing_cells():
    s = state_from_str("""
        X X X . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .
        . . . . . .""", phase=Phase.PLACEMENT)
    targets = {m.to for m in legal_moves(s)}
    assert idx(0, 3, 6) not in targets and len(targets) == 32
    assert would_complete_line(s, P1, idx(0, 3, 6))
    assert not would_complete_line(s, P2, idx(0, 3, 6))


def test_phase1_forfeit_goes_to_reserve():
    s = GameState.new(QUICK)
    rec = apply(s, Move(MoveKind.PASS))
    assert s.reserves[P1] == 1 and s.placements_made == 1
    assert s.zobrist_key == s.recompute_key()
    undo(s, rec)
    assert snapshot(s) == snapshot(GameState.new(QUICK))


# ---- property test ----------------------------------------------------------

def independently_legal(s: GameState, m: Move) -> bool:
    """A second, deliberately naive statement of the rules."""
    b, me, cfg = s.board, s.to_move, s.config
    if m.kind is MoveKind.PLACE:
        return s.phase is Phase.PLACEMENT and b[m.to] == EMPTY
    if m.kind is MoveKind.MOVE:
        if b[m.frm] != me or b[m.to] != EMPTY:
            return False
        return cfg.move_type is MoveType.TELEPORT or m.to in neighbours_for(cfg)[m.frm]
    if m.kind is MoveKind.DROP:
        if s.reserves[me] == 0 or b[m.to] != EMPTY:
            return False
        return (cfg.drop_rule is DropRule.ANYWHERE or me not in b
                or any(b[j] == me for j in neighbours_for(cfg)[m.to]))
    return m.kind is MoveKind.PASS


FUZZ_CONFIGS = [
    STANDARD, QUICK,
    GameConfig(N=6, K=4, P=6, S=2, M=30, move_type=MoveType.ONE_STEP),
    GameConfig(N=7, K=4, P=8, S=3, M=30, drop_rule=DropRule.ANYWHERE),
]


def test_random_self_play_apply_undo_round_trip(fuzz_games):
    rng = random.Random(1234)
    scored = 0
    for g in range(fuzz_games):
        s = GameState.new(FUZZ_CONFIGS[g % len(FUZZ_CONFIGS)])
        while s.winner is None:
            moves = legal_moves(s)
            assert moves
            if rng.random() < 0.1:
                assert all(independently_legal(s, m) for m in moves)
            m = rng.choice(moves)
            assert independently_legal(s, m), m
            phase, me = s.phase, s.to_move
            before = snapshot(s)
            rec = apply(s, m)
            assert s.zobrist_key == s.recompute_key()
            if phase is Phase.PLACEMENT:
                assert find_runs(s, me) == [], "phase-1 move completed a line"
            assert find_runs(s, P1) == [] and find_runs(s, P2) == []
            s.check_invariants()
            if s.phase is not Phase.PLACEMENT:
                for p in (P1, P2):
                    assert s.pieces_on_board(p) + s.reserves[p] == s.config.P
            scored += rec.points
            after = snapshot(s)
            undo(s, rec)
            assert snapshot(s) == before
            apply(s, m)
            assert snapshot(s) == after
        assert s.phase is Phase.OVER
    assert scored > 0
