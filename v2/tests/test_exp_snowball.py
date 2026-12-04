"""#16: Snowball experiment unit tests."""
from pathlib import Path

from v2.core.config import SMALL
from v2.experiments.arena import run_match
from v2.experiments.exp_snowball import (
    compute_snowball,
    main,
    summarise_by_move_type,
)


def test_compute_snowball_ignores_asymmetric_by_default():
    rows = [
        {"move_type": "teleport", "drop_rule": "adjacent", "S": "2",
         "spec_a": "random", "spec_b": "random", "first_scorer": "1", "winner": "1"},
        {"move_type": "teleport", "drop_rule": "adjacent", "S": "2",
         "spec_a": "random", "spec_b": "random", "first_scorer": "2", "winner": "1"},
        {"move_type": "teleport", "drop_rule": "adjacent", "S": "2",
         "spec_a": "alphabeta:2", "spec_b": "random", "first_scorer": "1", "winner": "1"},
    ]
    summary = compute_snowball(rows)
    assert len(summary) == 1
    assert summary[0]["agent"] == "random"
    assert summary[0]["scored_games"] == 2
    assert summary[0]["p_win_given_first"] == 0.5

    with_asym = compute_snowball(rows, include_asymmetric=True)
    assert len(with_asym) == 2


def test_summarise_by_move_type_excludes_s1():
    rows = [
        {"move_type": "teleport", "drop_rule": "adjacent", "S": "1",
         "spec_a": "greedy", "spec_b": "greedy", "first_scorer": "1", "winner": "1"},
        {"move_type": "teleport", "drop_rule": "adjacent", "S": "2",
         "spec_a": "greedy", "spec_b": "greedy", "first_scorer": "1", "winner": "2"},
        {"move_type": "one_step", "drop_rule": "adjacent", "S": "2",
         "spec_a": "greedy", "spec_b": "greedy", "first_scorer": "1", "winner": "1"},
    ]
    by_mt = summarise_by_move_type(rows, min_s=2)
    assert by_mt["teleport"]["scored_games"] == 1
    assert by_mt["teleport"]["p_win_given_first"] == 0.0
    assert by_mt["one_step"]["p_win_given_first"] == 1.0


def test_from_csv_regenerates_outputs(tmp_path: Path):
    raw = tmp_path / "games.csv"
    run_match("random", "random", config=SMALL, n_games=8, seed=7,
              workers=2, opening_plies=2, out_csv=str(raw), quiet=True)
    out_dir = tmp_path / "out"
    rc = main(["--from-csv", str(raw), "--out-dir", str(out_dir)])
    assert rc == 0
    assert (out_dir / "snowball.csv").exists()
    assert (out_dir / "snowball.png").exists()
    assert (out_dir / "snowball.md").exists()
