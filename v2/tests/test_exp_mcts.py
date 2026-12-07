"""#10: the MCTS experiment's aggregation and calibration."""
from pathlib import Path

from v2.experiments.exp_mcts import (AB_SPEC, MCTS_BIASED, Block, _c_of,
                                     calibrate_equal_nodes, group_rows, main,
                                     side_means, summarise_block, sweep_blocks)


def _row(a_was_p1: int, winner: str, nodes_a: float, nodes_b: float,
         ms_a: float = 0.1, ms_b: float = 0.2, name: str = "small:vs-greedy") -> dict:
    p1n, p2n = (nodes_a, nodes_b) if a_was_p1 else (nodes_b, nodes_a)
    p1t, p2t = (ms_a, ms_b) if a_was_p1 else (ms_b, ms_a)
    return {"config_name": name, "a_was_p1": str(a_was_p1), "winner": winner,
            "mean_nodes_p1": str(p1n), "mean_nodes_p2": str(p2n),
            "mean_time_p1": str(p1t), "mean_time_p2": str(p2t),
            "spec_a": "mcts:1000", "spec_b": "greedy"}


def test_side_means_follow_the_colour_swap():
    """The arena records cost by side and the colours swap every game, so
    attributing by column rather than by `a_was_p1` averages the two agents
    together and reports both as the mean of the pair."""
    rows = [_row(1, "1", 100, 10), _row(0, "2", 100, 10)]
    n_a, n_b, t_a, t_b = side_means(rows, "mcts:1000")
    assert n_a == 100 and n_b == 10
    assert round(t_a) == 100 and round(t_b) == 200       # returned in ms


def test_summarise_block_counts_from_whichever_side_a_took():
    rows = [_row(1, "1", 1, 1), _row(0, "2", 1, 1),      # A won both
            _row(1, "2", 1, 1), _row(0, "1", 1, 1)]      # A lost both
    s = summarise_block(Block("k", "l", "mcts:1000", "greedy"), rows)
    assert s["games"] == 4 and s["wins"] == 2 and s["losses"] == 2
    assert s["win_rate"] == 0.5
    assert s["budget"] == "native"


def test_equal_nodes_is_calibrated_from_native_play_not_the_timed_match():
    """Alpha-beta on a time budget deepens past depth 3 and spends several
    times its native node count. Calibrating against that figure hands MCTS
    three times the nodes and still calls the row 'equal nodes'."""
    native = [_row(1, "1", 2000, 1000)]        # ab:3 at its own depth
    iters, mcts_nodes, target = calibrate_equal_nodes(native, "mcts:1000", 1000)
    assert mcts_nodes == 2000 and target == 1000
    assert iters == 500                        # half the iterations, half the nodes


def test_calibration_declines_rather_than_dividing_by_zero():
    assert calibrate_equal_nodes([_row(1, "1", 0, 1000)], "mcts:1000", 1000) is None
    assert calibrate_equal_nodes([], "mcts:1000", 1000) is None


def test_group_rows_splits_on_the_block_key_carried_in_config_name():
    rows = [_row(1, "1", 1, 1, name="small:vs-greedy"),
            _row(1, "1", 1, 1, name="small:playouts"),
            _row(1, "1", 1, 1, name="standard:vs-greedy")]
    g = group_rows(rows, "small")
    assert set(g) == {"vs-greedy", "playouts"}
    assert len(g["vs-greedy"]) == 1


def test_the_sweep_does_not_replay_the_default_cell():
    """`c = sqrt(2)` at the default iteration count is already the first cell;
    repeating it under an `iters-` key would spend 128 games on a duplicate."""
    bs = sweep_blocks([1.4142135623730951, 0.7], [1000, 3000], 1000, 128)
    keys = [b.key for b in bs]
    assert keys == ["c-1.41421", "c-0.7", "iters-3000"]
    assert all(abs(_c_of({"key": b.key}) - c) < 1e-4
               for b, c in zip(bs, [1.41421, 0.7]))
    assert all(b.games == 128 for b in bs)
    assert all(b.spec_b == "greedy" for b in bs)


def test_the_calibration_block_is_played_but_not_reported():
    from v2.experiments.exp_mcts import CALIBRATION_GAMES, blocks
    cal = next(b for b in blocks(1000, 0.15) if b.key == "calibrate")
    assert cal.reported is False
    assert cal.games == CALIBRATION_GAMES
    assert cal.spec_b == AB_SPEC


def test_end_to_end_writes_its_outputs(tmp_path: Path):
    out = tmp_path / "out"
    rc = main(["--games", "4", "--workers", "2", "--iterations", "20",
               "--probe-positions", "2", "--no-sweep",
               "--out-dir", str(out)])
    assert rc == 0
    for name in ("mcts_games.csv", "mcts.csv", "mcts_probe.csv", "mcts.md",
                 "mcts.png"):
        assert (out / name).exists(), name
    text = (out / "mcts.md").read_text()
    assert "equal nodes" in text
    assert MCTS_BIASED in text
