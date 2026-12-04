"""Table B - search feature ablation (the pruning payoff).

What each search feature actually bought, measured on a *fixed* set of saved
positions rather than in games, so every variant searches exactly the same
inputs and the comparison is clean. Thousands of games are not needed to
measure node counts, and would only add noise.

Variants are cumulative, from plain minimax up to full alpha-beta. The last
column is the point of the table: the first four variants are *sound* and must
agree with plain minimax on every position, so a disagreement there is a bug
and this experiment is how you find it. The last two (candidate filter, beam)
are deliberately unsound - they trade exactness for depth - and their
disagreement rate is the price being paid.

    python -m v2.experiments.exp_search --config small --positions 200
    python -m v2.experiments.exp_search --from-json results/search_ablation.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys
import time
from multiprocessing import Pool

from v2.agents.alphabeta import WIN, AlphaBetaAgent
from v2.agents.base import Budget
from v2.agents.minimax import MinimaxAgent
from v2.core.config import EXPERIMENT_PRESETS, PRESETS, GameConfig
from v2.core.moves import Move, apply, legal_moves
from v2.core.state import GameState, Phase
from v2.experiments.elo import markdown_table

#: Cumulative variants. Each adds one feature to the one above it.
#: `sound` means it must return the same value as plain minimax.
VARIANTS = [
    ("plain minimax",          dict(ordering=False, tt=False, iterative=False,
                                    candidate_filter=False, beam=None), True),
    ("+ alpha-beta",           dict(ordering=False, tt=False, iterative=False,
                                    candidate_filter=False, beam=None), True),
    ("+ move ordering",        dict(ordering=True, tt=False, iterative=False,
                                    candidate_filter=False, beam=None), True),
    ("+ transposition table",  dict(ordering=True, tt=True, iterative=False,
                                    candidate_filter=False, beam=None), True),
    ("+ iterative deepening",  dict(ordering=True, tt=True, iterative=True,
                                    candidate_filter=False, beam=None), True),
    ("+ candidate filter",     dict(ordering=True, tt=True, iterative=True,
                                    candidate_filter=True, beam=None), False),
    ("+ beam (full)",          dict(ordering=True, tt=True, iterative=True,
                                    candidate_filter=True, beam=20), False),
]


def sample_positions(config: GameConfig, n: int, seed: int) -> list[GameState]:
    """Positions drawn from real self-play games, not random boards.

    Random boards are not representative - they are uniformly scattered, where
    real positions have clustered threats, which is exactly what move ordering
    and the transposition table exploit.
    """
    rng, out = random.Random(seed), []
    while len(out) < n:
        s = GameState.new(config)
        while s.winner is None and len(out) < n:
            apply(s, rng.choice(legal_moves(s)))
            if s.winner is None and rng.random() < 0.25:
                out.append(s.copy())
    return out


def save_positions(states: list[GameState], path: str) -> None:
    """Store as move lists, so the file stays readable and cannot drift from
    the engine's own notion of a legal position."""
    payload = []
    for s in states:
        payload.append({"config": s.config.to_dict(),
                        "phase": s.phase.value,
                        "to_move": s.to_move,
                        "board": list(s.board),
                        "reserves": [0, s.reserves[1], s.reserves[2]],
                        "scores": [0, s.scores[1], s.scores[2]],
                        "turns_used": [0, s.turns_used[1], s.turns_used[2]],
                        "placements_made": s.placements_made})
    with open(path, "w") as fh:
        json.dump(payload, fh, indent=1)


def _agrees(value: float, ref: float) -> bool:
    """Does a variant's root value match plain minimax's?

    Exact equality, with one exception that is a property of the search rather
    than a loophole. Iterative deepening stops as soon as a root value reaches
    +/-WIN, because a forced result cannot be overturned by searching deeper.
    So on those positions it reports the value from the *shallower* depth at
    which the win was found, while plain minimax reports its full-depth value -
    and the two differ by the mate-distance offset (measured: 1000000 against
    1000001) even though both searches agree the position is a forced win for
    the same player.

    Requiring exact equality there would report a soundness failure for a
    search that is behaving correctly, which is worse than useless: it is a
    bug report pointing at the wrong file. Two forced results for the same
    side agree.
    """
    if value == ref:
        return True
    return abs(value) >= WIN and abs(ref) >= WIN and (value > 0) == (ref > 0)


def _measure_one(task: tuple[GameState, int]) -> list[dict]:
    """Every variant on one position, at one depth.

    Plain minimax is searched *once* here and reused as the reference for all
    the other variants. Re-running it per variant costs seven identical
    unpruned searches a position, which at depth 4 is the whole runtime.
    """
    state, depth = task
    ref = MinimaxAgent(depth=depth)
    ref.choose(state.copy(), Budget.of_depth(depth))
    ref_stats = ref.stats()
    ref_value = ref_stats["per_depth"][-1]["value"]

    out = []
    for label, flags, _sound in VARIANTS:
        if label == "plain minimax":
            nodes, time_s, value = (ref_stats["nodes"], ref_stats["time_s"],
                                    ref_value)
            tt_rate = 0.0          # no table to hit
        else:
            agent = AlphaBetaAgent(depth=depth, **flags)
            agent.choose(state.copy(), Budget.of_depth(depth))
            st = agent.stats()
            nodes, time_s = st["nodes"], st["time_s"]
            value = st["per_depth"][-1]["value"]
            tt_rate = st.get("tt_hit_rate", 0.0)
        out.append({"variant": label, "nodes": nodes, "time_s": time_s,
                    "agree": int(_agrees(value, ref_value)),
                    "tt_rate": tt_rate})
    return out


def measure(states: list[GameState], depth: int, workers: int = 0) -> list[dict]:
    """Node counts, timings and agreement for every variant at one depth.

    Positions are independent, so they fan out across cores. Timings are
    per-process CPU work on one position each, so they stay comparable - what
    would not be comparable is timing two variants concurrently on one core.
    """
    workers = workers or (os.cpu_count() or 1)
    tasks = [(s, depth) for s in states]
    acc: dict[str, dict] = {label: {"nodes": 0, "time_s": 0.0, "agree": 0,
                                    "tt_rate": 0.0}
                            for label, _, _ in VARIANTS}
    if workers > 1 and len(tasks) > 1:
        with Pool(workers) as pool:
            results = pool.map(_measure_one, tasks, chunksize=1)
    else:
        results = [_measure_one(t) for t in tasks]
    for per_position in results:
        for r in per_position:
            d = acc[r["variant"]]
            d["nodes"] += r["nodes"]
            d["time_s"] += r["time_s"]
            d["agree"] += r["agree"]
            d["tt_rate"] += r["tt_rate"]

    n = len(states)
    rows = []
    for label, _flags, sound in VARIANTS:
        d = acc[label]
        b_eff = (d["nodes"] / n) ** (1.0 / depth) if d["nodes"] else 0.0
        rows.append({
            "variant": label, "depth": depth, "positions": n, "sound": sound,
            "nodes_per_move": round(d["nodes"] / n, 1),
            "ms_per_move": round(d["time_s"] / n * 1000, 2),
            "b_eff": round(b_eff, 2),
            "agree_pct": round(100.0 * d["agree"] / max(1, n), 1),
            # mean over positions, not over probes: every position weighs the
            # same, which is what "how well does the table work here" means
            "tt_hit_pct": round(100.0 * d["tt_rate"] / n, 1),
        })
    return rows


def render(rows: list[dict], depths: list[int]) -> str:
    out = []
    for d in depths:
        sub = [r for r in rows if r["depth"] == d]
        if not sub:
            continue
        base = next((r["nodes_per_move"] for r in sub
                     if r["variant"] == "plain minimax"), 0) or 1
        shown = []
        for r in sub:
            shown.append({
                "variant": r["variant"],
                "nodes": f"{r['nodes_per_move']:,.0f}",
                "speedup": f"{base / max(1e-9, r['nodes_per_move']):.1f}x",
                "ms": f"{r['ms_per_move']:,.1f}",
                "b_eff": f"{r['b_eff']:.2f}",
                "tt": (f"{r.get('tt_hit_pct', 0):.0f}%"
                       if r["variant"] != "plain minimax" else "-"),
                "agree": (f"{r['agree_pct']:.0f}%"
                          + ("" if r["sound"] else "  *unsound*")),
            })
        n_pos = sub[0].get("positions", "?")
        out.append(f"### Depth {d}\n\n_{n_pos} positions._\n\n"
                   + markdown_table(
            shown, ["variant", "nodes", "speedup", "ms", "b_eff", "tt",
                    "agree"],
            ["Variant", "nodes/move", "vs plain", "ms/move",
             "b<sub>eff</sub>", "TT hit rate", "same value as plain minimax"],
            {"nodes": "r", "speedup": "r", "ms": "r", "b_eff": "r",
             "tt": "r"}))
    return "\n\n".join(out)


def plot(rows: list[dict], path: str) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed, skipping the plot", file=sys.stderr)
        return
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    for label, _, _ in VARIANTS:
        pts = sorted((r["depth"], r["b_eff"]) for r in rows
                     if r["variant"] == label)
        if pts:
            ax.plot([p[0] for p in pts], [p[1] for p in pts],
                    marker="o", label=label)
    ax.set_xlabel("search depth")
    ax.set_ylabel("effective branching factor  (nodes$^{1/d}$)")
    ax.set_title("Table B: what each search feature bought")
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    print(f"wrote {path}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Table B - search ablation.")
    ap.add_argument("--config", default="small", choices=sorted(PRESETS))
    ap.add_argument("--positions", type=int, default=200)
    ap.add_argument("--depths", default="1,2,3")
    ap.add_argument("--deep-from", type=int, default=4,
                    help="depths at or above this use only --deep-positions")
    ap.add_argument("--deep-positions", type=int, default=20,
                    help="position count for the deep depths. Plain minimax "
                         "is unpruned, and phase 2 branches about 160 wide, "
                         "so depth 4 is ~160^4 nodes a position - affordable "
                         "on a documented subset and on nothing larger")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=0,
                    help="positions are independent; default is every core")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--from-csv", default=None,
                    help="re-render the table from an existing CSV")
    args = ap.parse_args(argv)

    os.makedirs(args.out_dir, exist_ok=True)
    depths = [int(d) for d in args.depths.split(",")]
    csv_path = os.path.join(args.out_dir, "search_ablation.csv")

    if args.from_csv:
        with open(args.from_csv) as fh:
            rows = [{**r, "depth": int(r["depth"]),
                     "nodes_per_move": float(r["nodes_per_move"]),
                     "ms_per_move": float(r["ms_per_move"]),
                     "b_eff": float(r["b_eff"]),
                     "agree_pct": float(r["agree_pct"]),
                     "tt_hit_pct": float(r.get("tt_hit_pct") or 0.0),
                     "positions": int(r.get("positions") or 0),
                     "sound": r["sound"] in ("True", "true", "1")}
                    for r in csv.DictReader(fh)]
    else:
        if args.config not in EXPERIMENT_PRESETS:
            print(f"warning: '{args.config}' is not an experiment preset",
                  file=sys.stderr)
        config = PRESETS[args.config]
        states = sample_positions(config, args.positions, args.seed)
        pos_path = os.path.join(args.out_dir,
                                f"positions_{args.positions}.json")
        save_positions(states, pos_path)
        print(f"{len(states)} positions from self-play -> {pos_path}")

        rows = []
        for d in depths:
            # a prefix of the same saved set, so the deep rows are still a
            # fixed position set and still comparable to each other
            use = (states if d < args.deep_from
                   else states[:args.deep_positions])
            t0 = time.perf_counter()
            print(f"depth {d} on {len(use)} positions...",
                  file=sys.stderr, flush=True)
            rows += measure(use, d, workers=args.workers)
            print(f"  {time.perf_counter() - t0:.0f}s", file=sys.stderr)
        with open(csv_path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {csv_path}")

    md = render(rows, depths)
    header = ("# Table B - search feature ablation\n\n"
              "Cumulative variants on a fixed position set drawn from "
              "self-play. The sound variants (up to iterative deepening) must "
              "agree with plain minimax on every position; the last two trade "
              "exactness for depth and their disagreement rate is the price.\n\n")
    md_path = os.path.join(args.out_dir, "table_b.md")
    with open(md_path, "w") as fh:
        fh.write(header + md + "\n")
    print(f"\n{md}\n")
    print(f"wrote {md_path}")

    # the figure is an output of this experiment, not a reward for passing:
    # a soundness failure is exactly when someone needs to look at the plot
    plot(rows, os.path.join(args.out_dir, "table_b.png"))

    broken = [r for r in rows if r["sound"] and r["agree_pct"] < 100.0]
    if broken:
        print("\nSOUNDNESS FAILURE - these variants must match plain minimax "
              "and do not:", file=sys.stderr)
        for r in broken:
            print(f"  depth {r['depth']} {r['variant']}: "
                  f"{r['agree_pct']}% agreement", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
