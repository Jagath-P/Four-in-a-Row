"""Table C runner (#14): one tiny end-to-end run, plus the summary maths."""
import csv

from v2.experiments.exp_eval import VARIANTS, elo_delta, main, summarise


def test_variants_zero_one_component_each():
    assert VARIANTS["full"] == {}
    for name, w in VARIANTS.items():
        if name.startswith("-"):
            assert w == {name[1:]: 0.0}


def test_summary_and_elo():
    rows = [{"experiment": "ablation", "move_type": "teleport", "variant": "x",
             "result": r} for r in ("1.0", "0.0", "0.5", "1.0")]
    (s,) = summarise(rows)
    assert (s["games"], s["wins"], s["draws"], s["losses"]) == (4, 2, 1, 1)
    assert s["score"] == 0.625 and s["ci_lo"] < 0.625 < s["ci_hi"]
    assert elo_delta(0.5) == 0 and elo_delta(0.75) > 0 > elo_delta(0.25)


def test_end_to_end_tiny_run(tmp_path):
    args = ["--games", "2", "--depth", "1", "--config", "quick", "--workers", "1",
            "--variants", "full,-mobility", "--move-types", "teleport", "--no-sweep",
            "--out-dir", str(tmp_path)]
    assert main(args) == 0
    with (tmp_path / "eval_ablation_games.csv").open() as fh:
        games = list(csv.DictReader(fh))
    assert len(games) == 4
    assert {g["variant_player"] for g in games} == {"1", "2"}   # colours swapped
    assert "- mobility term" in (tmp_path / "table_c.md").read_text()
    assert main(args) == 0   # resumes: nothing new appended
    with (tmp_path / "eval_ablation_games.csv").open() as fh:
        assert len(list(csv.DictReader(fh))) == 4
