"""#10: UCT, its budgets, and the uniform-vs-biased playout contrast."""
import time

import pytest

from v2.agents.base import Budget, parse_spec
from v2.agents.mcts import MCTSAgent
from v2.core.config import SMALL, GameConfig, MoveType
from v2.core.moves import apply, legal_moves
from v2.core.referee import play_game
from v2.core.state import GameState, Phase
from v2.tests.conftest import state_from_str
from v2.tests.test_minimax import positions

ONE_STEP = GameConfig(N=6, K=4, P=6, S=2, M=30, move_type=MoveType.ONE_STEP)


@pytest.mark.parametrize("phase", [Phase.PLACEMENT, Phase.MOVEMENT])
def test_returns_a_legal_move(phase):
    for s in positions(SMALL, 4, 21, phase):
        move = MCTSAgent(iterations=60, seed=3).choose(s, Budget())
        assert move in legal_moves(s)


@pytest.mark.parametrize("biased", [True, False])
def test_choose_leaves_the_state_exactly_as_it_found_it(biased):
    """The search applies and undoes thousands of moves per call. If undo is
    imperfect the agent silently corrupts the game it is playing, so this is
    the single most important test in the file."""
    for s in positions(ONE_STEP, 3, 22, Phase.MOVEMENT):
        before = (s.board[:], s.to_move, s.phase, s.reserves[:], s.scores[:],
                  s.turns_used[:], s.placements_made, s.zobrist_key, s.winner)
        MCTSAgent(iterations=80, seed=4, biased_playouts=biased).choose(s, Budget())
        after = (s.board[:], s.to_move, s.phase, s.reserves[:], s.scores[:],
                 s.turns_used[:], s.placements_made, s.zobrist_key, s.winner)
        assert before == after


def test_takes_an_immediate_win():
    s = state_from_str("""
        X X X . . .
        . . . . . .
        . . . . . .
        . . O O O .
        . . . . . .
        X . . . . .""", S=1)
    assert MCTSAgent(iterations=300, seed=5).choose(s, Budget()).to == 3


def test_seeded_runs_are_reproducible():
    s = GameState.new(SMALL)
    a = MCTSAgent(iterations=120, seed=7).choose(s, Budget())
    b = MCTSAgent(iterations=120, seed=7).choose(s, Budget())
    assert a == b


def test_iterations_come_from_the_budget_when_it_sets_them():
    s = GameState.new(SMALL)
    a = MCTSAgent(iterations=10_000, seed=8)
    a.choose(s, Budget(iterations=150))
    assert a.stats()["iterations"] == 150


def test_a_time_budget_cuts_the_search_short():
    s = GameState.new(SMALL)
    a = MCTSAgent(iterations=1_000_000, seed=9)
    t0 = time.perf_counter()
    a.choose(s, Budget.of_time(0.4))
    elapsed = time.perf_counter() - t0
    assert 0.3 < elapsed < 2.0
    assert 0 < a.stats()["iterations"] < 1_000_000


def test_a_depth_budget_is_ignored_rather_than_obeyed():
    """The arena passes `--depth` to both sides. MCTS has no depth to set, so
    it must fall back to its own iteration count instead of searching nothing."""
    a = MCTSAgent(iterations=100, seed=10)
    a.choose(GameState.new(SMALL), Budget.of_depth(3))
    assert a.stats()["iterations"] == 100


def test_stats_fields():
    a = MCTSAgent(iterations=200, seed=11)
    a.choose(GameState.new(SMALL), Budget())
    st = a.stats()
    for k in ("iterations", "tree_size", "mean_playout_depth", "time_s",
              "nodes", "cap_hits", "cap_rate", "root_visits"):
        assert k in st, k
    assert st["iterations"] == 200
    assert st["tree_size"] > 1
    assert st["mean_playout_depth"] > 0
    assert st["nodes"] > st["tree_size"]


def test_the_tree_grows_with_the_iteration_count():
    s = GameState.new(SMALL)
    sizes = []
    for n in (50, 200, 800):
        a = MCTSAgent(iterations=n, seed=12)
        a.choose(s, Budget())
        sizes.append(a.stats()["tree_size"])
    assert sizes[0] < sizes[1] < sizes[2]


def test_biased_playouts_are_far_shorter_than_uniform_ones():
    """The mechanism behind the uniform-playout failure: random play almost
    never completes a line, so a uniform playout runs until the turn cap and
    comes back near-random. Biased play actually scores."""
    s = GameState.new(SMALL)
    depths = {}
    for biased in (True, False):
        a = MCTSAgent(iterations=150, seed=13, biased_playouts=biased)
        a.choose(s, Budget())
        depths[biased] = a.stats()["mean_playout_depth"]
    assert depths[True] * 2 < depths[False]


def test_the_uniform_variant_names_itself_apart():
    """Both variants land in the same arena CSV; identical names would make the
    uniform-vs-biased match unreadable afterwards."""
    assert parse_spec("mcts:500").name == "mcts:500"
    assert parse_spec("mcts:500,uniform").name == "mcts:500,uniform"
    assert parse_spec("mcts:500,uniform").biased_playouts is False


def test_beats_random():
    """#10's first acceptance criterion, at a cheap iteration count. The
    384-game version at 1000 iterations lives in exp_mcts.py."""
    n, wins = 16, 0
    for g in range(n):
        mcts_p1 = g % 2 == 0
        m = MCTSAgent(iterations=200, seed=g)
        r = parse_spec("random", seed=g + 100)
        a, b = (m, r) if mcts_p1 else (r, m)
        rec = play_game(a, b, SMALL, seed=g, random_opening_plies=2)
        wins += rec.winner == (1 if mcts_p1 else 2)
    assert wins / n >= 0.75, f"mcts:200 won only {wins}/{n} against random"
