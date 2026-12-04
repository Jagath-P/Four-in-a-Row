"""#15: Table D fairness unit tests."""
from pathlib import Path

from v2.core.config import SMALL
from v2.experiments.arena import run_match
from v2.experiments.exp_fairness import (_is_fair, compute_cells, main,
                                         render_grid_table, verdict)


def _row(**kw) -> dict:
    """One arena-format game row, with the fields Table D reads."""
    base = {"config_name": "grid-6x6K4P6-1-2-2-p1-greedy",
            "spec_a": "greedy", "spec_b": "greedy",
            "N": "6", "K": "4", "P": "6", "S": "2", "M": "50",
            "opening": "1-2-2", "phase2_first": "p1",
            "move_type": "teleport", "drop_rule": "adjacent",
            "winner": "1", "terminal_reason": "points", "plies": "20"}
    base.update({k: str(v) for k, v in kw.items()})
    return base


def test_draws_count_half_so_fifty_percent_is_fair():
    """A cell that is all draws must score exactly 50%, not 0%.

    This is the whole reason the table reports score rather than raw wins: an
    all-draw cell is not a cell P1 loses.
    """
    cells = compute_cells([_row(winner=0) for _ in range(4)])
    assert len(cells) == 1
    assert cells[0]["p1_score_rate"] == 0.5
    assert cells[0]["p1_win_rate"] == 0.0
    assert cells[0]["draw_pct"] == 1.0
    assert _is_fair(cells[0])


def test_p1_sweep_is_not_called_fair():
    cells = compute_cells([_row(winner=1) for _ in range(40)])
    assert cells[0]["p1_score_rate"] == 1.0
    assert not _is_fair(cells[0])


def test_cells_split_on_opening_and_phase2_first():
    rows = ([_row(opening="alternate", phase2_first="p1")] * 2
            + [_row(opening="alternate", phase2_first="p2")] * 2
            + [_row(opening="pie", phase2_first="p1")] * 2)
    cells = compute_cells(rows)
    assert len(cells) == 3
    assert all(c["games"] == 2 for c in cells)


def test_sweep_is_recovered_from_config_name():
    """The raw CSV is arena's schema and has no `sweep` column, so the grid
    and the occupancy sweep have to be told apart by cell name."""
    cells = compute_cells([
        _row(config_name="grid-8x8K5P10-1-2-2-p1-greedy"),
        _row(config_name="occ-8x8K5P12-teleport-greedy", P=12),
    ])
    assert {c["sweep"] for c in cells} == {"grid", "occupancy"}


def test_occupancy_is_derived_from_n_and_p():
    cells = compute_cells([_row(N=8, P=10)])
    assert cells[0]["occupancy"] == 20 / 64


def test_cap_hit_rate_is_counted():
    cells = compute_cells([_row(terminal_reason="cap"),
                           _row(terminal_reason="points")])
    assert cells[0]["cap_pct"] == 0.5


def test_verdict_reports_a_negative_result_without_flinching():
    """1-2-2 exists to cancel P1's advantage. If it does not, the verdict has
    to say so - that is the finding the issue asks for."""
    rows = ([_row(opening="1-2-2", winner=1)] * 30
            + [_row(opening="alternate", winner=1)] * 15
            + [_row(opening="alternate", winner=2)] * 15)
    text = verdict(compute_cells(rows))
    assert "does not help" in text
    assert "negative result" in text


def test_from_csv_regenerates_outputs(tmp_path: Path):
    raw = tmp_path / "fairness_games.csv"
    run_match("random", "random", config=SMALL, n_games=8, seed=3,
              workers=2, opening_plies=2, out_csv=str(raw), quiet=True,
              config_name="grid-6x6K4P8-1-2-2-not-last-random")
    out_dir = tmp_path / "out"
    rc = main(["--from-csv", str(raw), "--out-dir", str(out_dir)])
    assert rc == 0
    for name in ("fairness.csv", "table_d.md", "table_d.png"):
        assert (out_dir / name).exists(), name
    assert "P1 score" in (out_dir / "table_d.md").read_text()


def test_grid_table_renders_every_cell():
    rows = [_row(opening=o, phase2_first=p)
            for o in ("alternate", "1-2-2", "pie")
            for p in ("p1", "p2", "not-last")]
    md = render_grid_table(compute_cells(rows))
    assert md.count("\n") == 2 + 9 - 1       # header, rule, one row per cell
