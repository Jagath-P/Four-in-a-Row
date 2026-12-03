"""Alpha-beta tests for #9. The oracle is a plain negamax written here, until
the #8 fixture exists."""
import os
import random
import time

import pytest

from v2.agents.alphabeta import AlphaBetaAgent
from v2.agents.base import Budget
from v2.agents.evaluate import WIN, evaluate
from v2.core.config import QUICK, STANDARD, GameConfig, MoveType
from v2.core.moves import apply, legal_moves, undo
from v2.core.state import GameState, Phase

ONE_STEP = GameConfig(N=6, K=4, P=6, S=2, M=30, move_type=MoveType.ONE_STEP)
PLAIN = dict(ordering=False, tt=False, iterative=False, candidate_filter=False, beam=None)


class Ref:
    """Plain negamax: no pruning, no table, no ordering."""

    def __init__(self):
        self.nodes = 0

    def __call__(self, s: GameState, depth: int, player: int) -> float:
        self.nodes += 1
        if s.winner is not None and s.winner != 0:
            return WIN + depth if s.winner == player else -WIN - depth
        if depth == 0 or s.winner is not None:
            return evaluate(s, player)
        best = -float("inf")
        for m in legal_moves(s):
            rec = apply(s, m)
            nxt = s.to_move
            v = self(s, depth - 1, player) if nxt == player else -self(s, depth - 1, nxt)
            undo(s, rec)
            best = max(best, v)
        return best


def positions(cfg: GameConfig, n: int, seed: int, phase: Phase | None = None) -> list[GameState]:
    rng, out = random.Random(seed), []
    while len(out) < n:
        s = GameState.new(cfg)
        while s.winner is None and len(out) < n:
            apply(s, rng.choice(legal_moves(s)))
            if s.winner is None and (phase is None or s.phase is phase) and rng.random() < 0.2:
                out.append(s.copy())
    return out


def root_value(agent: AlphaBetaAgent, s: GameState, depth: int) -> float:
    agent.choose(s, Budget.of_depth(depth))
    return agent.stats()["per_depth"][-1]["value"]


def test_plain_alphabeta_matches_negamax():
    cases = ([(p, 2) for p in positions(QUICK, 50, 1, Phase.PLACEMENT)]
             + [(p, 2) for p in positions(ONE_STEP, 40, 2, Phase.MOVEMENT)]
             + [(p, 3) for p in positions(ONE_STEP, 10, 3, Phase.MOVEMENT)])
    for s, d in cases:
        assert root_value(AlphaBetaAgent(**PLAIN), s, d) == Ref()(s, d, s.to_move)


def test_ordering_and_tt_same_value_far_fewer_nodes():
    ref_nodes = ab_nodes = 0
    for s in positions(ONE_STEP, 10, 4, Phase.MOVEMENT):
        ref = Ref()
        want = ref(s, 3, s.to_move)
        a = AlphaBetaAgent(ordering=True, tt=True, iterative=True,
                           candidate_filter=False, beam=None)
        move = a.choose(s, Budget.of_depth(3))
        assert a.stats()["per_depth"][-1]["value"] == want
        # the chosen move really achieves that value
        rec = apply(s, move)
        got = Ref()(s, 2, s.to_move)
        got = got if s.to_move == rec.player else -got
        undo(s, rec)
        assert got == want
        ref_nodes += ref.nodes
        ab_nodes += a.stats()["nodes"]
    assert ref_nodes >= 5 * ab_nodes, (ref_nodes, ab_nodes)


def test_respects_time_budget():
    s = positions(STANDARD, 1, 5, Phase.MOVEMENT)[0]
    a = AlphaBetaAgent(depth=99)
    t = time.perf_counter()
    a.choose(s, Budget.of_time(0.5))
    assert time.perf_counter() - t <= 0.55
    assert a.stats()["depth_reached"] >= 1


def test_stats_fields():
    s = positions(QUICK, 1, 6, Phase.MOVEMENT)[0]
    a = AlphaBetaAgent(depth=3)
    a.choose(s, Budget.of_depth(3))
    st = a.stats()
    for k in ("nodes", "time_s", "depth_reached", "tt_hits", "tt_size", "tt_hit_rate"):
        assert k in st
    assert st["depth_reached"] == 3 and [d["depth"] for d in st["per_depth"]] == [1, 2, 3]


def test_takes_a_winning_move():
    from v2.tests.conftest import state_from_str
    s = state_from_str("""
        X X X . . .
        . . . . . .
        . . . . . .
        . . O O O .
        . . . . . .
        X . . . . .""", S=1)
    m = AlphaBetaAgent(depth=2).choose(s, Budget.of_depth(2))
    assert m.to == 3


def test_faster_than_plain_minimax_at_equal_depth():
    s = positions(QUICK, 1, 7, Phase.MOVEMENT)[0]
    t = time.perf_counter()
    Ref()(s, 2, s.to_move)
    plain = time.perf_counter() - t
    t = time.perf_counter()
    AlphaBetaAgent().choose(s, Budget.of_depth(2))
    assert time.perf_counter() - t < plain / 3


def test_beats_random():
    rng = random.Random(0)
    wins = 0
    for g in range(10):
        me = 1 + g % 2
        a = AlphaBetaAgent(depth=2, seed=g)
        s = GameState.new(QUICK)
        while s.winner is None:
            m = a.choose(s, Budget.of_depth(2)) if s.to_move == me else rng.choice(legal_moves(s))
            apply(s, m)
        wins += s.winner == me
    assert wins >= 9


@pytest.mark.skipif(os.environ.get("CI") == "true", reason="timing benchmark; run locally")
def test_depth_four_within_five_seconds_on_8x8():
    s = positions(STANDARD, 1, 0, Phase.MOVEMENT)[0]
    a = AlphaBetaAgent(depth=4)
    t = time.perf_counter()
    a.choose(s, Budget.of_depth(4))
    assert a.stats()["depth_reached"] == 4 and time.perf_counter() - t < 5
