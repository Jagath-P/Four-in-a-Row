"""The heuristic evaluation function.

This is where the project's originality lives. Alpha-beta is textbook and every
group has it; an eval built around *this* game's mechanics is the part the
report can claim as new, and the whole of Table C (#14) measures it.

Every term is separately switchable via the weights dict, because #14 ablates
them one at a time. Do not hardcode any weight.
"""
from __future__ import annotations

import json
from pathlib import Path

from v2.core.config import DropRule, GameConfig, MoveType
from v2.core.lines import patterns_for
from v2.core.moves import neighbours_for
from v2.core.state import EMPTY, P1, P2, GameState, Phase

#: Component weights. #14 zeroes these one at a time; a self-play tuner could
#: later write this file. The sign of `reserve` is an open question - under
#: teleport, clearing costs you K pieces off the board and each drop costs a
#: whole turn to bring one back, so a reserve piece may be worth *less* than a
#: placed one. #14 sweeps it.
DEFAULT_WEIGHTS: dict[str, float] = {
    "window": 1.0,          # the classic count-per-window term
    "window_f": [0, 1, 10, 50, 200, 1000],  # value of having n pieces in a window
    "double_threat": 300.0,
    "reachability": 1.0,    # scales windows whose gap no piece can reach
    "mobility": 2.0,
    "reserve": 15.0,
    "score": 10000.0,
    "block": 0.5,
}

WIN = 1_000_000.0

WEIGHTS_PATH = Path(__file__).with_name("weights.json")
_LOADED: dict | None = None


def load_weights(path: str | Path | None = None) -> dict:
    """DEFAULT_WEIGHTS overlaid with `weights.json` (or `path`)."""
    global _LOADED
    if path is None and _LOADED is not None:
        return _LOADED
    w = dict(DEFAULT_WEIGHTS)
    p = Path(path) if path is not None else WEIGHTS_PATH
    if p.exists():
        w.update(json.loads(p.read_text()))
    if path is None:
        _LOADED = w
    return w


def _resolve(weights: dict | None) -> dict:
    """Missing keys fall back to the loaded defaults, so a variant can be
    written as just the components it changes, e.g. {"mobility": 0}."""
    base = load_weights()
    if weights is None or weights is base:
        return base
    return {**base, **weights}


_FK: dict[tuple, tuple[float, ...]] = {}


def _f_for_k(f: list[float], K: int) -> tuple[float, ...]:
    """`window_f` re-indexed by pieces *missing*, so one-short-of-a-line gets
    the same value whatever K is. Defined for K=5; shifted for K=4 and 6."""
    key = (tuple(f), K)
    out = _FK.get(key)
    if out is None:
        top = len(f) - 1
        out = _FK[key] = tuple(
            0.0 if n == 0 else float(f[max(0, min(top, top - (K - n)))])
            for n in range(K + 1))
    return out


def _mobility(state: GameState, player: int, nb, empties: int) -> int:
    """Legal-move count without building the moves."""
    board, cfg = state.board, state.config
    mine = [i for i, v in enumerate(board) if v == player]
    if cfg.move_type is MoveType.TELEPORT:
        n = len(mine) * empties
    else:
        n = sum(1 for f in mine for t in nb[f] if board[t] == EMPTY)
    if state.reserves[player] > 0:
        if cfg.drop_rule is DropRule.ANYWHERE or not mine:
            n += empties
        else:
            n += len({t for f in mine for t in nb[f] if board[t] == EMPTY})
    return n


def _reachable(state: GameState, player: int, gap: int, shape: tuple[int, ...],
               on_board: int, nb) -> bool:
    """Can `player` put a piece on `gap` next turn without breaking `shape`?

    A reserve piece always can: the gap neighbours a piece of the shape along
    its axis, so even the ADJACENT drop rule is satisfied. Otherwise a piece
    from outside the shape has to get there - any one under TELEPORT, only a
    neighbour of the gap under ONE_STEP.
    """
    if state.reserves[player] > 0:
        return True
    if state.config.move_type is MoveType.TELEPORT:
        return on_board > len(shape) - 1
    board = state.board
    return any(board[j] == player and j not in shape for j in nb[gap])


def evaluate(state: GameState, player: int,
             weights: dict | None = None) -> float:
    """Score the position from `player`'s point of view.

    Anti-symmetric by construction: every term is computed once from P1's side
    as (P1 part - P2 part) and the result is negated for P2, so
    `evaluate(s, 1) == -evaluate(s, 2)` holds exactly, not just approximately.

    Terms, each gated on its weight:
      window        for each shape containing only one side's pieces, that side
                    gets window_f[count]. A shape containing both is dead.
      reachability  a shape at K-1 is only a threat if some piece can reach the
                    gap. Unreachable ones are marked down towards a K-2 window.
                    Near constant under TELEPORT, decisive under ONE_STEP.
      double_threat two reachable shapes at K-1 whose gaps are different cells
                    cannot both be blocked in one turn
      mobility      legal-move count difference (phase 2 only)
      reserve       reserve difference; sign deliberately left to #14
      score         points difference, dominating everything else
      block         credit for occupying a shape the opponent needs
    """
    if state.winner is not None:
        if state.winner == 0:
            return 0.0
        return WIN if state.winner == player else -WIN

    w = _resolve(weights)
    cfg = state.config
    K = cfg.K
    board = state.board
    f = _f_for_k(w["window_f"], K)
    w_win, w_reach, w_dt, w_block = w["window"], w["reachability"], w["double_threat"], w["block"]
    nb = neighbours_for(cfg)
    on1 = on2 = 0
    for v in board:
        if v == P1:
            on1 += 1
        elif v == P2:
            on2 += 1

    win1 = win2 = blk1 = blk2 = 0.0
    gaps1: set[int] = set()
    gaps2: set[int] = set()
    km1 = K - 1
    drop = f[km1] - f[km1 - 1]   # what an unreachable K-1 window loses
    need_threats = w_reach or w_dt
    for shape in patterns_for(cfg).shapes:
        m = o = 0
        for c in shape:
            v = board[c]
            if v == P1:
                m += 1
            elif v == P2:
                o += 1
        if o == 0:
            if m:
                win1 += f[m]
                if m == km1 and need_threats:
                    gap = next(c for c in shape if board[c] == EMPTY)
                    if _reachable(state, P1, gap, shape, on1, nb):
                        gaps1.add(gap)
                    else:
                        win1 -= w_reach * drop
        elif m == 0:
            win2 += f[o]
            if o == km1 and need_threats:
                gap = next(c for c in shape if board[c] == EMPTY)
                if _reachable(state, P2, gap, shape, on2, nb):
                    gaps2.add(gap)
                else:
                    win2 -= w_reach * drop
        else:
            blk1 += f[o]
            blk2 += f[m]

    e = w_win * (win1 - win2) + w_block * (blk1 - blk2)
    if w_dt:
        e += w_dt * (max(0, len(gaps1) - 1) - max(0, len(gaps2) - 1))
    if w["mobility"] and state.phase is Phase.MOVEMENT:
        empties = cfg.cells - on1 - on2
        e += w["mobility"] * (_mobility(state, P1, nb, empties)
                              - _mobility(state, P2, nb, empties))
    e += w["reserve"] * (state.reserves[P1] - state.reserves[P2])
    e += w["score"] * (state.scores[P1] - state.scores[P2])
    return e if player == P1 else -e


def evaluate_cells(state: GameState, player: int,
                   weights: dict | None = None) -> dict[int, float]:
    """Per-empty-cell value for the UI heatmap overlay (#22).

    For each empty cell: what `player` gains in live windows by taking it, plus
    what the opponent would have gained there (the cell's blocking value).
    """
    w = _resolve(weights)
    cfg = state.config
    board = state.board
    f = _f_for_k(w["window_f"], cfg.K)
    pats = patterns_for(cfg)
    out: dict[int, float] = {}
    for cell, v in enumerate(board):
        if v != EMPTY:
            continue
        total = 0.0
        for si in pats.by_cell[cell]:
            m = o = 0
            for c in pats.shapes[si]:
                x = board[c]
                if x == player:
                    m += 1
                elif x != EMPTY:
                    o += 1
            if o == 0:
                total += f[min(m + 1, cfg.K)] - f[m]
            if m == 0:
                total += w["block"] * (f[min(o + 1, cfg.K)] - f[o])
        out[cell] = total
    return out
