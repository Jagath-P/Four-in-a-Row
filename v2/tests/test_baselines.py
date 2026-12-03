"""#6: the Agent interface, RandomAgent, GreedyAgent and parse_spec."""
import random

import pytest

from v2.agents.base import Agent, Budget, parse_spec
from v2.agents.greedy import GreedyAgent
from v2.agents.random_agent import RandomAgent
from v2.core.config import PRESETS, SMALL
from v2.core.moves import apply, legal_moves
from v2.core.referee import play_game
from v2.core.state import GameState

D1 = Budget.of_depth(1)


@pytest.mark.parametrize("cls", [RandomAgent, GreedyAgent])
def test_satisfies_the_protocol(cls):
    a = cls()
    assert isinstance(a, Agent)
    assert isinstance(a.name, str) and a.name
    for key in ("nodes", "time_s", "depth_reached"):
        assert key in a.stats()


@pytest.mark.parametrize("cls", [RandomAgent, GreedyAgent])
def test_plays_a_full_game_under_every_preset(cls, any_preset):
    r = play_game(cls(seed=1), cls(seed=2), any_preset, seed=3, budget=D1)
    assert r.winner in (0, 1, 2)
    assert r.plies > 0 and len(r.moves) == r.plies


@pytest.mark.parametrize("cls", [RandomAgent, GreedyAgent])
def test_only_ever_returns_legal_moves(cls):
    # play_game raises on an illegal move, so reaching the end is the assertion
    for seed in range(12):
        play_game(cls(seed=seed), RandomAgent(seed=seed + 100), SMALL,
                  seed=seed, random_opening_plies=2, budget=D1)


@pytest.mark.parametrize("cls", [RandomAgent, GreedyAgent])
def test_same_seed_same_game(cls):
    a = play_game(cls(seed=5), RandomAgent(seed=6), SMALL, seed=7, budget=D1)
    b = play_game(cls(seed=5), RandomAgent(seed=6), SMALL, seed=7, budget=D1)
    assert a.moves == b.moves and a.winner == b.winner


def test_different_seeds_diverge():
    """Random tie-breaking must actually vary the game, otherwise a 384-game
    match is one game reported 384 times."""
    games = {tuple(tuple(m.items()) for m in
                   play_game(GreedyAgent(seed=s), GreedyAgent(seed=s + 50), SMALL,
                             seed=s, random_opening_plies=2, budget=D1).moves)
             for s in range(8)}
    assert len(games) > 1


def test_greedy_beats_random():
    """The acceptance bar for #6: >=90% over enough games to mean it.
    If this fails the eval (#7) is wrong, not this."""
    n, wins = 60, 0
    for g in range(n):
        greedy_is_p1 = g % 2 == 0          # swap colours
        a = GreedyAgent(seed=g) if greedy_is_p1 else RandomAgent(seed=g)
        b = RandomAgent(seed=g) if greedy_is_p1 else GreedyAgent(seed=g)
        r = play_game(a, b, SMALL, seed=g, random_opening_plies=2, budget=D1)
        wins += r.winner == (1 if greedy_is_p1 else 2)
    assert wins / n >= 0.90, f"greedy won only {wins}/{n}"


def test_random_agent_is_uniform_ish():
    s = GameState.new(SMALL)
    a = RandomAgent(seed=0)
    seen = {a.choose(s, D1) for _ in range(200)}
    assert len(seen) > 5


def test_greedy_takes_an_immediate_win():
    from v2.tests.conftest import state_from_str
    s = state_from_str("""
        X X X . . .
        . . . . . .
        . . . . . .
        . . O O O .
        . . . . . .
        X . . . . .""", S=1)
    assert GreedyAgent(seed=0).choose(s, D1).to == 3


@pytest.mark.parametrize("spec,name", [
    ("random", "random"), ("greedy", "greedy"),
    ("minimax:3", "minimax:3"), ("alphabeta:4", "alphabeta:4"),
    ("mcts:500", "mcts:500"),
])
def test_parse_spec_names(spec, name):
    assert parse_spec(spec, seed=1).name == name


def test_parse_spec_alphabeta_flags():
    a = parse_spec("alphabeta:3,no-tt,no-ordering,beam=40,radius=3")
    assert a.tt_enabled is False and a.ordering is False
    assert a.beam == 40 and a.candidate_radius == 3
    p = parse_spec("alphabeta:3,plain")
    assert not any((p.ordering, p.tt_enabled, p.iterative, p.candidate_filter))
    assert p.beam is None


@pytest.mark.parametrize("spec", ["nonsense", "alphabeta:3,no-such-flag",
                                  "minimax:abc", "mcts:10,bogus"])
def test_parse_spec_rejects_junk(spec):
    with pytest.raises(ValueError):
        parse_spec(spec)


def test_parse_spec_threads_the_seed():
    assert (parse_spec("random", seed=1).choose(GameState.new(SMALL), D1)
            is not None)
    g1 = [parse_spec("random", seed=1).choose(GameState.new(SMALL), D1)
          for _ in range(1)]
    g2 = [parse_spec("random", seed=1).choose(GameState.new(SMALL), D1)
          for _ in range(1)]
    assert g1 == g2
