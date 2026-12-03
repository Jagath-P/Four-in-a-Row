"""The match runner every results table comes out of.

Four things it must get right, because all four are ways to produce numbers
that look fine and mean nothing:

1. random_opening_plies - deterministic bots play one game 384 times otherwise
2. colour swapping - P1 has an advantage, so an unswapped match measures the
   advantage rather than the agents
3. sample size - SE on a win rate is sqrt(p(1-p)/n). n=10 is +/-31% at 95% and
   cannot distinguish anything; n=384 is about +/-5%
4. seeding - every game's seed in the CSV so a surprising game can be replayed

The CSV is append-only and flushed per game. A crashed ten-hour run that loses
its results is the worst outcome in this milestone.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from dataclasses import dataclass
from multiprocessing import Pool

from v2.agents.base import Budget, parse_spec
from v2.core.config import EXPERIMENT_PRESETS, PRESETS, STANDARD, GameConfig
from v2.core.moves import Move, MoveKind, apply
from v2.core.referee import GameRecord, play_game
from v2.core.state import GameState

#: Minimum games per match. Anything less cannot support a claim.
MIN_GAMES = 384

CSV_FIELDS = (
    "game_idx", "seed", "agent_p1", "agent_p2", "config_name", "N", "K", "P",
    "S", "M", "opening", "move_type", "drop_rule", "phase2_first",
    "winner", "score_p1", "score_p2", "plies", "phase2_turns_p1",
    "phase2_turns_p2", "first_scorer", "terminal_reason",
    "mean_time_p1", "mean_time_p2", "mean_nodes_p1", "mean_nodes_p2",
    # which spec sat on which side this game, so colour swap is auditable
    "spec_a", "spec_b", "a_was_p1",
)


@dataclass(frozen=True)
class Job:
    game_idx: int
    spec_a: str
    spec_b: str
    config: GameConfig
    config_name: str
    seed: int
    opening_plies: int
    depth: int | None
    time_s: float | None
    a_was_p1: bool


def _budget(job: Job) -> Budget:
    if job.time_s:
        return Budget.of_time(job.time_s)
    if job.depth:
        return Budget.of_depth(job.depth)
    return Budget()


def _row(job: Job, r: GameRecord) -> dict:
    """GameRecord -> one flat CSV row.

    Per-move stats are split by side using the ply parity of each phase. The
    1-2-2 opening means players do not strictly alternate, so the mover is
    read back from the recorded move list rather than assumed.
    """
    c = job.config
    times = {1: [], 2: []}
    nodes = {1: [], 2: []}
    for mover, t, n in zip(_movers(r), r.per_move_time, r.per_move_nodes):
        times[mover].append(t)
        nodes[mover].append(n)
    mean = lambda xs: (sum(xs) / len(xs)) if xs else 0.0
    return {
        "game_idx": job.game_idx, "seed": job.seed,
        "agent_p1": r.agent_names[0], "agent_p2": r.agent_names[1],
        "config_name": job.config_name,
        "N": c.N, "K": c.K, "P": c.P, "S": c.S, "M": c.M,
        "opening": c.opening.value, "move_type": c.move_type.value,
        "drop_rule": c.drop_rule.value, "phase2_first": c.phase2_first.value,
        "winner": r.winner,
        "score_p1": r.final_scores[1], "score_p2": r.final_scores[2],
        "plies": r.plies,
        "phase2_turns_p1": r.phase2_turns[1], "phase2_turns_p2": r.phase2_turns[2],
        "first_scorer": r.first_scorer if r.first_scorer is not None else "",
        "terminal_reason": r.terminal_reason,
        "mean_time_p1": round(mean(times[1]), 6),
        "mean_time_p2": round(mean(times[2]), 6),
        "mean_nodes_p1": round(mean(nodes[1]), 1),
        "mean_nodes_p2": round(mean(nodes[2]), 1),
        "spec_a": job.spec_a, "spec_b": job.spec_b,
        "a_was_p1": int(job.a_was_p1),
    }


def _movers(r: GameRecord) -> list[int]:
    """Replay the record to learn which player made each recorded move.

    Cheaper than widening GameRecord, and it cannot drift out of sync with the
    engine. Attribution is by board side (player 1 / player 2), so under the
    pie opening the agent sitting on a side changes at the swap - that is the
    right convention for mean_time_p1, which is about the side, not the agent.

    SWAP is recorded as a move and consumes a per-move timing slot, but it is
    not a board move and apply() rejects it, so it is counted and skipped the
    same way referee.replay() does.
    """
    state = GameState.new(GameConfig.from_dict(r.config))
    out = []
    for raw in r.moves:
        move = Move.from_dict(raw)
        out.append(state.to_move)
        if move.kind is MoveKind.SWAP:
            continue
        apply(state, move)
    return out


def _play(job: Job) -> dict:
    a = parse_spec(job.spec_a, seed=job.seed * 2)
    b = parse_spec(job.spec_b, seed=job.seed * 2 + 1)
    p1, p2 = (a, b) if job.a_was_p1 else (b, a)
    r = play_game(p1, p2, job.config, seed=job.seed,
                  random_opening_plies=job.opening_plies, budget=_budget(job))
    return _row(job, r)


def run_match(spec_a: str, spec_b: str, config: GameConfig = STANDARD,
              n_games: int = MIN_GAMES, seed: int = 0, workers: int = 0,
              opening_plies: int = 3, out_csv: str | None = None,
              config_name: str = "standard", depth: int | None = None,
              time_s: float | None = None, quiet: bool = False) -> list[dict]:
    """Play `n_games` between two specs, colours swapped every other game.

    Returns the rows and, if `out_csv` is given, appends them as it goes.
    """
    if n_games % 2:
        raise ValueError(f"n_games must be even so colours balance, got {n_games}")
    workers = workers or (os.cpu_count() or 1)
    jobs = [Job(game_idx=i, spec_a=spec_a, spec_b=spec_b, config=config,
                config_name=config_name, seed=seed * 1_000_003 + i,
                opening_plies=opening_plies, depth=depth, time_s=time_s,
                a_was_p1=(i % 2 == 0))
            for i in range(n_games)]

    writer = fh = None
    if out_csv:
        os.makedirs(os.path.dirname(out_csv) or ".", exist_ok=True)
        fresh = not os.path.exists(out_csv) or os.path.getsize(out_csv) == 0
        fh = open(out_csv, "a", newline="")
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        if fresh:
            writer.writeheader()

    rows: list[dict] = []
    t0 = time.perf_counter()
    try:
        with Pool(workers) as pool:
            for i, row in enumerate(pool.imap_unordered(_play, jobs, chunksize=1), 1):
                rows.append(row)
                if writer:
                    writer.writerow(row)
                    fh.flush()          # survive a kill mid-run
                if not quiet and (i % 32 == 0 or i == n_games):
                    el = time.perf_counter() - t0
                    eta = el / i * (n_games - i)
                    print(f"\r  {spec_a} v {spec_b} [{config_name}] "
                          f"{i}/{n_games}  {el:.0f}s elapsed, {eta:.0f}s left",
                          end="", file=sys.stderr, flush=True)
    finally:
        if fh:
            fh.close()
        if not quiet:
            print(file=sys.stderr)
    return rows


def summarise(rows: list[dict], spec_a: str) -> dict:
    """Win rate for spec_a, counting from whichever side it played."""
    from v2.experiments.elo import wilson_ci
    n = len(rows)
    wins = draws = 0
    for r in rows:
        a_side = 1 if int(r["a_was_p1"]) else 2
        if r["winner"] == 0 or r["winner"] == "0":
            draws += 1
        elif int(r["winner"]) == a_side:
            wins += 1
    score = wins + 0.5 * draws
    lo, hi = wilson_ci(score, n) if n else (0.0, 1.0)
    p1_wins = sum(1 for r in rows if str(r["winner"]) == "1")
    return {"spec_a": spec_a, "games": n, "wins": wins, "draws": draws,
            "score": score, "win_rate": score / n if n else 0.0,
            "ci_lo": lo, "ci_hi": hi,
            "p1_win_rate": p1_wins / n if n else 0.0}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Play a match between two agent specs and write a CSV.")
    ap.add_argument("--a", required=True, help="agent spec, e.g. alphabeta:3")
    ap.add_argument("--b", required=True, help="agent spec, e.g. greedy")
    ap.add_argument("--games", type=int, default=MIN_GAMES)
    ap.add_argument("--config", default="standard",
                    choices=sorted(PRESETS), help="board preset")
    ap.add_argument("--depth", type=int, default=None,
                    help="search depth budget for both agents")
    ap.add_argument("--time", type=float, default=None,
                    help="per-move time budget in seconds (overrides --depth)")
    ap.add_argument("--opening-plies", type=int, default=3)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None, help="CSV to append to")
    args = ap.parse_args(argv)

    if args.games < MIN_GAMES:
        print(f"warning: {args.games} games cannot support a claim; "
              f"{MIN_GAMES} is the floor (95% CI about +/-5%)", file=sys.stderr)
    if args.config not in EXPERIMENT_PRESETS:
        print(f"warning: '{args.config}' is not an experiment preset "
              f"({', '.join(sorted(EXPERIMENT_PRESETS))}); QUICK in particular "
              f"is badly unbalanced by design", file=sys.stderr)

    rows = run_match(args.a, args.b, PRESETS[args.config], args.games,
                     seed=args.seed, workers=args.workers,
                     opening_plies=args.opening_plies, out_csv=args.out,
                     config_name=args.config, depth=args.depth,
                     time_s=args.time)
    s = summarise(rows, args.a)
    print(f"{args.a} vs {args.b} [{args.config}]: "
          f"{s['win_rate']:.1%} ({s['ci_lo']:.1%}-{s['ci_hi']:.1%}) "
          f"for {args.a} over {s['games']} games "
          f"({s['wins']}W {s['draws']}D {s['games']-s['wins']-s['draws']}L); "
          f"P1 won {s['p1_win_rate']:.1%}")
    if args.out:
        print(f"appended to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
