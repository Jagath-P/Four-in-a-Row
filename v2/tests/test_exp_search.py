"""#13: Table B, the search feature ablation."""
import json

import pytest

from v2.core.config import SMALL
from v2.experiments.exp_search import (VARIANTS, measure, render,
                                       sample_positions, save_positions)


@pytest.fixture(scope="module")
def states():
    return sample_positions(SMALL, 10, seed=3)


@pytest.fixture(scope="module")
def rows(states):
    return measure(states, depth=2)


def test_variants_are_cumulative():
    """Each variant must add exactly one feature to the one above it, or the
    table does not measure what its column headers claim."""
    flags = [v[1] for v in VARIANTS]
    for a, b in zip(flags, flags[1:]):
        differing = [k for k in a if a[k] != b.get(k)]
        assert len(differing) <= 1, f"{differing} changed at once"


def test_positions_come_from_real_play(states):
    assert len(states) == 10
    for s in states:
        assert s.winner is None
        s.check_invariants()
    # not all identical, and not all empty boards
    assert len({tuple(s.board) for s in states}) > 1
    assert any(any(s.board) for s in states)


def test_sound_variants_agree_with_plain_minimax(rows):
    """The single most important assertion in this experiment. Alpha-beta,
    move ordering, the transposition table and iterative deepening are all
    exact - any disagreement is a bug, not a trade-off."""
    for r in rows:
        if r["sound"]:
            assert r["agree_pct"] == 100.0, \
                f"{r['variant']} disagreed with plain minimax " \
                f"({r['agree_pct']}%) - that is a search bug"


def test_pruning_actually_reduces_nodes(rows):
    by = {r["variant"]: r for r in rows}
    plain = by["plain minimax"]["nodes_per_move"]
    ab = by["+ alpha-beta"]["nodes_per_move"]
    ordered = by["+ move ordering"]["nodes_per_move"]
    assert ab < plain, "alpha-beta searched no fewer nodes than plain minimax"
    assert ordered < ab, "move ordering did not help"
    assert by["+ move ordering"]["b_eff"] < by["plain minimax"]["b_eff"]


def test_every_variant_is_measured(rows):
    assert {r["variant"] for r in rows} == {v[0] for v in VARIANTS}
    for r in rows:
        assert r["nodes_per_move"] > 0 and r["positions"] == 10
        assert 0 <= r["agree_pct"] <= 100


def test_render_marks_unsound_variants(rows):
    md = render(rows, [2])
    assert "### Depth 2" in md and "| Variant |" in md
    assert "*unsound*" in md
    # the sound ones must not be marked
    for line in md.splitlines():
        if "alpha-beta" in line or "move ordering" in line:
            assert "*unsound*" not in line


def test_positions_round_trip(states, tmp_path):
    p = tmp_path / "pos.json"
    save_positions(states, str(p))
    loaded = json.loads(p.read_text())
    assert len(loaded) == len(states)
    for saved, s in zip(loaded, states):
        assert saved["board"] == list(s.board)
        assert saved["to_move"] == s.to_move
        assert saved["config"]["N"] == s.config.N


def test_forced_results_at_different_horizons_agree():
    """#13: iterative deepening stops as soon as it sees a forced win, so it
    reports the value from the depth it stopped at while plain minimax reports
    its full-depth value. Measured, those differ by the mate-distance offset
    (1000000 against 1000001) on 7 of 200 positions at depth 2, with both
    searches agreeing the position is won for the same player.

    Demanding exact equality there reported a soundness failure against a
    search that was behaving correctly - a bug report pointing at the wrong
    file, which is worse than no check at all.
    """
    from v2.agents.alphabeta import WIN
    from v2.experiments.exp_search import _agrees

    assert _agrees(5.0, 5.0)
    assert _agrees(WIN, WIN + 1)            # the early-break case
    assert _agrees(-WIN - 2, -WIN)          # and for a forced loss

    assert not _agrees(5.0, 6.0)            # ordinary disagreement is real
    assert not _agrees(WIN, -WIN - 1)       # opposite sides never agree
    assert not _agrees(WIN, 5.0)            # forced vs heuristic never agrees
