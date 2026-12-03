"""Alpha-beta with iterative deepening, a transposition table and move
ordering. The main agent.

Every feature is an independently switchable flag because Table B (#13) turns
them on one at a time and reports what each one bought. Build them in the order
of the flags below.

Features 5 and 6 (candidate filter, beam) are NOT sound - they can miss the
best move. That is a deliberate trade of exactness for depth, and Table B
reports the price. Keep them off in the correctness tests against #8.
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass

from v2.agents.base import Budget
from v2.agents.evaluate import WIN, _f_for_k, _resolve, evaluate
from v2.core.config import GameConfig
from v2.core.lines import patterns_for
from v2.core.moves import Move, MoveKind, apply, legal_moves, undo
from v2.core.state import EMPTY, GameState

EXACT, LOWER, UPPER = 0, 1, 2
INF = float("inf")
MAX_DEPTH = 64          # cap for time-only budgets
TT_MAX = 1 << 20        # entries; oldest evicted first
SCOUT_EPS = 1e-6        # null-window width; any positive width is exact


@dataclass
class TTEntry:
    depth: int
    flag: int       # EXACT / LOWER / UPPER
    value: float
    best: Move | None


class _Timeout(Exception):
    pass


_NEAR: dict[tuple[GameConfig, int], tuple[frozenset, ...]] = {}


def _near(config: GameConfig, radius: int) -> tuple[frozenset, ...]:
    """`near[cell]` = cells within `radius` king moves of `cell`."""
    key = (config, radius)
    out = _NEAR.get(key)
    if out is None:
        N = config.N
        out = _NEAR[key] = tuple(
            frozenset(rr * N + cc
                      for rr in range(max(0, r - radius), min(N, r + radius + 1))
                      for cc in range(max(0, c - radius), min(N, c + radius + 1)))
            for r, c in (divmod(i, N) for i in range(N * N)))
    return out


class AlphaBetaAgent:
    def __init__(self, depth: int = 3, weights: dict | None = None, seed: int = 0,
                 ordering: bool = True, tt: bool = True, iterative: bool = True,
                 candidate_filter: bool = True, beam: int | None = 20,
                 candidate_radius: int = 2) -> None:
        self.depth = depth
        self.weights = weights
        self.ordering = ordering
        self.tt_enabled = tt
        self.iterative = iterative
        self.candidate_filter = candidate_filter
        self.beam = beam
        self.candidate_radius = candidate_radius
        self.name = f"alphabeta:{depth}"
        self.table: dict[int, TTEntry] = {}
        self.nodes = 0
        self.rng = random.Random(seed)
        self.tt_hits = 0
        self.tt_probes = 0
        self.killers: dict[int, list[Move]] = {}
        self._w = _resolve(weights)
        self._root_depth = 0
        self._deadline: float | None = None
        self._node_limit: int | None = None
        self._stats: dict = {}

    # ---- top level --------------------------------------------------------

    def choose(self, state: GameState, budget: Budget) -> Move:
        """Iterative deepening to the budget, returning the best move from the
        last *completed* depth."""
        t0 = time.perf_counter()
        self.nodes = self.tt_hits = self.tt_probes = 0
        self.killers = {}
        self._deadline = t0 + budget.time_s if budget.time_s else None
        self._node_limit = budget.nodes
        if budget.depth is not None:
            max_d = budget.depth
        elif budget.time_s or budget.nodes:
            max_d = MAX_DEPTH
        else:
            max_d = self.depth

        moves = legal_moves(state)
        self.rng.shuffle(moves)  # random tie-break: the sorts below are stable
        if self.candidate_filter:
            moves = self.candidates(state, moves)
        if self.ordering:
            moves = self.order_moves(state, moves, None, max_d)
        best, reached, per_depth = moves[0], 0, []
        if len(moves) > 1:
            depths = range(1, max_d + 1) if self.iterative else (max_d,)
            for d in depths:
                n0, h0, p0, td = self.nodes, self.tt_hits, self.tt_probes, time.perf_counter()
                try:
                    value, move, moves = self._root(state, d, moves)
                except _Timeout:
                    break
                best, reached = move, d
                probes = self.tt_probes - p0
                per_depth.append({
                    "depth": d, "nodes": self.nodes - n0,
                    "time_s": time.perf_counter() - td, "value": value,
                    "tt_hit_rate": (self.tt_hits - h0) / probes if probes else 0.0})
                if abs(value) >= WIN:
                    break  # forced result found; deeper search cannot change it
        probes = self.tt_probes
        self._stats = {
            "nodes": self.nodes, "time_s": time.perf_counter() - t0,
            "depth_reached": reached, "tt_hits": self.tt_hits,
            "tt_size": len(self.table),
            "tt_hit_rate": self.tt_hits / probes if probes else 0.0,
            "per_depth": per_depth}
        return best

    def _root(self, state: GameState, depth: int,
              moves: list[Move]) -> tuple[float, Move, list[Move]]:
        """Full-window search of the root. Returns the value, the best move and
        the moves re-sorted by this iteration's scores for the next one."""
        self._root_depth = depth
        player = state.to_move
        alpha, scored = -INF, []
        best_v, best_m = -INF, moves[0]
        for m in moves:
            v = self._child(state, m, depth - 1, alpha, INF, player, best_m is not m)
            scored.append((v, m))
            if v > best_v:
                best_v, best_m = v, m
            if v > alpha:
                alpha = v
        if self.tt_enabled:
            self._store(state.zobrist_key, depth, EXACT, best_v, best_m)
        scored.sort(key=lambda vm: -vm[0])
        return best_v, best_m, [m for _, m in scored]

    # ---- search -----------------------------------------------------------

    def _leaf(self, state: GameState, player: int, depth: int) -> float:
        if state.winner is not None and state.winner != 0:
            # prefer quicker wins and slower losses
            return WIN + depth if state.winner == player else -WIN - depth
        return evaluate(state, player, self._w)

    def search(self, state: GameState, depth: int, alpha: float, beta: float,
               player: int) -> float:
        """Fail-soft negamax with alpha-beta. `player` is `state.to_move`.

        Phase 1 can give the same player two plies in a row (1-2-2), so the
        sign flips only when the mover actually changes.
        """
        self.nodes += 1
        if not self.nodes & 63:
            self._check_budget()
        if depth <= 0 or state.winner is not None:
            return self._leaf(state, player, depth)

        alpha0, tt_move = alpha, None
        key = state.zobrist_key
        if self.tt_enabled:
            self.tt_probes += 1
            e = self.table.get(key)
            if e is not None:
                tt_move = e.best
                if e.depth >= depth:
                    self.tt_hits += 1
                    if e.flag == EXACT:
                        return e.value
                    if e.flag == LOWER:
                        alpha = max(alpha, e.value)
                    else:
                        beta = min(beta, e.value)
                    if alpha >= beta:
                        return e.value

        moves = legal_moves(state)
        if self.candidate_filter:
            moves = self.candidates(state, moves)
        beam = self.beam if self.beam and self._root_depth - depth >= 2 else None
        if self.ordering:
            moves = self.order_moves(state, moves, tt_move, depth, beam)
        elif beam:
            moves = moves[:beam]

        best_v, best_m = -INF, None
        for i, m in enumerate(moves):
            v = self._child(state, m, depth - 1, alpha, beta, player, i > 0)
            if v > best_v:
                best_v, best_m = v, m
                if v > alpha:
                    alpha = v
                    if alpha >= beta:
                        if self.ordering:
                            k = self.killers.setdefault(depth, [])
                            if m not in k:
                                k.insert(0, m)
                                del k[2:]
                        break

        if self.tt_enabled:
            flag = UPPER if best_v <= alpha0 else LOWER if best_v >= beta else EXACT
            self._store(key, depth, flag, best_v, best_m)
        return best_v

    def _child(self, state: GameState, m: Move, depth: int, alpha: float,
                beta: float, player: int, scout: bool) -> float:
        """Value of `m` for `player`. With `scout`, first try a null window
        (principal variation search) and re-search only if `m` beats alpha.
        Exact either way; it only saves nodes when ordering is good."""
        rec = apply(state, m)
        try:
            same = state.to_move == player
            if scout and alpha > -INF:
                hi = alpha + SCOUT_EPS
                v = (self.search(state, depth, alpha, hi, player) if same
                     else -self.search(state, depth, -hi, -alpha, state.to_move))
                if v <= alpha or v >= beta:
                    return v
            return (self.search(state, depth, alpha, beta, player) if same
                    else -self.search(state, depth, -beta, -alpha, state.to_move))
        finally:
            undo(state, rec)

    def _store(self, key: int, depth: int, flag: int, value: float,
               best: Move | None) -> None:
        t = self.table
        old = t.pop(key, None)
        if old is not None and old.depth > depth and flag != EXACT:
            t[key] = old
            return
        t[key] = TTEntry(depth, flag, value, best)
        if len(t) > TT_MAX:
            del t[next(iter(t))]

    def _check_budget(self) -> None:
        if self._deadline is not None and time.perf_counter() >= self._deadline:
            raise _Timeout
        if self._node_limit is not None and self.nodes >= self._node_limit:
            raise _Timeout

    # ---- move ordering and pruning ----------------------------------------

    def order_moves(self, state: GameState, moves: list[Move],
                    tt_move: Move | None, depth: int,
                    limit: int | None = None) -> list[Move]:
        """TT move, then immediate scoring moves, then blocks, then killers,
        then shallow-eval order. Worth more than everything else here
        combined: it takes the cost from about b^d to about b^(d/2).

        The shallow eval is per cell, from window counts taken once per node:
        what the mover gains by occupying the cell plus what it denies the
        opponent. A MOVE also pays for what it gives up at its source. With
        `limit`, only the best `limit` moves are returned (used by the beam).
        """
        if len(moves) <= 1:
            return moves
        cfg = state.config
        K, board, me = cfg.K, state.board, state.to_move
        pats = patterns_for(cfg)
        shapes = pats.shapes
        f = _f_for_k(self._w["window_f"], K)
        counts = []
        for shape in shapes:
            m = o = 0
            for c in shape:
                v = board[c]
                if v == me:
                    m += 1
                elif v != EMPTY:
                    o += 1
            counts.append((m, o))

        # index -1 (frm/to of moves that have none) lands on the extra slot
        n = cfg.cells
        val = [0.0] * (n + 1)
        src = [0.0] * (n + 1)
        val[n] = -1e12          # PASS sorts last
        wins: list[int] = []
        for cell in range(n):
            v = board[cell]
            if v == EMPTY:
                x, win, block = 0.0, False, False
                for si in pats.by_cell[cell]:
                    m, o = counts[si]
                    if o == 0:
                        x += f[min(m + 1, K)]
                        win = win or m == K - 1
                    if m == 0:
                        x += 0.5 * f[min(o + 1, K)]
                        block = block or o == K - 1
                if win:
                    x += 1e8
                    wins.append(cell)
                if block:
                    x += 1e7
                val[cell] = x
            elif v == me:
                src[cell] = sum(f[counts[si][0]] for si in pats.by_cell[cell]
                                if counts[si][1] == 0)

        scores = [val[mv.to] - src[mv.frm] for mv in moves]
        special: dict[int, float] = {}
        for k in self.killers.get(depth, ()):
            special[k.to] = 1e6
        if tt_move is not None:
            special[tt_move.to] = 1e10
        if special or wins:
            win_set = set(wins)
            for i, mv in enumerate(moves):
                to = mv.to
                if to in win_set and mv.kind is MoveKind.MOVE and not self._completes(state, mv):
                    scores[i] -= 1e8
                bonus = special.get(to)
                if bonus is not None:
                    if bonus == 1e10:
                        if mv == tt_move:
                            scores[i] += bonus
                        elif mv in self.killers.get(depth, ()):
                            scores[i] += 1e6
                    elif mv in self.killers.get(depth, ()):
                        scores[i] += bonus
        top = sorted(range(len(moves)), key=scores.__getitem__, reverse=True)
        if limit is not None:
            top = top[:limit]
        return [moves[i] for i in top]

    @staticmethod
    def _completes(state: GameState, mv: Move) -> bool:
        """A MOVE whose source was part of the window does not complete it."""
        board, me = state.board, state.to_move
        board[mv.frm] = EMPTY
        try:
            pats = patterns_for(state.config)
            return any(all(c == mv.to or board[c] == me for c in pats.shapes[si])
                       for si in pats.by_cell[mv.to])
        finally:
            board[mv.frm] = me

    def candidates(self, state: GameState, moves: list[Move]) -> list[Move]:
        """Restrict destinations to within `candidate_radius` of any piece on
        the board, the way Gomoku engines do. Unsound but cuts branching about
        5x on an open board."""
        near = _near(state.config, self.candidate_radius)
        allowed: set[int] = set()
        for i, v in enumerate(state.board):
            if v != EMPTY:
                allowed |= near[i]
        if not allowed:
            return moves
        out = [m for m in moves if m.to < 0 or m.to in allowed]
        return out or moves

    def stats(self) -> dict:
        """nodes, time_s, depth_reached, tt_hits, tt_size, tt_hit_rate, and
        `per_depth`: nodes, time_s, value and TT hit rate per completed depth."""
        return dict(self._stats) or {"nodes": 0, "time_s": 0.0, "depth_reached": 0,
                                     "tt_hits": 0, "tt_size": len(self.table),
                                     "tt_hit_rate": 0.0, "per_depth": []}
