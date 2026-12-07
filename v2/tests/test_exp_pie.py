"""#31: the pie-rule measurement."""
from pathlib import Path

from v2.experiments.exp_pie import (_a_side, _placer_side, format_report,
                                    main, summarise)


def _row(**kw) -> dict:
    base = {"config_name": "small", "opening": "pie",
            "spec_a": "greedy", "spec_b": "greedy",
            "a_was_p1": 1, "opening_plies": 0, "seed": 0,
            "winner": "1", "swapped": 0, "plies": "20",
            "terminal_reason": "points", "score_p1": "2", "score_p2": "0",
            "first_placement": "14"}
    base.update({k: str(v) for k, v in kw.items()})
    return base


def test_the_placer_follows_the_swap():
    """The one line the whole experiment rests on: the first placement is
    always made from side 1, so a swap moves the placer to side 2."""
    assert _placer_side(_row(swapped=0)) == "1"
    assert _placer_side(_row(swapped=1)) == "2"


def test_a_swap_inverts_the_placer_rate_without_touching_the_side_rate():
    """Side 1 wins every game in both cells. Without the swap that is the
    placer winning every game; with it, the placer losing every game. Getting
    this backwards is how the pie row of Table D came to mean nothing."""
    kept = summarise([_row(swapped=0, winner=1) for _ in range(8)])[0]
    taken = summarise([_row(swapped=1, winner=1) for _ in range(8)])[0]
    assert kept["p1_win_rate"] == taken["p1_win_rate"] == 1.0
    assert kept["placer_win_rate"] == 1.0
    assert taken["placer_win_rate"] == 0.0
    assert taken["chooser_win_rate"] == 1.0
    assert taken["swap_rate"] == 1.0


def test_draws_count_half_to_each_seat():
    cell = summarise([_row(winner=0) for _ in range(4)])[0]
    assert cell["p1_win_rate"] == 0.5
    assert cell["placer_win_rate"] == 0.5
    assert cell["pct_draw"] == 1.0


def test_the_seat_split_follows_the_swap():
    """A is seated by `a_was_p1`, but a taken swap moves it to the other side.
    Scoring A against its initial seat reports the side-1 win rate under A's
    name - it showed up as the stronger agent winning 0% of the games it
    placed in."""
    assert _a_side(_row(a_was_p1=1, swapped=0)) == "1"
    assert _a_side(_row(a_was_p1=1, swapped=1)) == "2"
    assert _a_side(_row(a_was_p1=0, swapped=0)) == "2"
    assert _a_side(_row(a_was_p1=0, swapped=1)) == "1"


def test_a_strong_agent_that_always_wins_reads_as_winning_from_either_seat():
    """The regression this pins: `alphabeta:2` beat `greedy` from whichever
    side the swap left it on, and the table said it won 0% as the placer."""
    rows = []
    for i in range(8):
        a_p1 = i % 2 == 0
        # the swap always fires, so A ends on the side opposite its seat
        a_final = "2" if a_p1 else "1"
        rows.append(_row(spec_a="alphabeta:2", spec_b="greedy",
                         a_was_p1=int(a_p1), swapped=1, winner=a_final))
    cell = summarise(rows)[0]
    assert cell["a_as_placer"] == 1.0
    assert cell["a_as_chooser"] == 1.0


def test_a_cells_seat_split_separates_the_agent_from_the_side():
    """`alphabeta:2` wins from whichever side it sits on. The seat-conditioned
    columns must both read 100% - anything else is reading the seat."""
    rows = []
    for i in range(8):
        a_p1 = i % 2 == 0
        rows.append(_row(spec_a="alphabeta:2", spec_b="greedy",
                         a_was_p1=int(a_p1), winner=1 if a_p1 else 2))
    cell = summarise(rows)[0]
    assert cell["mirror"] == 0
    assert cell["a_as_placer"] == 1.0
    assert cell["a_as_chooser"] == 1.0
    assert cell["p1_win_rate"] == 0.5     # colours balanced, so this is 50%


def test_cells_are_split_by_opening_and_by_random_ply_count():
    rows = ([_row(opening="pie", opening_plies=0) for _ in range(2)]
            + [_row(opening="pie", opening_plies=3) for _ in range(2)]
            + [_row(opening="alternate", opening_plies=0) for _ in range(2)])
    assert len(summarise(rows)) == 3


def test_the_report_does_not_claim_a_mirror_result_for_an_asymmetric_cell():
    rows = []
    for o in ("alternate", "pie"):
        for i in range(8):
            rows.append(_row(opening=o, spec_a="alphabeta:2", spec_b="greedy",
                             a_was_p1=int(i % 2 == 0), swapped=int(o == "pie")))
    text = format_report(summarise(rows), "small")
    assert "asymmetric measurement" in text
    assert "mirror pairing the swap exchanges" not in text


def test_end_to_end_writes_its_outputs(tmp_path: Path):
    out = tmp_path / "out"
    rc = main(["--games", "4", "--workers", "2", "--openings", "alternate,pie",
               "--pairings", "greedy|greedy", "--opening-plies", "0",
               "--out-dir", str(out)])
    assert rc == 0
    for name in ("pie_games.csv", "pie.csv", "pie.md", "pie.png"):
        assert (out / name).exists(), name


def test_a_second_run_resumes_instead_of_replaying(tmp_path: Path):
    out = tmp_path / "out"
    argv = ["--games", "4", "--workers", "2", "--openings", "pie",
            "--pairings", "greedy|greedy", "--opening-plies", "0",
            "--out-dir", str(out)]
    assert main(argv) == 0
    before = (out / "pie_games.csv").read_text()
    assert main(argv) == 0
    assert (out / "pie_games.csv").read_text() == before
