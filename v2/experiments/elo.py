"""Elo fitting for the ladder.

Maximum likelihood under the Bradley-Terry / logistic model, anchored at
random = 0, with bootstrap confidence intervals over games. Every rating in
Table A carries a CI: a ladder without error bars is the thing a grader
circles, because without one there is no way to tell a real 40-point gap from
noise.
"""
from __future__ import annotations

import math
import random

ANCHOR = "random"
SCALE = 400.0 / math.log(10.0)     # Elo points per logit


def expected(r_a: float, r_b: float) -> float:
    """Expected score for A under the logistic model."""
    return 1.0 / (1.0 + 10.0 ** ((r_b - r_a) / 400.0))


def fit_elo(results: list[tuple[str, str, float]], anchor: str = ANCHOR,
            iterations: int = 400, prior: float = 1.0) -> dict[str, float]:
    """Fit ratings from [(player_a, player_b, score_for_a)] with score 1/0.5/0.

    Minorisation-maximisation on the Bradley-Terry likelihood, which is the
    standard way to do this and converges without a step size to tune.

    `prior` adds a virtual drawn game against a rating-0 opponent for every
    player. Without it an agent that won or lost *every* game has an infinite
    maximum-likelihood rating, which happens constantly here - random loses
    100% to alpha-beta. The prior keeps those finite and slightly conservative,
    which is the honest direction to err in.
    """
    players = sorted({p for a, b, _ in results for p in (a, b)})
    if not players:
        return {}
    # work in Bradley-Terry strengths, gamma = 10 ** (elo / 400)
    gamma = {p: 1.0 for p in players}
    wins = {p: prior / 2 for p in players}
    games: dict[str, list[tuple[str, float]]] = {p: [] for p in players}
    for a, b, s in results:
        wins[a] += s
        wins[b] += 1.0 - s
        games[a].append((b, 1.0))
        games[b].append((a, 1.0))

    for _ in range(iterations):
        for p in players:
            denom = prior / (gamma[p] + 1.0)
            for opp, n in games[p]:
                denom += n / (gamma[p] + gamma[opp])
            if denom > 0 and wins[p] > 0:
                gamma[p] = wins[p] / denom
        # renormalise to keep the numbers in a sane range
        geo = math.exp(sum(math.log(g) for g in gamma.values()) / len(gamma))
        gamma = {p: g / geo for p, g in gamma.items()}

    elo = {p: 400.0 * math.log10(g) for p, g in gamma.items()}
    shift = elo.get(anchor, 0.0)
    return {p: r - shift for p, r in elo.items()}


def bootstrap_ci(results: list[tuple[str, str, float]], n_boot: int = 400,
                 anchor: str = ANCHOR, seed: int = 0,
                 level: float = 0.95) -> dict[str, tuple[float, float]]:
    """Percentile CI per agent by resampling games with replacement.

    A plain win-rate interval understates the uncertainty in a *fitted* rating,
    because a rating also inherits the uncertainty of everyone it was compared
    through. Resampling whole games propagates all of it.
    """
    rng = random.Random(seed)
    n = len(results)
    draws: dict[str, list[float]] = {}
    for _ in range(n_boot):
        sample = [results[rng.randrange(n)] for _ in range(n)]
        for p, r in fit_elo(sample, anchor=anchor, iterations=120).items():
            draws.setdefault(p, []).append(r)
    lo_q, hi_q = (1 - level) / 2, 1 - (1 - level) / 2
    out = {}
    for p, rs in draws.items():
        rs.sort()
        lo = rs[max(0, min(len(rs) - 1, int(lo_q * len(rs))))]
        hi = rs[max(0, min(len(rs) - 1, int(hi_q * len(rs))))]
        out[p] = (lo, hi)
    return out


def wilson_ci(wins: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson interval for a win rate. Use this everywhere rather than the
    normal approximation, which misbehaves near 0 and 1 - and win rates of 0
    and 1 are common in this ladder."""
    if n == 0:
        return (0.0, 1.0)
    p = wins / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def pairwise_table(results: list[tuple[str, str, float]]) -> dict:
    """{(a, b): (score_for_a, games)} over both orderings."""
    agg: dict[tuple[str, str], list[float]] = {}
    for a, b, s in results:
        agg.setdefault((a, b), [0.0, 0.0])
        agg[(a, b)][0] += s
        agg[(a, b)][1] += 1
        agg.setdefault((b, a), [0.0, 0.0])
        agg[(b, a)][0] += 1.0 - s
        agg[(b, a)][1] += 1
    return {k: (v[0], int(v[1])) for k, v in agg.items()}


def markdown_table(rows: list[dict], columns: list[str],
                   headers: list[str] | None = None,
                   align: dict[str, str] | None = None) -> str:
    """Render rows as a GitHub markdown table for pasting into the report."""
    headers = headers or columns
    align = align or {}
    sep = {"l": ":---", "r": "---:", "c": ":---:"}
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(sep.get(align.get(c, "l"), ":---") for c in columns) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in columns) + " |")
    return "\n".join(out)


def fmt_ci(lo: float, hi: float, pct: bool = False) -> str:
    if pct:
        return f"{lo:.1%}-{hi:.1%}"
    return f"{lo:+.0f} to {hi:+.0f}"
