"""#11: the match runner. These tests guard the four ways a match can produce
numbers that look fine and mean nothing."""
import csv
import os

import pytest

from v2.core.config import SMALL, GameConfig, Opening
from v2.experiments.arena import (CSV_FIELDS, MIN_GAMES, run_match, summarise)

KW = dict(config=SMALL, depth=1, workers=2, opening_plies=2,
          config_name="small", quiet=True)


def test_colours_are_exactly_swapped():
    rows = run_match("greedy", "random", n_games=16, seed=1, **KW)
    assert sum(int(r["a_was_p1"]) for r in rows) == 8


def test_colour_swap_actually_balances_a_one_sided_match():
    """greedy beats random ~always. If the swap is right, P1 still wins about
    half the games - that is the only cheap end-to-end check that sides are
    balanced rather than merely alternating in the job list."""
    rows = run_match("greedy", "random", n_games=64, seed=2, **KW)
    s = summarise(rows, "greedy")
    assert s["win_rate"] > 0.9
    assert 0.3 < s["p1_win_rate"] < 0.7


def test_same_seed_reproduces_exactly():
    a = run_match("greedy", "random", n_games=8, seed=7, **KW)
    b = run_match("greedy", "random", n_games=8, seed=7, **KW)
    key = lambda rs: sorted((r["game_idx"], r["winner"], r["plies"]) for r in rs)
    assert key(a) == key(b)


def test_different_seeds_give_different_games():
    a = run_match("greedy", "greedy", n_games=16, seed=1, **KW)
    b = run_match("greedy", "greedy", n_games=16, seed=2, **KW)
    assert [r["winner"] for r in a] != [r["winner"] for r in b]


def test_random_openings_make_deterministic_agents_diverge():
    """Without random opening plies, two seeded-identical deterministic agents
    play one game n times."""
    rows = run_match("minimax:1", "minimax:1", n_games=16, seed=3,
                     config=SMALL, depth=1, workers=2, opening_plies=3,
                     config_name="small", quiet=True)
    assert len({r["plies"] for r in rows}) > 1


def test_odd_game_count_is_refused():
    with pytest.raises(ValueError, match="even"):
        run_match("random", "random", n_games=9, **KW)


def test_csv_schema_and_append(tmp_path):
    out = tmp_path / "m.csv"
    run_match("random", "random", n_games=4, seed=1, out_csv=str(out), **KW)
    run_match("random", "greedy", n_games=4, seed=2, out_csv=str(out), **KW)
    with open(out) as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 8, "second match must append, not overwrite"
    assert tuple(rows[0]) == CSV_FIELDS
    assert sum(1 for line in open(out) if line.startswith("game_idx")) == 1
    for r in rows:
        assert r["winner"] in ("0", "1", "2")
        assert int(r["plies"]) > 0
        assert r["terminal_reason"] in ("points", "cap")


def test_per_side_stats_are_attributed_correctly():
    """greedy expands nodes, random expands none, so the node columns must
    follow whichever side greedy actually played."""
    rows = run_match("greedy", "random", n_games=8, seed=4, **KW)
    for r in rows:
        g, o = ("p1", "p2") if int(r["a_was_p1"]) else ("p2", "p1")
        assert float(r[f"mean_nodes_{g}"]) > 0
        assert float(r[f"mean_nodes_{o}"]) == 0


def test_pie_opening_with_swap_does_not_crash():
    """SWAP is recorded as a move but apply() rejects it, so the per-side
    attribution replay has to skip it the way referee.replay() does."""
    cfg = GameConfig(N=6, K=4, P=8, S=2, M=30, opening=Opening.PIE)
    rows = run_match("greedy", "random", n_games=8, seed=5, config=cfg,
                     depth=1, workers=2, opening_plies=0,
                     config_name="pie", quiet=True)
    assert len(rows) == 8


def test_summarise_counts_draws_as_half():
    rows = [{"a_was_p1": 1, "winner": "1"}, {"a_was_p1": 1, "winner": "0"},
            {"a_was_p1": 0, "winner": "1"}, {"a_was_p1": 0, "winner": "2"}]
    s = summarise(rows, "x")
    assert s["wins"] == 2 and s["draws"] == 1 and s["score"] == 2.5


def test_min_games_is_the_documented_floor():
    assert MIN_GAMES == 384
