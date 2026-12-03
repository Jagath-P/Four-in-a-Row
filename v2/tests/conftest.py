"""Shared fixtures. `board_from_str` is used by every test in the repo."""
from __future__ import annotations

import pytest

from v2.core.config import PRESETS, QUICK, STANDARD, GameConfig
from v2.core.state import EMPTY, P1, P2, GameState, Phase, Zobrist

GLYPHS = {".": EMPTY, "_": EMPTY, "X": P1, "1": P1, "O": P2, "2": P2}


def parse_board(s: str) -> tuple[list[int], int]:
    """ASCII art to (flat board, N). Whitespace between cells is optional.

        parse_board('''
            . . . . . .
            . X X X X .
            . . O . . .
            . . . . . .
            . . . . . .
            . . . . . .
        ''')
    """
    rows = [[GLYPHS[ch] for ch in line.split() or list(line.strip())]
            for line in s.strip().splitlines() if line.strip()]
    N = len(rows[0])
    if len(rows) != N:
        raise ValueError(f"board must be square: {len(rows)} rows of width {N}")
    if any(len(r) != N for r in rows):
        raise ValueError("ragged board")
    return [v for row in rows for v in row], N


def state_from_str(s: str, *, to_move: int = P1, phase: Phase = Phase.MOVEMENT,
                   config: GameConfig | None = None, reserves=(0, 0),
                   scores=(0, 0), turns_used=(0, 0), **cfg) -> GameState:
    """Build a GameState from ASCII art, for hand-written test positions.

    `zobrist_key` is left at 0. A test that cares about the key must call
    `state.recompute_key()` itself once #3 has implemented it.
    """
    board, N = parse_board(s)
    if config is None:
        on_board = max(sum(1 for v in board if v == P1),
                       sum(1 for v in board if v == P2))
        K = cfg.pop("K", 4 if N <= 6 else 5)
        P = cfg.pop("P", max(on_board + max(reserves), K + 2))
        P += P % 2
        config = GameConfig(N=N, K=K, P=P, **cfg)
    return GameState(
        config=config, board=board, to_move=to_move, phase=phase,
        reserves=[0, reserves[0], reserves[1]],
        scores=[0, scores[0], scores[1]],
        turns_used=[0, turns_used[0], turns_used[1]],
        placements_made=sum(1 for v in board if v != EMPTY),
        zobrist_key=0, zobrist=Zobrist(config),
    )


board_from_str = state_from_str


@pytest.fixture
def standard() -> GameConfig:
    return STANDARD


@pytest.fixture
def quick() -> GameConfig:
    return QUICK


@pytest.fixture
def cfg_6x6k4() -> GameConfig:
    return QUICK


@pytest.fixture
def cfg_8x8k5() -> GameConfig:
    return STANDARD


@pytest.fixture
def cfg_10x10k6() -> GameConfig:
    return PRESETS["large"]


@pytest.fixture(params=sorted(PRESETS))
def any_preset(request) -> GameConfig:
    return PRESETS[request.param]


@pytest.fixture
def fuzz_games(request) -> int:
    """How many games the invariant fuzz tests (#5) should play.

    The --fuzz-games option is declared in the rootdir conftest.py, because
    pytest only reads pytest_addoption from there.
    """
    return request.config.getoption("--fuzz-games")
