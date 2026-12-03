"""Eval tests for #7."""
import random
import time

import pytest

from v2.agents.evaluate import DEFAULT_WEIGHTS, WIN, evaluate, evaluate_cells, load_weights
from v2.core.config import QUICK, STANDARD, DropRule, GameConfig, MoveType
from v2.core.moves import apply, legal_moves, undo
from v2.core.state import P1, P2, GameState
from v2.tests.conftest import state_from_str

CONFIGS = [STANDARD, QUICK, GameConfig(N=6, K=4, P=6, S=2, M=30, move_type=MoveType.ONE_STEP),
           GameConfig(N=8, K=5, P=10, drop_rule=DropRule.ANYWHERE)]


def random_positions(n: int, seed: int = 0) -> list[GameState]:
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        s = GameState.new(CONFIGS[len(out) % len(CONFIGS)])
        while s.winner is None and len(out) < n:
            apply(s, rng.choice(legal_moves(s)))
            if rng.random() < 0.15:
                out.append(s.copy())
    return out


def test_anti_symmetric():
    for s in random_positions(1000):
        assert evaluate(s, P1) == -evaluate(s, P2)


def test_terminal_values():
    s = random_positions(1)[0]
    s.winner = P1
    assert evaluate(s, P1) == WIN and evaluate(s, P2) == -WIN
    s.winner = 0
    assert evaluate(s, P1) == 0


def test_weights_file_matches_keys():
    assert set(load_weights()) == set(DEFAULT_WEIGHTS)


GAP_NEAR = """
    X X X . . .
    . . . . X .
    . . . . . .
    . . . . . .
    . . O O O .
    O . . . . ."""
GAP_FAR = """
    X X X . . .
    . . . . . .
    . . . . . .
    . . . . . .
    . . O O O .
    O . . . . X"""


def test_reachable_gap_beats_unreachable_under_one_step():
    near = state_from_str(GAP_NEAR, move_type=MoveType.ONE_STEP)
    far = state_from_str(GAP_FAR, move_type=MoveType.ONE_STEP)
    diff = evaluate(near, P1) - evaluate(far, P1)
    off = {"reachability": 0.0}
    diff_off = evaluate(near, P1, off) - evaluate(far, P1, off)
    assert diff > 100 and diff - diff_off > 100


def test_reachability_is_flat_under_teleport():
    for s in (state_from_str(GAP_NEAR), state_from_str(GAP_FAR)):
        assert evaluate(s, P1) == evaluate(s, P1, {"reachability": 0.0})


BASE = """
    . . . . . . . .
    . . . . . . . .
    . . . . . . . .
    . . . . . . . .
    . . . . . . . .
    . . . . . . . .
    . . . . . . . .
    . . . . . . . ."""


def board_with(*cells) -> GameState:
    rows = [r.split() for r in BASE.strip().splitlines()]
    for r, c in cells:
        rows[r][c] = "X"
    rows[7][0] = "X"  # so a teleport has a spare piece to bring in
    return state_from_str("\n".join(" ".join(r) for r in rows), K=5, P=10)


def test_double_threat_beats_two_separate_singles():
    a = [(0, 0), (0, 1), (0, 2), (0, 3)]       # gap (0,4)
    b = [(0, 7), (1, 7), (2, 7), (3, 7)]       # gap (4,7)
    base, single_a, single_b = board_with(), board_with(*a), board_with(*b)
    both = board_with(*a, *b)
    # mobility scales with piece count, which differs between these boards
    w = {"mobility": 0.0}
    gain = lambda s: evaluate(s, P1, w) - evaluate(base, P1, w)
    assert gain(both) > gain(single_a) + gain(single_b) + 200
    no_dt = {"double_threat": 0.0, "mobility": 0.0}
    split = lambda s: evaluate(s, P1, no_dt) - evaluate(base, P1, no_dt)
    assert gain(both) - split(both) == pytest.approx(DEFAULT_WEIGHTS["double_threat"])


def test_every_component_switches_off():
    s = state_from_str("""
        X X X . O . . .
        . . . . O . . .
        . X . . O . . .
        . . . . . . . .
        X X O . . . . .
        . . . . . . . .
        . . . . . O O O
        . . . . . . . .""", reserves=(2, 1), scores=(1, 0), K=4)
    full = evaluate(s, P1)
    for key in ("window", "double_threat", "mobility", "reserve", "score", "block"):
        assert evaluate(s, P1, {key: 0.0}) != full, key
    zero = {k: 0.0 for k in DEFAULT_WEIGHTS if k != "window_f"}
    assert evaluate(s, P1, zero) == 0.0
    near = state_from_str(GAP_NEAR, move_type=MoveType.ONE_STEP)
    assert evaluate(near, P1, {"reachability": 0.0}) != evaluate(near, P1)


def test_eval_cells_covers_empties():
    s = random_positions(5)[-1]
    cells = evaluate_cells(s, P1)
    assert set(cells) == set(s.empties())


def test_speed_on_8x8():
    pos = [p for p in random_positions(400, seed=1) if p.config is STANDARD]
    t, n = time.perf_counter(), 0
    while time.perf_counter() - t < 0.5:
        for p in pos:
            evaluate(p, P1)
        n += len(pos)
    rate = n / (time.perf_counter() - t)
    assert rate > 20_000, f"{rate:.0f} evals/s"


def greedy_move(s: GameState, rng: random.Random):
    me, best, best_v = s.to_move, [], None
    for m in legal_moves(s):
        rec = apply(s, m)
        v = evaluate(s, me)
        undo(s, rec)
        if best_v is None or v > best_v:
            best, best_v = [m], v
        elif v == best_v:
            best.append(m)
    return rng.choice(best)


def test_greedy_beats_random():
    rng = random.Random(7)
    games, wins = 60, 0
    for g in range(games):
        greedy = P1 if g % 2 == 0 else P2
        s = GameState.new(QUICK)
        for _ in range(3):  # random opening
            apply(s, rng.choice(legal_moves(s)))
        while s.winner is None:
            moves = legal_moves(s)
            apply(s, greedy_move(s, rng) if s.to_move == greedy else rng.choice(moves))
        wins += s.winner == greedy
    assert wins / games >= 0.9, f"{wins}/{games}"
