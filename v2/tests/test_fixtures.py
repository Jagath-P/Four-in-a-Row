from v2.core.state import P1, P2
from v2.tests.conftest import parse_board, state_from_str


def test_parse_board():
    board, N = parse_board("""
        . . . . . .
        . X X X X .
        . . O . . .
        . . . . . .
        . . . . . .
        . . . . . .
    """)
    assert N == 6
    assert board[7:11] == [P1, P1, P1, P1]
    assert board[14] == P2
    assert board.count(P1) == 4 and board.count(P2) == 1


def test_state_from_str_infers_a_valid_config():
    s = state_from_str("""
        . . . . . .
        . X X X X .
        . . O . . .
        . . . . . .
        . . . . . .
        . . . . . .
    """)
    assert s.config.N == 6 and s.config.K == 4
    assert s.to_move == P1
    assert s.pieces_on_board(P1) == 4
    assert "X X X X" in str(s)
