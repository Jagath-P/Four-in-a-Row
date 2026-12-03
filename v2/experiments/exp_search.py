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

from v2.agents.alphabeta import AlphaBetaAgent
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


def measure(states: list[GameState], depth: int) -> list[dict]:
    rows = []
    for label, flags, sound in VARIANTS:
        nodes = time_s = agree = compared = 0
        for s in states:
            ref = MinimaxAgent(depth=depth)
            ref_move = ref.choose(s.copy(), Budget.of_depth(depth))
            ref_value = ref.stats()["per_depth"][-1]["value"]

            if label == "plain minimax":
                agent, value, move = ref, ref_value, ref_move
                nodes += ref.stats()["nodes"]
                time_s += ref.stats()["time_s"]
            else:
                agent = AlphaBetaAgent(depth=depth, **flags)
                move = agent.choose(s.copy(), Budget.of_depth(depth))
                st = agent.stats()
                value = st["per_depth"][-1]["value"]
                nodes += st["nodes"]
                time_s += st["time_s"]
            compared += 1
            agree += (value == ref_value)

        n = len(states)
        b_eff = (nodes / n) ** (1.0 / depth) if nodes else 0.0
        rows.append({
            "variant": label, "depth": depth, "positions": n, "sound": sound,
            "nodes_per_move": round(nodes / n, 1),
            "ms_per_move": round(time_s / n * 1000, 2),
            "b_eff": round(b_eff, 2),
            "agree_pct": round(100.0 * agree / max(1, compared), 1),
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
                "agree": (f"{r['agree_pct']:.0f}%"
                          + ("" if r["sound"] else "  *unsound*")),
            })
        out.append(f"### Depth {d}\n\n" + markdown_table(
            shown, ["variant", "nodes", "speedup", "ms", "b_eff", "agree"],
            ["Variant", "nodes/move", "vs plain", "ms/move",
             "b<sub>eff</sub>", "same value as plain minimax"],
            {"nodes": "r", "speedup": "r", "ms": "r", "b_eff": "r"}))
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
    ap.add_argument("--seed", type=int, default=0)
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
            t0 = time.perf_counter()
            print(f"depth {d}...", file=sys.stderr, flush=True)
            rows += measure(states, d)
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

    broken = [r for r in rows if r["sound"] and r["agree_pct"] < 100.0]
    if broken:
        print("\nSOUNDNESS FAILURE - these variants must match plain minimax "
              "and do not:", file=sys.stderr)
        for r in broken:
            print(f"  depth {r['depth']} {r['variant']}: "
                  f"{r['agree_pct']}% agreement", file=sys.stderr)
        return 1
    plot(rows, os.path.join(args.out_dir, "table_b.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
