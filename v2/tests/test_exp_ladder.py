"""#12: the Table A pipeline, end to end on a tiny ladder."""
import csv

from v2.core.config import SMALL
from v2.experiments.arena import run_match
from v2.experiments.exp_ladder import (build_table, per_agent_stats,
                                       results_from_rows)

KW = dict(config=SMALL, depth=1, workers=2, opening_plies=2,
          config_name="small", quiet=True)


def rows_for_tiny_ladder():
    rows = []
    for i, (a, b) in enumerate([("random", "greedy"), ("random", "minimax:1"),
                                ("greedy", "minimax:1")]):
        rows += run_match(a, b, n_games=8, seed=10 + i, **KW)
    return rows


def test_results_from_rows_scores_from_the_right_side():
    rows = [{"spec_a": "a", "spec_b": "b", "a_was_p1": 1, "winner": "1"},
            {"spec_a": "a", "spec_b": "b", "a_was_p1": 0, "winner": "1"},
            {"spec_a": "a", "spec_b": "b", "a_was_p1": 1, "winner": "0"}]
    assert results_from_rows(rows) == [("a", "b", 1.0), ("a", "b", 0.0),
                                       ("a", "b", 0.5)]


def test_per_agent_stats_follow_the_side_played():
    rows = rows_for_tiny_ladder()
    st = per_agent_stats(rows)
    assert st["random"]["nodes"] == 0
    assert st["greedy"]["nodes"] > 0
    assert st["minimax:1"]["games"] > 0


def test_build_table_renders_and_orders_by_elo():
    rows = rows_for_tiny_ladder()
    md, table = build_table(rows, ["random", "greedy", "minimax:1"], n_boot=40)
    assert md.startswith("| Agent | Elo | 95% CI |")
    elos = [r["elo_value"] for r in table]
    assert elos == sorted(elos, reverse=True), "rows must be strongest first"
    assert any(r["agent"] == "`random`" and r["elo_value"] == 0 for r in table)
    for r in table:
        assert r["ci_lo"] <= r["elo_value"] <= r["ci_hi"]


def test_greedy_outranks_random():
    rows = rows_for_tiny_ladder()
    _, table = build_table(rows, ["random", "greedy", "minimax:1"], n_boot=40)
    elo = {r["agent"].strip("`"): r["elo_value"] for r in table}
    assert elo["greedy"] > elo["random"]


def test_table_regenerates_from_csv(tmp_path):
    """Acceptance criterion: rebuildable from the CSV with no games re-run."""
    out = tmp_path / "ladder.csv"
    rows = []
    for i, (a, b) in enumerate([("random", "greedy"), ("random", "minimax:1"),
                                ("greedy", "minimax:1")]):
        rows += run_match(a, b, n_games=8, seed=20 + i, out_csv=str(out), **KW)
    with open(out) as fh:
        from_disk = list(csv.DictReader(fh))
    a_md, _ = build_table(rows, ["random", "greedy", "minimax:1"], n_boot=40)
    b_md, _ = build_table(from_disk, ["random", "greedy", "minimax:1"], n_boot=40)
    assert a_md == b_md
