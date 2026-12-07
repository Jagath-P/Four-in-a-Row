"""UCT: Monte Carlo tree search with eval-biased playouts.

The second search family, and the contrast the report needs. Alpha-beta's
strength is inseparable from `evaluate()`: when it beats Greedy we cannot tell
"our search is good" from "our eval is good". UCT with uniform playouts uses no
eval whatsoever, so the two claims come apart.

The catch is also the finding. Uniform playouts do not work in this game. Phase
2 offers up to `P * empties` moves - about 440 on 8x8 - so random play almost
never completes a line, every playout comes back near-random, and the tree has
nothing to learn from. Biasing the playout towards the best moves by a one-ply
cell score fixes the strength and costs the eval-independence that was the
reason for bringing MCTS in. `exp_mcts.py` (#10) measures both halves.

Three things worth knowing about the implementation:

* No state is ever copied. Selection applies moves on the way down and `undo`s
  them on the way back up, same as the alpha-beta search, because a playout
  that copies the board per ply is most of the cost.
* Values are stored per node from the *parent's* point of view rather than
  negated at every level. The 1-2-2 opening lets a player move twice in a row,
  so "flip the sign each ply" is wrong here; each node knows whose turn it is
  and the playout result is scored against that player directly.
* A move that wins outright is taken outright - the one-ply case of Winands'
  MCTS-Solver, see `_select`. Plain UCT at this branching factor throws such
  moves away, and that is not a tuning problem.
"""
from __future__ import annotations

import heapq
import math
import random
import time

from v2.agents.base import Budget
from v2.agents.evaluate import _f_for_k, _resolve
from v2.core.lines import patterns_for
from v2.core.moves import Move, apply, legal_moves, undo
from v2.core.state import EMPTY, P1, P2, GameState

C_UCT = math.sqrt(2)

#: Safety net only: the turn cap M already makes every playout terminate, so
#: this should fire rarely. `stats()["cap_rate"]` reports how often it did.
PLAYOUT_DEPTH = 64

#: Biased playouts score candidate moves one ply deep. Phase 2 can offer 440 of
#: them and a playout visits dozens of plies, so scoring every move every ply
#: costs more than it buys; above this many, a random subset is scored instead.
PLAYOUT_WIDTH = 64


class _Node:
    """One tree node. `w` is the value sum from the *parent's* perspective.

    `term` is the winner of this node's position if the game is already over
    there, and `None` otherwise - see `_select` for why that is worth storing.
    """
    __slots__ = ("player", "n", "w", "term", "untried", "children")

    def __init__(self, player: int, moves: list[Move],
                 term: int | None = None) -> None:
        self.player = player
        self.n = 0
        self.w = 0.0
        self.term = term
        self.untried = moves
        self.children: list[tuple[Move, _Node]] = []


def _value(winner: int, player: int) -> float:
    """Playout result scored for `player`: 1 win, 0.5 draw, 0 loss."""
    if winner == 0:
        return 0.5
    return 1.0 if winner == player else 0.0


class MCTSAgent:
    def __init__(self, iterations: int = 1000, c: float = C_UCT, seed: int = 0,
                 biased_playouts: bool = True, playout_top_k: int = 5,
                 weights: dict | None = None,
                 playout_depth: int = PLAYOUT_DEPTH,
                 playout_width: int = PLAYOUT_WIDTH) -> None:
        self.iterations = iterations
        self.c = c
        self.biased_playouts = biased_playouts
        self.playout_top_k = playout_top_k
        self.weights = weights
        self.playout_depth = playout_depth
        self.playout_width = playout_width
        # the name carries only what is not the default, so `mcts:500` stays
        # `mcts:500` while a swept variant is still readable in a results CSV
        self.name = (f"mcts:{iterations}"
                     + ("" if biased_playouts else ",uniform")
                     + ("" if c == C_UCT else f",c={c:g}"))
        self.rng = random.Random(seed)
        self._w = _resolve(weights)
        self._stats: dict = {}

    # ---- top level --------------------------------------------------------

    def choose(self, state: GameState, budget: Budget) -> Move:
        """Run UCT to the budget and play the most-visited root child.

        Most visits rather than best mean value ("robust child"): a child with
        one lucky playout can have a mean of 1.0, and preferring it is the
        classic way to throw away a search.

        Any of `budget.iterations`, `budget.time_s` and `budget.nodes` bounds
        the search, whichever runs out first; `budget.depth` is meaningless here
        and ignored, so the arena's `--depth` leaves this agent on its own
        iteration count instead of searching nothing. The node bound is checked
        once per iteration rather than per playout ply, so it overshoots by at
        most one playout - which keeps the equal-nodes comparison against
        alpha-beta honest to well under a percent.
        """
        t0 = time.perf_counter()
        iters = budget.iterations or self.iterations
        deadline = t0 + budget.time_s if budget.time_s else None

        moves = legal_moves(state)
        self.rng.shuffle(moves)          # random tie-break among equals
        root = _Node(state.to_move, moves)
        self._nodes = 1
        self._tree_nodes = 1
        self._playout_plies = 0
        self._playouts = 0
        self._cap_hits = 0

        done = 0
        if len(moves) > 1:
            node_limit = budget.nodes
            while done < iters:
                if deadline is not None and time.perf_counter() >= deadline:
                    break
                if node_limit is not None and self._nodes >= node_limit:
                    break
                self._iterate(state, root)
                done += 1

        if root.children:
            best = max(root.children, key=lambda mc: (
                mc[1].term == root.player, mc[1].n, mc[1].w))[0]
        else:
            best = moves[0]
        self._stats = {
            "nodes": self._nodes,
            "time_s": time.perf_counter() - t0,
            "iterations": done,
            "tree_size": self._tree_nodes,
            "mean_playout_depth": (self._playout_plies / self._playouts
                                   if self._playouts else 0.0),
            "cap_hits": self._cap_hits,
            "cap_rate": self._cap_hits / self._playouts if self._playouts else 0.0,
            "root_visits": root.n,
            "biased_playouts": self.biased_playouts,
            # same shape as the other agents so Table B can read all of them
            "depth_reached": 0,
            "per_depth": [],
        }
        return best

    def _iterate(self, state: GameState, root: _Node) -> None:
        """One selection / expansion / playout / backprop pass."""
        node = root
        path: list[_Node] = []
        recs = []
        try:
            while state.winner is None:
                if node.untried:
                    move = node.untried.pop()
                    recs.append(apply(state, move))
                    child = _Node(state.to_move, self._child_moves(state),
                                  state.winner)
                    node.children.append((move, child))
                    self._tree_nodes += 1
                    path.append(child)
                    node = child
                    break
                if not node.children:
                    break           # nothing to expand and nothing to select
                move, child = self._select(node)
                recs.append(apply(state, move))
                path.append(child)
                node = child

            winner, depth = self._playout(state)
            self._playouts += 1
            self._playout_plies += depth

            # `path[i]`'s value is from its parent's perspective; the parent of
            # path[0] is the root, and of path[i] is path[i-1].
            parent = root
            root.n += 1
            for nd in path:
                nd.n += 1
                nd.w += _value(winner, parent.player)
                parent = nd
        finally:
            for rec in reversed(recs):
                undo(state, rec)

    def _child_moves(self, state: GameState) -> list[Move]:
        if state.winner is not None:
            return []
        moves = legal_moves(state)
        self.rng.shuffle(moves)
        return moves

    def _select(self, node: _Node) -> tuple[Move, _Node]:
        """UCT: argmax over children of `Q + c * sqrt(ln N / n)`.

        With one exception, which `choose` applies at the root as well: a child
        that *is* a win for `node.player` is taken immediately. This is the
        one-ply case of Winands' MCTS-Solver, and without it the agent throws
        away wins it can already see. Phase 2 offers up to `P * empties` moves,
        and at `c = sqrt(2)` the exploration term is around 4 while the entire
        value range is 1, so UCT holds every child at two or three visits for
        the first few thousand iterations - long enough that a proven win
        scored 1.0 three times loses the visit-count argmax to noise. Proving
        it costs one comparison.
        """
        log_n = math.log(node.n) if node.n > 0 else 0.0
        best, best_u = node.children[0], -float("inf")
        c, me = self.c, node.player
        for mc in node.children:
            child = mc[1]
            if child.term == me:
                return mc
            if child.n == 0:
                return mc
            u = child.w / child.n + c * math.sqrt(log_n / child.n)
            if u > best_u:
                best, best_u = mc, u
        return best

    # ---- playout ----------------------------------------------------------

    def _playout(self, state: GameState) -> tuple[int, int]:
        """Play to the end (or the depth cap) and return (winner, plies).

        At the cap the game is scored on points, which is exactly what the turn
        cap itself does, so a capped playout and a capped game agree.
        """
        rng = self.rng
        recs = []
        depth = 0
        limit = self.playout_depth
        biased = self.biased_playouts
        try:
            while state.winner is None and depth < limit:
                moves = legal_moves(state)
                if len(moves) == 1:
                    move = moves[0]
                elif biased:
                    move = self._biased_pick(state, moves, rng)
                else:
                    move = rng.choice(moves)
                recs.append(apply(state, move))
                depth += 1
            if state.winner is not None:
                winner = state.winner
            else:
                self._cap_hits += 1
                s1, s2 = state.scores[P1], state.scores[P2]
                winner = P1 if s1 > s2 else P2 if s2 > s1 else 0
        finally:
            self._nodes += depth
            for rec in reversed(recs):
                undo(state, rec)
        return winner, depth

    def _biased_pick(self, state: GameState, moves: list[Move],
                     rng: random.Random) -> Move:
        """Uniform over the top-k moves by a one-ply cell score.

        The score is the same per-cell quantity the alpha-beta move ordering
        uses - what the mover gains in live windows by taking the destination,
        plus what it denies the opponent, minus what a MOVE gives up at its
        source - computed once per playout ply rather than per move.

        Top-k rather than argmax on purpose: a deterministic playout policy
        makes every playout from a node identical, and then the visit counts
        measure nothing.
        """
        if len(moves) > self.playout_width:
            moves = rng.sample(moves, self.playout_width)
        cfg = state.config
        K, board, me = cfg.K, state.board, state.to_move
        pats = patterns_for(cfg)
        f = _f_for_k(self._w["window_f"], K)
        w_block = self._w["block"]

        counts = []
        for shape in pats.shapes:
            m = o = 0
            for cell in shape:
                v = board[cell]
                if v == me:
                    m += 1
                elif v != EMPTY:
                    o += 1
            counts.append((m, o))

        # index -1 (the frm/to of moves that have none) lands on the extra slot
        n = cfg.cells
        val = [0.0] * (n + 1)
        src = [0.0] * (n + 1)
        val[n] = -1e12                   # PASS sorts last
        for cell in range(n):
            v = board[cell]
            if v == EMPTY:
                x = 0.0
                for si in pats.by_cell[cell]:
                    m, o = counts[si]
                    if o == 0:
                        x += f[min(m + 1, K)]
                    if m == 0:
                        x += w_block * f[min(o + 1, K)]
                val[cell] = x
            elif v == me:
                src[cell] = sum(f[counts[si][0]] for si in pats.by_cell[cell]
                                if counts[si][1] == 0)

        scores = [val[mv.to] - src[mv.frm] for mv in moves]
        k = min(self.playout_top_k, len(moves))
        top = heapq.nlargest(k, range(len(moves)), key=scores.__getitem__)
        return moves[rng.choice(top)]

    def stats(self) -> dict:
        """iterations, tree_size, mean_playout_depth, time_s, plus `nodes`.

        `nodes` counts every `apply()` the move cost - tree descents and playout
        plies together - which is what makes the equal-nodes comparison against
        alpha-beta in #10 an apples-to-apples one.
        """
        return dict(self._stats) or {
            "nodes": 0, "time_s": 0.0, "iterations": 0, "tree_size": 0,
            "mean_playout_depth": 0.0, "cap_hits": 0, "cap_rate": 0.0,
            "root_visits": 0, "biased_playouts": self.biased_playouts,
            "depth_reached": 0, "per_depth": []}
