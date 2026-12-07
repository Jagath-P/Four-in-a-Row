"""Table A - the Elo ladder.

Round-robins every agent against every other, fits Elo with bootstrap
confidence intervals, and writes the table as markdown ready to paste into the
report.

The expected shape is random < greedy < minimax:2 ~ alphabeta:2 < alphabeta:3
< alphabeta:4, with minimax:D and alphabeta:D *statistically tied on strength*
and far apart on time. Say that explicitly in the write-up: it is the clean
statement that alpha-beta buys depth, not better play, and most reports muddle
it.

    python -m v2.experiments.exp_ladder --config small --games 384
    python -m v2.experiments.exp_ladder --from-csv results/ladder.csv
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time

from v2.core.config import EXPERIMENT_PRESETS, PRESETS
from v2.experiments.arena import CSV_FIELDS, MIN_GAMES, run_match
from v2.experiments.elo import (bootstrap_ci, fit_elo, fmt_ci, markdown_table,
                                pairwise_table, wilson_ci)

#: The default ladder.
#:
#: minimax:3 is deliberately absent. Plain minimax returns *identical* root
#: values to alpha-beta at the same depth (asserted on 90 positions in
#: test_minimax.py), so it is the same playing strength and would only add a
#: duplicate rung - measured at 20 seconds a game against about 0.1s for
#: alphabeta:3, which worked out at 11+ hours for its pairings alone.
#: minimax:2 stays, and is what supports the "minimax:D and alphabeta:D are
#: statistically tied on strength, and far apart on time" claim. The cost of
#: pruning belongs in Table B (#13), which measures it on a fixed position set
#: where the comparison is clean.
#:
#: mcts:1000 landed with #10 and is now a rung. It is the one agent whose
#: strength is not inherited from `evaluate()`, which is what separates "our
#: search is good" from "our eval is good" - so where it lands on this ladder
#: is the most informative single row in the table. Its own experiment,
#: `exp_mcts.py`, has the equal-time and equal-node comparisons and the
#: uniform-vs-biased playout ablation that a single Elo number cannot show.
DEFAULT_AGENTS = ["random", "greedy", "minimax:2",
                  "alphabeta:2", "alphabeta:3", "alphabeta:4", "mcts:1000"]

OUT_DIR = "results"


def results_from_rows(rows: list[dict]) -> list[tuple[str, str, float]]:
    """CSV rows -> [(spec_a, spec_b, score_for_a)] for the Elo fit."""
    out = []
    for r in rows:
        a_side = 1 if int(r["a_was_p1"]) else 2
        w = str(r["winner"])
        score = 0.5 if w == "0" else (1.0 if int(w) == a_side else 0.0)
        out.append((r["spec_a"], r["spec_b"], score))
    return out


def per_agent_stats(rows: list[dict]) -> dict[str, dict]:
    """Mean nodes/move, s/move and game length, per agent, from whichever side
    it played in each game."""
    acc: dict[str, dict] = {}
    for r in rows:
        for spec, side in ((r["spec_a"], "p1" if int(r["a_was_p1"]) else "p2"),
                           (r["spec_b"], "p2" if int(r["a_was_p1"]) else "p1")):
            d = acc.setdefault(spec, {"nodes": 0.0, "time": 0.0,
                                      "plies": 0, "games": 0})
            d["nodes"] += float(r[f"mean_nodes_{side}"])
            d["time"] += float(r[f"mean_time_{side}"])
            d["plies"] += int(r["plies"])
            d["games"] += 1
    for d in acc.values():
        g = max(1, d["games"])
        d["nodes"] /= g
        d["time"] /= g
        d["plies"] /= g
    return acc


def build_table(rows: list[dict], agents: list[str], n_boot: int = 400) -> tuple[str, list[dict]]:
    results = results_from_rows(rows)
    elo = fit_elo(results)
    ci = bootstrap_ci(results, n_boot=n_boot)
    pair = pairwise_table(results)
    stats = per_agent_stats(rows)

    present = [a for a in agents if a in elo]
    opponents = [o for o in ("random", "greedy", "alphabeta:2") if o in elo]

    def cell(a: str, o: str) -> str:
        if a == o:
            return "-"
        if (a, o) not in pair:
            return "n/a"
        score, n = pair[(a, o)]
        lo, hi = wilson_ci(score, n)
        return f"{score / n:.1%} ({lo:.0%}-{hi:.0%})"

    table_rows = []
    for a in sorted(present, key=lambda x: -elo[x]):
        lo, hi = ci.get(a, (elo[a], elo[a]))
        st = stats.get(a, {})
        row = {
            "agent": f"`{a}`",
            "elo": f"{elo[a]:+.0f}",
            "ci": fmt_ci(lo, hi),
            "nodes": f"{st.get('nodes', 0):,.0f}",
            "time": f"{st.get('time', 0) * 1000:,.1f}",
            "plies": f"{st.get('plies', 0):.1f}",
            # numeric copies so the plot and the report do not have to
            # re-parse the formatted strings
            "elo_value": round(elo[a], 1),
            "ci_lo": round(lo, 1),
            "ci_hi": round(hi, 1),
        }
        for o in opponents:
            row[f"vs_{o}"] = cell(a, o)
        table_rows.append(row)

    columns = ["agent", "elo", "ci"] + [f"vs_{o}" for o in opponents] + \
              ["nodes", "time", "plies"]
    # the markdown shows `columns`; the CSV keeps the numeric fields too
    headers = ["Agent", "Elo", "95% CI"] + [f"vs `{o}`" for o in opponents] + \
              ["nodes/move", "ms/move", "avg plies"]
    align = {c: ("r" if c in ("elo", "nodes", "time", "plies") else "l")
             for c in columns}
    return markdown_table(table_rows, columns, headers, align), table_rows


def plot(table_rows: list[dict], path: str) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed, skipping the plot", file=sys.stderr)
        return
    ordered = table_rows[::-1]
    names = [r["agent"].strip("`") for r in ordered]
    elo = [r["elo_value"] for r in ordered]
    los = [r["elo_value"] - r["ci_lo"] for r in ordered]
    his = [r["ci_hi"] - r["elo_value"] for r in ordered]
    fig, ax = plt.subplots(figsize=(7, 0.5 * len(names) + 1.6))
    ax.errorbar(elo, range(len(names)), xerr=[los, his], fmt="o",
                capsize=4, color="#1f4e79")
    ax.set_yticks(range(len(names)), names)
    ax.set_xlabel("Elo (random = 0)")
    ax.set_title("Table A: agent ladder, 95% bootstrap CI")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    print(f"wrote {path}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Table A - the Elo ladder.")
    ap.add_argument("--agents", default=",".join(DEFAULT_AGENTS))
    ap.add_argument("--games", type=int, default=MIN_GAMES,
                    help="games per pairing")
    ap.add_argument("--config", default="small", choices=sorted(PRESETS))
    ap.add_argument("--opening-plies", type=int, default=3)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--csv", default=None, help="raw games CSV (default <out>/ladder.csv)")
    ap.add_argument("--from-csv", default=None,
                    help="rebuild the table from an existing CSV, run no games")
    ap.add_argument("--n-boot", type=int, default=400)
    args = ap.parse_args(argv)

    agents = [a.strip() for a in args.agents.split(",") if a.strip()]
    os.makedirs(args.out_dir, exist_ok=True)
    csv_path = args.csv or os.path.join(args.out_dir, "ladder.csv")

    if args.from_csv:
        with open(args.from_csv) as fh:
            rows = list(csv.DictReader(fh))
        agents = agents or sorted({r["spec_a"] for r in rows})
        print(f"{len(rows)} games from {args.from_csv}")
    else:
        if args.games < MIN_GAMES:
            print(f"warning: {args.games} games per pairing cannot support a "
                  f"claim; {MIN_GAMES} is the floor", file=sys.stderr)
        if args.config not in EXPERIMENT_PRESETS:
            print(f"warning: '{args.config}' is not an experiment preset",
                  file=sys.stderr)
        pairings = [(a, b) for i, a in enumerate(agents) for b in agents[i + 1:]]
        total = len(pairings) * args.games
        print(f"{len(agents)} agents, {len(pairings)} pairings, "
              f"{args.games} games each = {total:,} games on '{args.config}'")
        rows, t0 = [], time.perf_counter()
        for i, (a, b) in enumerate(pairings, 1):
            print(f"[{i}/{len(pairings)}] {a} vs {b}", file=sys.stderr)
            rows += run_match(a, b, PRESETS[args.config], args.games,
                              seed=args.seed + i, workers=args.workers,
                              opening_plies=args.opening_plies,
                              out_csv=csv_path, config_name=args.config)
        print(f"{len(rows):,} games in {time.perf_counter() - t0:.0f}s "
              f"-> {csv_path}")

    md, table_rows = build_table(rows, agents, n_boot=args.n_boot)
    header = (f"# Table A - agent ladder\n\n"
              f"{len(rows):,} games, colours swapped, "
              f"{args.opening_plies} random opening plies. "
              f"Elo anchored at `random` = 0, 95% CI by bootstrap over games.\n\n")
    md_path = os.path.join(args.out_dir, "table_a.md")
    with open(md_path, "w") as fh:
        fh.write(header + md + "\n")
    tsv_path = os.path.join(args.out_dir, "table_a.csv")
    with open(tsv_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table_rows[0]))
        w.writeheader()
        w.writerows(table_rows)
    print(f"\n{md}\n")
    print(f"wrote {md_path} and {tsv_path}")
    plot(table_rows, os.path.join(args.out_dir, "table_a.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
