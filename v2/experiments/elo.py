"""Elo fitting for the ladder. TODO(#12).

Maximum likelihood under the logistic model, anchored at random = 0, with
bootstrap confidence intervals over games. Every rating in Table A carries a
CI - a ladder without error bars is the thing a grader circles.
"""
from __future__ import annotations

ANCHOR = "random"


def fit_elo(results: list[tuple[str, str, float]], anchor: str = ANCHOR) -> dict[str, float]:
    """`results` is [(player_a, player_b, score_for_a)] with score 1/0.5/0. TODO(#12)."""
    raise NotImplementedError


def bootstrap_ci(results: list[tuple[str, str, float]], n_boot: int = 1000,
                 anchor: str = ANCHOR) -> dict[str, tuple[float, float]]:
    """95% CI per agent by resampling games. TODO(#12)."""
    raise NotImplementedError


def wilson_ci(wins: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson interval for a win rate. Fully implemented - use it everywhere."""
    if n == 0:
        return (0.0, 1.0)
    p = wins / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def markdown_table(rows: list[dict], columns: list[str]) -> str:
    """Render a results table as markdown for pasting into the report. TODO(#12)."""
    raise NotImplementedError
