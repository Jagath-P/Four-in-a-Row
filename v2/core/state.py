"""Game state. Representation is fixed; the TODO bodies are for #3.

Conventions used everywhere in this codebase:

* Players are the ints 1 and 2. 0 means empty.
* Per-player lists (`reserves`, `scores`, `turns_used`) have length 3 and
  index 0 is unused, so `scores[player]` works with no off-by-one.
* Cells are flat indices into `board`, 0 .. N*N-1. Use `idx()` / `rc()`.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum

from v2.core.config import GameConfig

EMPTY = 0
P1 = 1
P2 = 2

#: the 8 directions as (dr, dc); the first 4 are the line axes
AXES = ((0, 1), (1, 0), (1, 1), (1, -1))
NEIGHBOURS = ((0, 1), (1, 0), (1, 1), (1, -1), (0, -1), (-1, 0), (-1, -1), (-1, 1))


class Phase(Enum):
    PLACEMENT = "placement"
    MOVEMENT = "movement"
    OVER = "over"


def opponent(player: int) -> int:
    return 3 - player


def idx(r: int, c: int, N: int) -> int:
    return r * N + c


def rc(i: int, N: int) -> tuple[int, int]:
    return divmod(i, N)


def in_bounds(r: int, c: int, N: int) -> bool:
    return 0 <= r < N and 0 <= c < N


class Zobrist:
    """Random keys for incremental hashing. Fixed seed for reproducibility.

    `turns_used` and `scores` are hashed as well as the board. The turn cap
    means the same board is a different search node depending on how many turns
    remain, so leaving them out makes the transposition table return values
    computed under a different deadline. That does not crash, it just makes the
    bot play nonsense. See docs/ARCHITECTURE.md.
    """

    def __init__(self, config: GameConfig, seed: int = 0xC0FFEE) -> None:
        rng = random.Random(seed)
        r = lambda: rng.getrandbits(64)
        self.cell = [[r() for _ in range(3)] for _ in range(config.cells)]
        self.to_move = [r() for _ in range(3)]
        self.phase = {p: r() for p in Phase}
        self.reserves = [[r() for _ in range(config.P + 1)] for _ in range(3)]
        self.scores = [[r() for _ in range(config.S + 1)] for _ in range(3)]
        self.turns_used = [[r() for _ in range(config.M + 1)] for _ in range(3)]


_ZOBRIST: dict[GameConfig, Zobrist] = {}


def zobrist_for(config: GameConfig) -> Zobrist:
    """One table per config; the fixed seed makes every instance identical anyway."""
    z = _ZOBRIST.get(config)
    if z is None:
        z = _ZOBRIST[config] = Zobrist(config)
    return z


@dataclass
class GameState:
    config: GameConfig
    board: list[int]
    to_move: int
    phase: Phase
    reserves: list[int]        # length 3, index 0 unused
    scores: list[int]          # length 3, index 0 unused
    turns_used: list[int]      # length 3, index 0 unused, phase-2 turns only
    placements_made: int       # pieces placed so far in phase 1
    zobrist_key: int
    winner: int | None = None  # None while playing, 0 for a draw, else 1 or 2
    zobrist: Zobrist = field(repr=False, default=None)  # type: ignore[assignment]

    # ---- construction -----------------------------------------------------

    @staticmethod
    def new(config: GameConfig) -> "GameState":
        """Fresh state at the start of phase 1. Every opening starts with P1."""
        st = GameState(
            config=config, board=[EMPTY] * config.cells, to_move=P1,
            phase=Phase.PLACEMENT, reserves=[0, 0, 0], scores=[0, 0, 0],
            turns_used=[0, 0, 0], placements_made=0, zobrist_key=0,
            zobrist=zobrist_for(config))
        st.zobrist_key = st.recompute_key()
        return st

    def copy(self) -> "GameState":
        """Deep copy of the mutable parts; config and zobrist are shared."""
        return GameState(
            config=self.config, board=self.board[:], to_move=self.to_move,
            phase=self.phase, reserves=self.reserves[:], scores=self.scores[:],
            turns_used=self.turns_used[:], placements_made=self.placements_made,
            zobrist_key=self.zobrist_key, winner=self.winner, zobrist=self.zobrist)

    # ---- queries ----------------------------------------------------------

    def pieces_on_board(self, player: int) -> int:
        return sum(1 for v in self.board if v == player)

    def empties(self) -> list[int]:
        return [i for i, v in enumerate(self.board) if v == EMPTY]

    def own_cells(self, player: int) -> list[int]:
        return [i for i, v in enumerate(self.board) if v == player]

    def recompute_key(self) -> int:
        """Hash from scratch. Only for tests - apply/undo maintain it."""
        if self.zobrist is None:
            self.zobrist = zobrist_for(self.config)
        z = self.zobrist
        k = z.to_move[self.to_move] ^ z.phase[self.phase]
        for i, v in enumerate(self.board):
            if v:
                k ^= z.cell[i][v]
        for p in (P1, P2):
            k ^= z.reserves[p][self.reserves[p]]
            k ^= z.scores[p][self.scores[p]]
            k ^= z.turns_used[p][self.turns_used[p]]
        return k

    def check_invariants(self) -> None:
        """Raise if anything is inconsistent. Called from the fuzz tests (#5)."""
        c = self.config
        for p in (P1, P2):
            placed_or_held = self.pieces_on_board(p) + self.reserves[p]
            if self.phase is not Phase.PLACEMENT and placed_or_held != c.P:
                raise AssertionError(
                    f"player {p}: on_board+reserve={placed_or_held}, expected {c.P}")
            if self.turns_used[p] > c.M:
                raise AssertionError(f"player {p} used {self.turns_used[p]} > M={c.M}")
            if self.scores[p] > c.S:
                raise AssertionError(f"player {p} scored {self.scores[p]} > S={c.S}")

    def __str__(self) -> str:
        """Readable board. You will stare at this for hours; keep it good."""
        N = self.config.N
        glyph = {EMPTY: ".", P1: "X", P2: "O"}
        head = "    " + " ".join(f"{c}" for c in range(N))
        rows = [f"{r:2d}  " + " ".join(glyph[self.board[idx(r, c, N)]] for c in range(N))
                for r in range(N)]
        tail = (f"  phase={self.phase.value} to_move={self.to_move} "
                f"scores={self.scores[1]}-{self.scores[2]} "
                f"reserve={self.reserves[1]}-{self.reserves[2]} "
                f"turns={self.turns_used[1]}/{self.turns_used[2]}")
        return "\n".join([head, *rows, tail])
