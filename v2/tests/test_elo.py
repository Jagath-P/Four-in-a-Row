"""#12: Elo fitting and the Table A builder."""
import csv
import math
import random

import pytest

from v2.experiments.elo import (bootstrap_ci, expected, fit_elo, fmt_ci,
                                markdown_table, pairwise_table, wilson_ci)

TRUE = {"random": 0, "greedy": 300, "minimax:2": 500, "alphabeta:3": 800}


def synthetic(n_per_pair=400, seed=0):
    rng = random.Random(seed)
    names, out = list(TRUE), []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            for _ in range(n_per_pair):
                p = expected(TRUE[a], TRUE[b])
                out.append((a, b, 1.0 if rng.random() < p else 0.0))
    return out


def test_recovers_known_ratings():
    """If the fit cannot recover ratings it generated itself, nothing built on
    it means anything."""
    fit = fit_elo(synthetic())
    assert fit["random"] == pytest.approx(0.0, abs=1e-6), "anchor must be exactly 0"
    for p, true in TRUE.items():
        assert abs(fit[p] - true) < 60, f"{p}: fitted {fit[p]:.0f}, true {true}"
    # ordering must be exactly right
    assert sorted(TRUE, key=lambda p: fit[p]) == sorted(TRUE, key=lambda p: TRUE[p])


def test_bootstrap_cis_cover_the_truth():
    results = synthetic()
    ci = bootstrap_ci(results, n_boot=120)
    for p, true in TRUE.items():
        lo, hi = ci[p]
        assert lo - 60 <= true <= hi + 60, f"{p}: CI [{lo:.0f},{hi:.0f}] vs {true}"


def test_cis_shrink_with_more_games():
    """A CI that does not tighten as n grows is not measuring anything."""
    def width(n):
        ci = bootstrap_ci(synthetic(n_per_pair=n, seed=1), n_boot=120, seed=2)
        return ci["alphabeta:3"][1] - ci["alphabeta:3"][0]
    assert width(400) < width(50)


def test_perfect_records_stay_finite():
    """random loses 100% to alpha-beta in the real ladder. Without the prior
    the maximum-likelihood rating is infinite."""
    deg = ([("random", "alphabeta:3", 0.0)] * 200
           + [("random", "greedy", 0.0)] * 200
           + [("greedy", "alphabeta:3", 0.0)] * 200)
    fit = fit_elo(deg)
    assert all(math.isfinite(v) and abs(v) < 1e6 for v in fit.values())
    assert fit["alphabeta:3"] > fit["greedy"] > fit["random"]


def test_fit_is_order_invariant():
    r = synthetic(n_per_pair=100, seed=3)
    a = fit_elo(r)
    b = fit_elo(list(reversed(r)))
    for p in a:
        assert abs(a[p] - b[p]) < 1.0


def test_empty_input():
    assert fit_elo([]) == {}


@pytest.mark.parametrize("wins,n,lo,hi", [
    (0, 384, 0.0, 0.01), (384, 384, 0.99, 1.0), (192, 384, 0.45, 0.55),
])
def test_wilson_handles_the_extremes(wins, n, lo, hi):
    got_lo, got_hi = wilson_ci(wins, n)
    assert lo - 0.01 <= got_lo and got_hi <= hi + 0.01
    assert 0.0 <= got_lo <= got_hi <= 1.0


def test_wilson_zero_games():
    assert wilson_ci(0, 0) == (0.0, 1.0)


def test_pairwise_table_is_symmetric():
    p = pairwise_table([("a", "b", 1.0), ("a", "b", 0.0), ("a", "b", 0.5)])
    assert p[("a", "b")] == (1.5, 3)
    assert p[("b", "a")] == (1.5, 3)


def test_markdown_table_shape():
    md = markdown_table([{"x": 1, "y": 2}], ["x", "y"], ["X", "Y"],
                        {"x": "r"})
    lines = md.splitlines()
    assert lines[0] == "| X | Y |"
    assert lines[1] == "|---:|:---|"
    assert lines[2] == "| 1 | 2 |"


def test_fmt_ci():
    assert fmt_ci(-10.4, 20.6) == "-10 to +21"
    assert fmt_ci(0.1, 0.9, pct=True) == "10.0%-90.0%"
