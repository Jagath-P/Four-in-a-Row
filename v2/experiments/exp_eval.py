"""Table C - eval component ablation.

See docs/issues/14-table-c-eval.md for the full spec. Each variant is the full
eval with one component zeroed, played as alphabeta:D against the full eval,
colours swapped every game, after a few random opening plies. Run under both
TELEPORT and ONE_STEP, plus a sweep of the reserve weight `w_h`.

Every finished game is appended to `results/eval_ablation_games.csv` as it
completes, and games already in that file are skipped on a re-run, so a long
run can be stopped and resumed without losing anything. The summary files are
rebuilt from that raw file at the end:

    results/eval_ablation.csv   one row per (move type, variant)
    results/table_c.md          the table for the report
    results/w_h_sweep.png       win rate against w_h

    python -m v2.experiments.exp_eval --games 384 --workers 8
    python -m v2.experiments.exp_eval --games 384 --workers 8 --write-best
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import zlib
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from v2.agents.alphabeta import AlphaBetaAgent
from v2.agents.base import Budget
from v2.agents.evaluate import DEFAULT_WEIGHTS, WEIGHTS_PATH, load_weights
from v2.core.config import PRESETS, MoveType
from v2.core.moves import apply, legal_moves
from v2.core.state import GameState
from v2.experiments.elo import wilson_ci

#: one component zeroed per row; "material" keeps only the window counts
COMPONENTS = ("double_threat", "reachability", "mobility", "reserve", "score")
VARIANTS: dict[str, dict] = {
    "full": {},
    "material": {k: 0.0 for k in ("double_threat", "reachability", "mobility",
                                  "reserve", "score", "block")},
    **{f"-{k}": {k: 0.0} for k in COMPONENTS},
}
LABELS = {
    "full": "full",
    "material": "material only (window counts, nothing else)",
    "-double_threat": "- double-threat term",
    "-reachability": "- gap reachability",
    "-mobility": "- mobility term",
    "-reserve": "- reserve value term",
    "-score": "- score differential term",
}
W_H_SWEEP = (-60.0, -30.0, -15.0, 0.0, 15.0, 30.0, 60.0)
MOVE_TYPES = {"teleport": MoveType.TELEPORT, "one_step": MoveType.ONE_STEP}

GAME_FIELDS = ("experiment", "move_type", "variant", "game_idx", "seed",
               "variant_player", "winner", "result", "plies", "score_p1", "score_p2")


def play_one(job: dict) -> dict:
    """One game: the variant against the full eval. Top level for Pool."""
    cfg = replace(PRESETS[job["config"]], move_type=MOVE_TYPES[job["move_type"]])
    seed, depth = job["seed"], job["depth"]
    rng = random.Random(seed)
    vp = 1 if job["game_idx"] % 2 == 0 else 2   # colours swapped every game
    agents = {
        vp: AlphaBetaAgent(depth, weights=job["weights"], seed=seed * 2 + 1),
        3 - vp: AlphaBetaAgent(depth, weights=None, seed=seed * 2 + 2),
    }
    s = GameState.new(cfg)
    plies = 0
    for _ in range(job["opening_plies"]):   # or deterministic bots replay one game
        if s.winner is None:
            apply(s, rng.choice(legal_moves(s)))
            plies += 1
    budget = Budget.of_depth(depth)
    while s.winner is None:
        apply(s, agents[s.to_move].choose(s, budget))
        plies += 1
    result = 0.5 if s.winner == 0 else 1.0 if s.winner == vp else 0.0
    return {k: job[k] for k in ("experiment", "move_type", "variant", "game_idx", "seed")} | {
        "variant_player": vp, "winner": s.winner, "result": result, "plies": plies,
        "score_p1": s.scores[1], "score_p2": s.scores[2]}


def elo_delta(p: float) -> float:
    p = min(max(p, 1e-3), 1 - 1e-3)
    return 400 * math.log10(p / (1 - p))


def build_jobs(args, done: set) -> list[dict]:
    jobs = []
    plan = []
    for mt in args.move_types:
        for name in args.variants:
            plan.append(("ablation", mt, name, VARIANTS[name]))
    if args.sweep:
        for w in W_H_SWEEP:
            plan.append(("sweep", "teleport", f"w_h={w:g}", {"reserve": w}))
    for exp, mt, name, weights in plan:
        for g in range(args.games):
            if (exp, mt, name, g) in done:
                continue
            # crc32, not hash(): str hashes change between interpreter runs
            seed = args.seed + zlib.crc32(f"{exp}/{mt}/{name}".encode()) % 100_000 * 1000 + g
            jobs.append({"experiment": exp, "move_type": mt, "variant": name,
                         "weights": weights, "game_idx": g, "seed": seed,
                         "depth": args.depth, "config": args.config,
                         "opening_plies": args.opening_plies})
    return jobs


def read_games(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open() as fh:
        return list(csv.DictReader(fh))


def summarise(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[float]] = {}
    for r in rows:
        groups.setdefault((r["experiment"], r["move_type"], r["variant"]), []).append(
            float(r["result"]))
    out = []
    for (exp, mt, name), res in groups.items():
        n = len(res)
        wins, draws = sum(r == 1.0 for r in res), sum(r == 0.5 for r in res)
        points = sum(res)
        lo, hi = wilson_ci(points, n)
        out.append({"experiment": exp, "move_type": mt, "variant": name,
                    "games": n, "wins": wins, "draws": draws, "losses": n - wins - draws,
                    "score": points / n, "ci_lo": lo, "ci_hi": hi,
                    "elo": elo_delta(points / n), "elo_lo": elo_delta(lo),
                    "elo_hi": elo_delta(hi)})
    return out


def write_outputs(summary: list[dict], out_dir: Path) -> None:
    fields = ("experiment", "move_type", "variant", "games", "wins", "draws", "losses",
              "score", "ci_lo", "ci_hi", "elo", "elo_lo", "elo_hi")
    with (out_dir / "eval_ablation.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for row in summary:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in row.items()})

    lines = ["# Table C - eval component ablation", "",
             "Each variant plays the full eval, colours swapped every game. "
             "Score counts a draw as half. 95% Wilson interval.", ""]
    by = {(r["experiment"], r["move_type"], r["variant"]): r for r in summary}
    for mt in MOVE_TYPES:
        rows = [by[k] for k in (("ablation", mt, v) for v in VARIANTS) if k in by]
        if not rows:
            continue
        lines += [f"## {mt}", "", "| Eval variant | games | win% vs full (95% CI) | Elo delta (95% CI) |",
                  "|---|---|---|---|"]
        for r in rows:
            lines.append(
                f"| {LABELS[r['variant']]} | {r['games']} | {100 * r['score']:.1f}% "
                f"({100 * r['ci_lo']:.1f}-{100 * r['ci_hi']:.1f}) | {r['elo']:+.0f} "
                f"({r['elo_lo']:+.0f} to {r['elo_hi']:+.0f}) |")
        lines.append("")
    sweep = sorted((r for r in summary if r["experiment"] == "sweep"),
                   key=lambda r: float(r["variant"].split("=")[1]))
    if sweep:
        lines += ["## Reserve weight sweep (teleport)", "",
                  "| w_h | games | win% vs full (95% CI) |", "|---|---|---|"]
        for r in sweep:
            lines.append(f"| {r['variant'].split('=')[1]} | {r['games']} | {100 * r['score']:.1f}% "
                         f"({100 * r['ci_lo']:.1f}-{100 * r['ci_hi']:.1f}) |")
        lines.append("")
        plot_sweep(sweep, out_dir / "w_h_sweep.png")
    (out_dir / "table_c.md").write_text("\n".join(lines))


def plot_sweep(sweep: list[dict], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    xs = [float(r["variant"].split("=")[1]) for r in sweep]
    ys = [100 * r["score"] for r in sweep]
    err = [[100 * (r["score"] - r["ci_lo"]) for r in sweep],
           [100 * (r["ci_hi"] - r["score"]) for r in sweep]]
    fig, ax = plt.subplots(figsize=(6, 3.5))
    ax.errorbar(xs, ys, yerr=err, marker="o", capsize=3)
    ax.axhline(50, color="grey", lw=0.8, ls="--")
    ax.axvline(DEFAULT_WEIGHTS["reserve"], color="grey", lw=0.8, ls=":")
    ax.set_xlabel("reserve weight w_h")
    ax.set_ylabel("win% vs full eval")
    ax.set_title("Reserve weight sweep (teleport)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def write_best_w_h(summary: list[dict], min_games: int) -> float | None:
    sweep = [r for r in summary if r["experiment"] == "sweep" and r["games"] >= min_games]
    if not sweep:
        return None
    best = max(sweep, key=lambda r: r["score"])
    w_h = float(best["variant"].split("=")[1])
    weights = load_weights()
    weights = {**weights, "reserve": w_h}
    WEIGHTS_PATH.write_text(json.dumps(weights, indent=2) + "\n")
    return w_h


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--games", type=int, default=384, help="games per row (384 is the floor)")
    ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--config", default="standard", choices=sorted(PRESETS))
    ap.add_argument("--move-types", default="teleport,one_step")
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--no-sweep", dest="sweep", action="store_false")
    ap.add_argument("--opening-plies", type=int, default=3)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--write-best", action="store_true",
                    help="write the best swept w_h into v2/agents/weights.json")
    args = ap.parse_args(argv)
    args.move_types = [m for m in args.move_types.split(",") if m]
    args.variants = [v for v in args.variants.split(",") if v]
    for v in args.variants:
        if v not in VARIANTS:
            ap.error(f"unknown variant {v!r}; choose from {', '.join(VARIANTS)}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = out_dir / "eval_ablation_games.csv"
    done = {(r["experiment"], r["move_type"], r["variant"], int(r["game_idx"]))
            for r in read_games(raw)}
    jobs = build_jobs(args, done)
    print(f"{len(jobs)} games to play ({len(done)} already in {raw})", flush=True)

    new_file = not raw.exists()
    with raw.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=GAME_FIELDS)
        if new_file:
            w.writeheader()
        with Pool(args.workers) as pool:
            for i, row in enumerate(pool.imap_unordered(play_one, jobs), 1):
                w.writerow(row)
                fh.flush()
                if i % 50 == 0 or i == len(jobs):
                    print(f"  {i}/{len(jobs)}", flush=True)

    summary = summarise(read_games(raw))
    write_outputs(summary, out_dir)
    print((out_dir / "table_c.md").read_text())
    if args.write_best:
        best = write_best_w_h(summary, min_games=args.games)
        print(f"w_h = {best} written to {WEIGHTS_PATH}" if best is not None
              else "no sweep row has enough games; weights.json unchanged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
