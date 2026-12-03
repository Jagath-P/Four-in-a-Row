"""#8: plain negamax, and its agreement with alpha-beta."""
import random

import pytest

from v2.agents.alphabeta import AlphaBetaAgent
from v2.agents.base import Budget
from v2.agents.minimax import MinimaxAgent
from v2.core.config import SMALL, GameConfig, MoveType
from v2.core.moves import apply, legal_moves
from v2.core.referee import play_game
from v2.core.state import GameState, Phase

ONE_STEP = GameConfig(N=6, K=4, P=6, S=2, M=30, move_type=MoveType.ONE_STEP)
PLAIN = dict(ordering=False, tt=False, iterative=False,
             candidate_filter=False, beam=None)


def positions(cfg, n, seed, phase=None):
    rng, out = random.Random(seed), []
    while len(out) < n:
        s = GameState.new(cfg)
        while s.winner is None and len(out) < n:
            apply(s, rng.choice(legal_moves(s)))
            if s.winner is None and (phase is None or s.phase is phase) \
                    and rng.random() < 0.2:
                out.append(s.copy())
    return out


def root_value(agent, s, depth):
    agent.choose(s, Budget.of_depth(depth))
    return agent.stats()["per_depth"][-1]["value"]


def test_matches_plain_alphabeta():
    """The whole point of this agent: an independent oracle. If these ever
    disagree, one of the two searches is wrong and Table B is meaningless."""
    cases = ([(p, 2) for p in positions(SMALL, 40, 11, Phase.PLACEMENT)]
             + [(p, 2) for p in positions(ONE_STEP, 40, 12, Phase.MOVEMENT)]
             + [(p, 3) for p in positions(ONE_STEP, 10, 13, Phase.MOVEMENT)])
    for s, d in cases:
        assert root_value(MinimaxAgent(depth=d), s, d) == \
               root_value(AlphaBetaAgent(depth=d, **PLAIN), s, d)


def test_nothing_is_secretly_pruning():
    """Node count must grow like the full tree. If it does not, this agent is
    pruning and cannot serve as the Table B baseline."""
    s = positions(ONE_STEP, 1, 14, Phase.MOVEMENT)[0]
    counts = []
    for d in (1, 2, 3):
        a = MinimaxAgent(depth=d)
        a.choose(s, Budget.of_depth(d))
        counts.append(a.stats()["nodes"])
    assert counts[0] < counts[1] < counts[2]
    # effective branching factor should stay in the same ballpark per ply
    assert counts[2] / counts[1] > 5


def test_alphabeta_searches_far_fewer_nodes_for_the_same_answer():
    s = positions(ONE_STEP, 1, 15, Phase.MOVEMENT)[0]
    mm, ab = MinimaxAgent(depth=3), AlphaBetaAgent(depth=3)
    assert root_value(mm, s, 3) == root_value(ab, s, 3)
    assert mm.stats()["nodes"] >= 5 * ab.stats()["nodes"]


def test_stats_fields():
    a = MinimaxAgent(depth=2)
    a.choose(GameState.new(SMALL), Budget.of_depth(2))
    st = a.stats()
    for k in ("nodes", "time_s", "depth_reached", "per_depth"):
        assert k in st
    assert st["nodes"] > 0 and st["depth_reached"] == 2


def test_beats_greedy_at_depth_two():
    from v2.agents.greedy import GreedyAgent
    n, wins = 24, 0
    for g in range(n):
        mm_p1 = g % 2 == 0
        a = MinimaxAgent(depth=2, seed=g) if mm_p1 else GreedyAgent(seed=g)
        b = GreedyAgent(seed=g) if mm_p1 else MinimaxAgent(depth=2, seed=g)
        r = play_game(a, b, SMALL, seed=g, random_opening_plies=2,
                      budget=Budget.of_depth(2))
        wins += r.winner == (1 if mm_p1 else 2)
    assert wins / n > 0.5, f"minimax:2 won only {wins}/{n} against greedy"
