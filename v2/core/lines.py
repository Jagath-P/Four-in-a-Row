"""Line detection and clearing.

Patterns are precomputed once per config. They are called *patterns* rather
than *windows* because the TA raised square shapes as an alternative scoring
shape; keeping the type general makes that an afternoon later instead of a
rewrite.
"""
from __future__ import annotations

from dataclasses import dataclass

from v2.core.config import GameConfig
from v2.core.state import AXES, EMPTY, GameState, in_bounds


@dataclass(frozen=True)
class Patterns:
    """All scoring shapes for a config, plus a reverse index by cell."""
    shapes: tuple[tuple[int, ...], ...]       # each is a tuple of K flat cell indices
    by_cell: tuple[tuple[int, ...], ...]      # cell -> indices into `shapes`

    def __len__(self) -> int:
        return len(self.shapes)


def build_patterns(config: GameConfig) -> Patterns:
    """Every run of K cells along a row, column or either diagonal.

    `by_cell[i]` lists every shape containing cell i. The eval (#7) and the
    phase-1 legality check both depend on it; a full board scan instead is the
    difference between a usable bot and an unusable one.
    """
    N, K = config.N, config.K
    shapes: list[tuple[int, ...]] = []
    for dr, dc in AXES:
        for r in range(N):
            for c in range(N):
                er, ec = r + dr * (K - 1), c + dc * (K - 1)
                if in_bounds(er, ec, N):
                    shapes.append(tuple((r + dr * k) * N + c + dc * k for k in range(K)))
    by_cell: list[list[int]] = [[] for _ in range(N * N)]
    for si, shape in enumerate(shapes):
        for cell in shape:
            by_cell[cell].append(si)
    return Patterns(tuple(shapes), tuple(tuple(b) for b in by_cell))


_PATTERNS: dict[GameConfig, Patterns] = {}


def patterns_for(config: GameConfig) -> Patterns:
    """Cached accessor, so a config is only ever analysed once."""
    p = _PATTERNS.get(config)
    if p is None:
        p = _PATTERNS[config] = build_patterns(config)
    return p


_RAYS: dict[GameConfig, tuple] = {}


def rays_for(config: GameConfig) -> tuple:
    """`rays[cell][axis] = (forward cells, backward cells)`, nearest first.

    Walking these is how runs through one cell are found without a board scan.
    """
    r = _RAYS.get(config)
    if r is None:
        N = config.N
        out = []
        for i in range(N * N):
            r0, c0 = divmod(i, N)
            per_axis = []
            for dr, dc in AXES:
                fwd, bwd = [], []
                k = 1
                while in_bounds(r0 + dr * k, c0 + dc * k, N):
                    fwd.append((r0 + dr * k) * N + c0 + dc * k)
                    k += 1
                k = 1
                while in_bounds(r0 - dr * k, c0 - dc * k, N):
                    bwd.append((r0 - dr * k) * N + c0 - dc * k)
                    k += 1
                per_axis.append((tuple(fwd), tuple(bwd)))
            out.append(tuple(per_axis))
        r = _RAYS[config] = tuple(out)
    return r


def runs_through(state: GameState, player: int, cell: int) -> list[list[int]]:
    """Maximal runs of >= K of `player` that pass through `cell`.

    After a move only the destination can be part of a new run, so `apply`
    uses this instead of scanning the board.
    """
    board, K = state.board, state.config.K
    if board[cell] != player:
        return []
    runs = []
    for fwd, bwd in rays_for(state.config)[cell]:
        back = []
        for j in bwd:
            if board[j] != player:
                break
            back.append(j)
        run = back[::-1]
        run.append(cell)
        for j in fwd:
            if board[j] != player:
                break
            run.append(j)
        if len(run) >= K:
            runs.append(run)
    return runs


def find_runs(state: GameState, player: int) -> list[list[int]]:
    """Every *maximal* run of >= K of `player`'s pieces.

    Maximal matters: a run of K+1 is one line worth one point, and the whole
    run is removed. Returns a list of cell-index lists.
    """
    board, K = state.board, state.config.K
    rays = rays_for(state.config)
    runs = []
    for i, v in enumerate(board):
        if v != player:
            continue
        for axis, (fwd, bwd) in enumerate(rays[i]):
            # only start a run at its first cell, so each is reported once
            if bwd and board[bwd[0]] == player:
                continue
            run = [i]
            for j in fwd:
                if board[j] != player:
                    break
                run.append(j)
            if len(run) >= K:
                runs.append(run)
    return runs


def clear_runs(state: GameState, player: int, runs: list[list[int]]) -> int:
    """Remove the union of `runs`, credit the points, return the points.

    One point per run. Two crossing runs score 2 and the shared cell is removed
    once. Every removed cell adds one piece to `player`'s reserve. The score is
    capped at S: the game is over at S, and the Zobrist table stops there.

    No loop: clears cannot cascade. Removing pieces can only shorten or split
    runs, never lengthen one, so no clear can create a new run of K for either
    player. Find once, clear once.
    """
    if not runs:
        return 0
    z, board = state.zobrist, state.board
    cells = {c for run in runs for c in run}
    key = state.zobrist_key
    for c in cells:
        board[c] = EMPTY
        key ^= z.cell[c][player]
    res = state.reserves[player]
    key ^= z.reserves[player][res] ^ z.reserves[player][res + len(cells)]
    state.reserves[player] = res + len(cells)
    old = state.scores[player]
    new = min(state.config.S, old + len(runs))
    key ^= z.scores[player][old] ^ z.scores[player][new]
    state.scores[player] = new
    state.zobrist_key = key
    return new - old


def would_complete_line(state: GameState, player: int, cell: int) -> bool:
    """Would putting `player` on `cell` make K or more in a row?

    Used by the phase-1 legality filter. Checks only the shapes containing
    `cell` via `Patterns.by_cell`.
    """
    board = state.board
    pats = patterns_for(state.config)
    shapes = pats.shapes
    for si in pats.by_cell[cell]:
        for c in shapes[si]:
            if c != cell and board[c] != player:
                break
        else:
            return True
    return False
