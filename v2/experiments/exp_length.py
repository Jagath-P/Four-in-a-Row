"""#17: game length, and whether M = 50 was the right guess.

M caps how many phase-2 turns each player gets. It was picked by eye, and it
controls two things at once: how often a game ends in an anticlimactic cap-out
rather than on points, and how long every other experiment in the repo takes to
run. This measures both as a function of M.

**A note on method.** The issue asks for this "by replaying with M in {20, 30,
50, 80, 150}", and that is not sound. M is part of the state and part of the
Zobrist key precisely because the same board is a different position depending
on how many turns remain, so a game recorded under M = 50 is not the game the
same agents would have played under M = 20 - near the cap they would have
played differently, and near the cap is exactly where this measurement lives.
Truncating a recorded game at a smaller M would answer "how far had this game
got by then", which is a different and much less interesting question. So each
M is played out, not replayed. It is affordable: these are `greedy` games.

`move_type` is a dimension and not a detail. Table D found 29.9% of `one_step`
games ending on the cap against 0.3% under teleport, which is a 100x difference
in the thing being measured here - a sweep that held the move rule at its
default would conclude M is fine and be answering a question nobody asked.

What comes out, per (config, move type, agent, M):

* the distribution of game length in plies - mean, median, p90, max
* `%` ending on points vs `%` ending at the cap, and `%` drawn
* how long until the first point is scored, which is the other half of the
  question: a long phase 2 before anything happens is its own problem
* a recommended M, by the rule in the issue: the cap should decide under 10% of
  games, and subject to that, smaller is better because everything downstream
  pays for it

    python -m v2.experiments.exp_length --games 384
    python -m v2.experiments.exp_length --from-csv results/game_length_games.csv
"""
from __future__ import annotations

import argparse
import csv
import os
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass, replace
from multiprocessing import Pool
from pathlib import Path

from v2.agents.base import Budget, parse_spec
from v2.core.config import EXPERIMENT_PRESETS, PRESETS, MoveType
from v2.core.referee import play_game
from v2.experiments.arena import MIN_GAMES
from v2.experiments.elo import markdown_table, wilson_ci

DEFAULT_M_VALUES = [20, 30, 50, 80, 150]
DEFAULT_AGENTS = ["greedy"]
DEFAULT_CONFIGS = ["small", "standard"]
DEFAULT_MOVE_TYPES = ["teleport", "one_step"]

MOVE_TYPES = {m.value: m for m in MoveType}

#: The issue's target: above this, the turn cap rather than the rules is
#: deciding games, and the rules need a push towards faster scoring.
CAP_TARGET = 0.10

RAW_FIELDS = (
    "config_name", "agent", "M", "seed", "N", "K", "P", "S",
    "opening", "move_type", "drop_rule",
    "winner", "score_p1", "score_p2", "plies",
    "phase2_turns_p1", "phase2_turns_p2", "terminal_reason",
    "first_scorer", "first_score_ply",
)

SUMMARY_FIELDS = (
    "config_name", "move_type", "agent", "M", "games",
    "mean_plies", "median_plies", "p90_plies", "max_plies",
    "mean_phase2_turns",
    "pct_points", "pct_cap", "cap_ci_lo", "cap_ci_hi", "pct_draw",
    "pct_never_scored", "mean_first_score_ply", "median_first_score_ply",
)


@dataclass(frozen=True)
class Job:
    config_name: str
    move_type: str
    agent: str
    M: int
    seed: int
    opening_plies: int
    depth: int | None


def _percentile(xs: list[float], q: float) -> float:
    """Nearest-rank percentile. `statistics.quantiles` needs n >= 2 and
    interpolates, which is more than this needs."""
    if not xs:
        return 0.0
    s = sorted(xs)
    i = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return float(s[i])


def _play(job: Job) -> dict:
    cfg = replace(PRESETS[job.config_name], M=job.M,
                  move_type=MOVE_TYPES[job.move_type])
    a = parse_spec(job.agent, seed=job.seed * 2)
    b = parse_spec(job.agent, seed=job.seed * 2 + 1)
    budget = Budget.of_depth(job.depth) if job.depth else Budget()
    r = play_game(a, b, cfg, seed=job.seed,
                  random_opening_plies=job.opening_plies, budget=budget)
    first = r.score_events[0][0] if r.score_events else ""
    return {
        "config_name": job.config_name, "agent": job.agent, "M": job.M,
        "seed": job.seed,
        "N": cfg.N, "K": cfg.K, "P": cfg.P, "S": cfg.S,
        "opening": cfg.opening.value, "move_type": cfg.move_type.value,
        "drop_rule": cfg.drop_rule.value,
        "winner": r.winner,
        "score_p1": r.final_scores[1], "score_p2": r.final_scores[2],
        "plies": r.plies,
        "phase2_turns_p1": r.phase2_turns[1],
        "phase2_turns_p2": r.phase2_turns[2],
        "terminal_reason": r.terminal_reason,
        "first_scorer": r.first_scorer if r.first_scorer is not None else "",
        "first_score_ply": first,
    }


def read_rows(paths) -> list[dict]:
    rows: list[dict] = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            raise FileNotFoundError(f"CSV not found: {path}")
        with path.open(newline="") as fh:
            rows.extend(csv.DictReader(fh))
    return rows


def _key(row: dict) -> tuple[str, str, str, int]:
    return (row["config_name"], row["move_type"], row["agent"], int(row["M"]))


def run_grid(args: argparse.Namespace, raw_csv: Path) -> list[dict]:
    """Play every (config, move type, agent, M) cell not already complete."""
    have: dict[tuple[str, str, str, int], int] = defaultdict(int)
    if raw_csv.exists():
        for r in read_rows([raw_csv]):
            have[_key(r)] += 1

    raw_csv.parent.mkdir(parents=True, exist_ok=True)
    fresh = not raw_csv.exists() or raw_csv.stat().st_size == 0
    fh = raw_csv.open("a", newline="")
    writer = csv.DictWriter(fh, fieldnames=RAW_FIELDS)
    if fresh:
        writer.writeheader()

    cell = 0
    try:
        for config_name in args.configs:
            for mt in args.move_types:
                for agent in args.agents:
                    for m in args.m_values:
                        cell += 1
                        label = f"{config_name}/{mt}/{agent}/M={m}"
                        done = have[(config_name, mt, agent, m)]
                        if done >= args.games:
                            print(f"  {label}: {done} games on disk, skipping",
                                  file=sys.stderr)
                            continue
                        jobs = [Job(config_name, mt, agent, m,
                                    seed=args.seed + cell * 1_000_003 + i,
                                    opening_plies=args.opening_plies,
                                    depth=args.depth)
                                for i in range(done, args.games)]
                        with Pool(args.workers) as pool:
                            for i, row in enumerate(
                                    pool.imap_unordered(_play, jobs,
                                                        chunksize=4), 1):
                                writer.writerow(row)
                                fh.flush()
                                if i % 64 == 0 or i == len(jobs):
                                    print(f"\r  {label} {i}/{len(jobs)}",
                                          end="", file=sys.stderr, flush=True)
                        print(file=sys.stderr)
    finally:
        fh.close()
    return read_rows([raw_csv])


def summarise(rows: list[dict]) -> list[dict]:
    """One row per (config, move type, agent, M)."""
    groups: dict[tuple[str, str, str, int], list[dict]] = defaultdict(list)
    for r in rows:
        groups[_key(r)].append(r)

    out = []
    for key in sorted(groups):
        config_name, move_type, agent, m = key
        g = groups[key]
        n = len(g)
        plies = [int(r["plies"]) for r in g]
        turns = [max(int(r["phase2_turns_p1"]), int(r["phase2_turns_p2"]))
                 for r in g]
        caps = sum(1 for r in g if r["terminal_reason"] == "cap")
        draws = sum(1 for r in g if str(r["winner"]) == "0")
        firsts = [int(r["first_score_ply"]) for r in g if r["first_score_ply"]]
        lo, hi = wilson_ci(caps, n) if n else (0.0, 1.0)
        out.append({
            "config_name": config_name, "move_type": move_type,
            "agent": agent, "M": m, "games": n,
            "mean_plies": statistics.fmean(plies) if plies else 0.0,
            "median_plies": _percentile(plies, 0.5),
            "p90_plies": _percentile(plies, 0.9),
            "max_plies": max(plies) if plies else 0,
            "mean_phase2_turns": statistics.fmean(turns) if turns else 0.0,
            "pct_points": (n - caps) / n if n else 0.0,
            "pct_cap": caps / n if n else 0.0,
            "cap_ci_lo": lo, "cap_ci_hi": hi,
            "pct_draw": draws / n if n else 0.0,
            "pct_never_scored": (n - len(firsts)) / n if n else 0.0,
            "mean_first_score_ply": statistics.fmean(firsts) if firsts else 0.0,
            "median_first_score_ply": _percentile(firsts, 0.5),
        })
    return out


def recommend(summary: list[dict],
              target: float = CAP_TARGET) -> dict[tuple[str, str, str], dict]:
    """Smallest M whose cap rate is under `target`, per (config, move, agent).

    Smallest rather than largest because every other experiment in the repo
    pays for M: a cap that never binds costs nothing in correctness and
    everything in CPU. If no M clears the target, the largest tested is
    reported with `clears=False`, which is itself the finding - the rules, not
    the cap, would need changing.
    """
    by_key: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for r in summary:
        by_key[(r["config_name"], r["move_type"], r["agent"])].append(r)
    out = {}
    for key, rows in by_key.items():
        rows = sorted(rows, key=lambda r: r["M"])
        ok = [r for r in rows if r["pct_cap"] < target]
        pick = ok[0] if ok else rows[-1]
        out[key] = {**pick, "clears": bool(ok)}
    return out


def write_csv(rows: list[dict], fields, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            row = {k: (f"{v:.4f}" if isinstance(v, float) else v)
                   for k, v in r.items()}
            w.writerow(row)


def plot(rows: list[dict], summary: list[dict], path: Path,
         default_m: int = 50) -> None:
    """Top row: the length histogram per config at the shipped M. Bottom row:
    cap rate and mean length against M, which is the trade-off being made."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed, skipping plot", file=sys.stderr)
        return
    panels = sorted({(r["config_name"], r["move_type"]) for r in summary})
    if not panels:
        return

    fig, axes = plt.subplots(2, len(panels), squeeze=False,
                             figsize=(5.2 * len(panels), 7.2))
    for j, (cname, mt) in enumerate(panels):
        label = f"{cname} / {mt}"
        ax = axes[0][j]
        plies = [int(r["plies"]) for r in rows
                 if r["config_name"] == cname and r["move_type"] == mt
                 and int(r["M"]) == default_m]
        if plies:
            ax.hist(plies, bins=30, color="#1f4e79", alpha=0.85)
            ax.axvline(statistics.fmean(plies), color="#c55a11", ls="--", lw=1.4,
                       label=f"mean {statistics.fmean(plies):.0f}")
            ax.legend(frameon=False, fontsize=9)
        ax.set_title(f"{label}: game length at M={default_m}")
        ax.set_xlabel("plies")
        ax.set_ylabel("games")
        ax.grid(axis="y", alpha=0.25)

        ax = axes[1][j]
        srows = sorted((r for r in summary if r["config_name"] == cname
                        and r["move_type"] == mt), key=lambda r: r["M"])
        ms = [r["M"] for r in srows]
        cap = [100 * r["pct_cap"] for r in srows]
        lo = [100 * (r["pct_cap"] - r["cap_ci_lo"]) for r in srows]
        hi = [100 * (r["cap_ci_hi"] - r["pct_cap"]) for r in srows]
        ax.errorbar(ms, cap, yerr=[lo, hi], color="#c55a11", marker="s",
                    capsize=3, lw=1.6, label="ended at the cap")
        ax.axhline(100 * CAP_TARGET, color="grey", ls=":", lw=1.1,
                   label=f"{100 * CAP_TARGET:.0f}% target")
        ax.set_xlabel("turn cap M")
        ax.set_ylabel("% of games ended by the cap")
        ax.set_ylim(-3, 105)
        ax.grid(alpha=0.25)
        ax2 = ax.twinx()
        ax2.plot(ms, [r["mean_plies"] for r in srows], color="#1f4e79",
                 marker="o", lw=1.6, ls="--", label="mean plies")
        ax2.set_ylabel("mean game length (plies)")
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, frameon=False, fontsize=9, loc="center right")
        ax.set_title(f"{label}: what M buys and costs")

    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def format_report(summary: list[dict], recs: dict, agents: list[str]) -> str:
    table = markdown_table(
        [{
            "config": f"`{r['config_name']}`",
            "move": f"`{r['move_type']}`",
            "agent": f"`{r['agent']}`",
            "M": str(r["M"]),
            "games": str(r["games"]),
            "plies": f"{r['mean_plies']:.1f} / {r['median_plies']:.0f} / "
                     f"{r['p90_plies']:.0f} / {r['max_plies']}",
            "points": f"{100 * r['pct_points']:.1f}%",
            "cap": f"{100 * r['pct_cap']:.1f}% "
                   f"({100 * r['cap_ci_lo']:.0f}-{100 * r['cap_ci_hi']:.0f}%)",
            "draw": f"{100 * r['pct_draw']:.1f}%",
            "first": (f"{r['mean_first_score_ply']:.1f}"
                      if r["mean_first_score_ply"] else "-"),
            "never": f"{100 * r['pct_never_scored']:.1f}%",
        } for r in summary],
        ["config", "move", "agent", "M", "games", "plies", "points", "cap",
         "draw", "first", "never"],
        ["Config", "Move type", "Agent", "M", "Games",
         "Plies mean/med/p90/max", "Ended on points",
         "Ended at cap (95% CI)", "Draws", "First point at ply",
         "Never scored"],
        {k: "r" for k in ("M", "games", "plies", "points", "cap", "draw",
                          "first", "never")},
    )

    lines = [
        "# Game length and the turn cap (#17)",
        "",
        f"Mirror matches, colours irrelevant (both sides are the same agent), "
        f"3 random opening plies, every M played out rather than replayed. "
        f"Agents: {', '.join(f'`{a}`' for a in agents)}.",
        "",
        table,
        "",
        "## Recommended M",
        "",
        f"The rule from the issue: the cap should decide under "
        f"{100 * CAP_TARGET:.0f}% of games, and subject to that, smaller M is "
        f"better because every experiment in the repo pays for it.",
        "",
    ]
    for (cname, mt, agent), r in sorted(recs.items()):
        who = f"`{cname}` / `{mt}` / `{agent}`"
        if r["clears"]:
            lines.append(
                f"- **{who}: M = {r['M']}** - "
                f"{100 * r['pct_cap']:.1f}% of games end at the cap "
                f"({100 * r['cap_ci_lo']:.0f}-{100 * r['cap_ci_hi']:.0f}%), "
                f"{100 * r['pct_draw']:.1f}% drawn, mean length "
                f"{r['mean_plies']:.0f} plies.")
        else:
            lines.append(
                f"- **{who}: no tested M clears the target.** Even at "
                f"M = {r['M']} the cap ends {100 * r['pct_cap']:.1f}% of "
                f"games. Raising M further is treating the symptom: at this "
                f"point the game is decided by a timer, and the rules need a "
                f"push towards faster scoring - a smaller S, or the catch-up "
                f"drop from #30.")

    at_50 = [r for r in summary if r["M"] == 50]
    if at_50:
        lines += ["", "## Was M = 50 the right guess?", ""]
        for r in sorted(at_50, key=lambda r: (r["config_name"],
                                              r["move_type"])):
            verdict = "yes" if r["pct_cap"] < CAP_TARGET else "no"
            lines.append(
                f"- `{r['config_name']}` / `{r['move_type']}`: {verdict}. At "
                f"M = 50 the cap ends {100 * r['pct_cap']:.1f}% of games and "
                f"the mean game is {r['mean_plies']:.0f} plies, against a cap "
                f"that allows {2 * r['M']} phase-2 plies alone.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--games", type=int, default=MIN_GAMES,
                    help="games per (config, agent, M) cell")
    ap.add_argument("--configs", default=",".join(DEFAULT_CONFIGS))
    ap.add_argument("--agents", default=",".join(DEFAULT_AGENTS))
    ap.add_argument("--move-types", default=",".join(DEFAULT_MOVE_TYPES))
    ap.add_argument("--m-values", default=",".join(str(m) for m in DEFAULT_M_VALUES))
    ap.add_argument("--depth", type=int, default=None,
                    help="search depth budget, for search agents")
    ap.add_argument("--opening-plies", type=int, default=3)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--from-csv", nargs="+", default=None,
                    help="rebuild the tables from raw CSV(s), playing nothing")
    args = ap.parse_args(argv)

    args.configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    args.agents = [a.strip() for a in args.agents.split(",") if a.strip()]
    args.move_types = [m.strip() for m in args.move_types.split(",")
                       if m.strip()]
    for m in args.move_types:
        if m not in MOVE_TYPES:
            ap.error(f"unknown move type {m!r}; "
                     f"expected one of {sorted(MOVE_TYPES)}")
    args.m_values = [int(m) for m in args.m_values.split(",") if m.strip()]
    for c in args.configs:
        if c not in PRESETS:
            ap.error(f"unknown config {c!r}; expected one of {sorted(PRESETS)}")
        if c not in EXPERIMENT_PRESETS:
            print(f"warning: '{c}' is not an experiment preset "
                  f"({', '.join(sorted(EXPERIMENT_PRESETS))})", file=sys.stderr)
    if args.games < MIN_GAMES and not args.from_csv:
        print(f"warning: {args.games} games cannot support a claim; "
              f"{MIN_GAMES} is the floor", file=sys.stderr)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_csv = out_dir / "game_length_games.csv"

    rows = read_rows(args.from_csv) if args.from_csv else run_grid(args, raw_csv)
    rows = [r for r in rows if r["config_name"] in args.configs
            and r["move_type"] in args.move_types
            and r["agent"] in args.agents and int(r["M"]) in args.m_values]
    summary = summarise(rows)
    recs = recommend(summary)

    write_csv(summary, SUMMARY_FIELDS, out_dir / "game_length.csv")
    plot(rows, summary, out_dir / "game_length.png",
         default_m=50 if 50 in args.m_values else args.m_values[-1])
    report = format_report(summary, recs, args.agents)
    (out_dir / "game_length.md").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
