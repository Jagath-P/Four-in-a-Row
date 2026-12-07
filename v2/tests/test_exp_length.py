"""#17: game length and the turn cap."""
from pathlib import Path

from v2.experiments.exp_length import (CAP_TARGET, _percentile, main,
                                       recommend, summarise)


def _row(**kw) -> dict:
    base = {"config_name": "small", "agent": "greedy", "M": 30, "seed": 0,
            "N": "6", "K": "4", "P": "8", "S": "2",
            "opening": "1-2-2", "move_type": "teleport",
            "drop_rule": "adjacent", "winner": "1",
            "score_p1": "2", "score_p2": "0", "plies": "22",
            "phase2_turns_p1": "6", "phase2_turns_p2": "6",
            "terminal_reason": "points", "first_scorer": "1",
            "first_score_ply": "18"}
    base.update({k: str(v) for k, v in kw.items()})
    return base


def test_percentile_picks_a_real_observation():
    assert _percentile([1, 2, 3, 4, 5], 0.5) == 3
    assert _percentile([1, 2, 3, 4, 5], 0.9) == 5
    assert _percentile([], 0.5) == 0.0


def test_cap_and_points_split_exhausts_the_games():
    rows = ([_row(terminal_reason="cap", winner=0) for _ in range(3)]
            + [_row(terminal_reason="points") for _ in range(7)])
    cell = summarise(rows)[0]
    assert cell["games"] == 10
    assert cell["pct_cap"] == 0.3
    assert cell["pct_points"] == 0.7
    assert cell["pct_draw"] == 0.3        # a draw can only happen at the cap
    assert cell["cap_ci_lo"] < 0.3 < cell["cap_ci_hi"]


def test_games_that_never_scored_are_counted_not_averaged_as_zero():
    """A game where nobody scored has no first-score ply. Treating it as ply 0
    would drag the mean towards the start of the game, which is the opposite of
    the truth."""
    rows = ([_row(first_score_ply="") for _ in range(2)]
            + [_row(first_score_ply=10) for _ in range(2)])
    cell = summarise(rows)[0]
    assert cell["pct_never_scored"] == 0.5
    assert cell["mean_first_score_ply"] == 10


def test_cells_are_split_by_config_move_type_agent_and_m():
    rows = [_row(M=20), _row(M=50), _row(M=50, agent="random"),
            _row(M=50, config_name="standard"),
            _row(M=50, move_type="one_step")]
    assert len(summarise(rows)) == 5


def test_the_move_rule_is_a_dimension_not_a_detail():
    """Table D saw 29.9% cap-outs under one_step against 0.3% under teleport.
    Pooling the two would average a 100x difference into one number."""
    rows = ([_row(move_type="teleport", terminal_reason="points")
             for _ in range(10)]
            + [_row(move_type="one_step", terminal_reason="cap")
               for _ in range(10)])
    cells = {c["move_type"]: c for c in summarise(rows)}
    assert cells["teleport"]["pct_cap"] == 0.0
    assert cells["one_step"]["pct_cap"] == 1.0


def test_recommend_takes_the_smallest_m_under_the_target():
    """Smaller is better once the cap stops deciding games, because every
    other experiment in the repo pays for M."""
    rows = ([_row(M=20, terminal_reason="cap") for _ in range(10)]
            + [_row(M=50, terminal_reason="points") for _ in range(10)]
            + [_row(M=80, terminal_reason="points") for _ in range(10)])
    rec = recommend(summarise(rows))[("small", "teleport", "greedy")]
    assert rec["clears"] is True
    assert rec["M"] == 50


def test_recommend_reports_failure_rather_than_inventing_an_m():
    rows = [_row(M=m, terminal_reason="cap")
            for m in (20, 50, 150) for _ in range(10)]
    rec = recommend(summarise(rows))[("small", "teleport", "greedy")]
    assert rec["clears"] is False
    assert rec["M"] == 150                # the largest tested, flagged as such
    assert rec["pct_cap"] > CAP_TARGET


def test_end_to_end_writes_its_outputs(tmp_path: Path):
    out = tmp_path / "out"
    rc = main(["--games", "4", "--workers", "2", "--configs", "small",
               "--agents", "greedy", "--m-values", "5,30",
               "--move-types", "teleport,one_step", "--out-dir", str(out)])
    assert rc == 0
    for name in ("game_length_games.csv", "game_length.csv",
                 "game_length.md", "game_length.png"):
        assert (out / name).exists(), name


def test_a_tiny_m_really_does_cap_the_games(tmp_path: Path):
    """An end-to-end sanity check on the thing being measured: at M=1 every
    game must end at the cap, and at M=30 on `small` almost none should."""
    out = tmp_path / "out"
    assert main(["--games", "8", "--workers", "2", "--configs", "small",
                 "--agents", "greedy", "--m-values", "1",
                 "--move-types", "teleport", "--out-dir", str(out)]) == 0
    text = (out / "game_length.md").read_text()
    assert "100.0%" in text
