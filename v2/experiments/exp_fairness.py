"""Table D - is the game we invented actually fair?

P1 moves first, and in every game in this family that has been studied that is
worth something: Connect 4 is a first-player win, Gomoku on 15x15 is a
first-player win. So the prior is strongly that P1 is favoured here too, and
the only honest way to find out is to measure it.

Two sweeps, because they answer different questions:

**The (N,K) x opening x phase2_first grid.** `P` is chosen per board size to
hold placement occupancy near 31% - STANDARD's value - rather than held
constant in pieces. Holding `P` fixed instead would confound board size with
board density, and density is the thing that decides whether players interact
at all, so the grid would measure the wrong variable.

**The occupancy sweep**, which varies `P` at fixed 8x8 K=5 to find where the
density actually wants to be. Below about 25% the players build in separate
corners and never interact; above about 40% under `one_step` nothing can move.
That sweep is what justifies the shipped default rather than asserting it.

Both write into the same resumable raw CSV, so an interrupted run picks up at
the cell it died on:

    python -m v2.experiments.exp_fairness --agent greedy --games 384
    python -m v2.experiments.exp_fairness --from-csv results/fairness_games.csv
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from v2.core.config import (DropRule, GameConfig, MoveType, Opening,
                            Phase2First)
from v2.experiments.arena import MIN_GAMES, run_match
from v2.experiments.elo import markdown_table, wilson_ci

#: The (N, K, P) grid. P is set per board size to hold occupancy ~31%, so the
#: sweep varies board size and line length without also varying density.
#: 8x8 K=5 P=10 is STANDARD.
DEFAULT_BOARDS = [(6, 4, 6), (7, 5, 8), (8, 5, 10), (9, 5, 12), (10, 6, 16)]

#: P values for the occupancy sweep, at fixed 8x8 K=5. 2P/64 spans 25%-50%.
#:
#: The low end is not a choice: `P >= K+2` makes P=8 the smallest legal value
#: at K=5, so 25% is the floor this board can reach. That is unlucky, because
#: 25% is roughly where we expect the players to stop interacting and it would
#: be better to have points either side of it. Reaching lower needs a smaller
#: K, which would change two variables at once.
DEFAULT_OCCUPANCY_P = [8, 10, 12, 14, 16]
OCCUPANCY_BOARD = (8, 5)

DEFAULT_OPENINGS = ["alternate", "1-2-2", "pie"]
DEFAULT_PHASE2 = ["p1", "p2", "not-last"]

#: S=2 rather than STANDARD's 3, which is what makes 384 games a cell over 57
#: cells affordable. It is the SMALL preset's value and is not degenerate the
#: way S=1 is, where the first line ends the game outright.
#:
#: M stays at STANDARD's 50 and is *not* scaled with board size. Scaling it
#: would confound board size with how much time the players get, and the whole
#: point of the grid is to vary one thing. The cost is that the cap binds more
#: often on 10x10 than on 6x6, which is why `cap-hit %` is a column in the
#: table rather than a footnote.
DEFAULT_S = 2
DEFAULT_M = 50

OPENINGS = {o.value: o for o in Opening}
PHASE2 = {p.value: p for p in Phase2First}
MOVE_TYPES = {m.value: m for m in MoveType}
DROP_RULES = {d.value: d for d in DropRule}

CSV_FIELDS = (
    "sweep", "agent", "N", "K", "P", "S", "M", "occupancy",
    "opening", "phase2_first", "move_type", "drop_rule",
    "games", "p1_wins", "p2_wins", "draws",
    "p1_win_rate", "p1_score_rate", "ci_lo", "ci_hi",
    "draw_pct", "cap_pct", "mean_plies",
)


def read_csv_rows(paths: list[str | Path]) -> list[dict]:
    """Read and concatenate rows from one or more arena-format CSVs."""
    rows: list[dict] = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            raise FileNotFoundError(f"CSV not found: {path}")
        with path.open(newline="") as fh:
            rows.extend(csv.DictReader(fh))
    return rows


def _tally(rows: list[dict]) -> dict:
    """P1 win rate and 95% Wilson CI for one cell.

    Draws count half, so the interval is on P1's *score*, which is the
    quantity that is 50% exactly when the game is fair. Raw win rate is
    reported alongside it because a game can be fair on score and still
    produce an unplayable number of draws.
    """
    n = len(rows)
    p1 = p2 = draws = caps = 0
    plies = 0
    for r in rows:
        w = str(r.get("winner", "")).strip()
        if w == "0":
            draws += 1
        elif w == "1":
            p1 += 1
        elif w == "2":
            p2 += 1
        if str(r.get("terminal_reason", "")).strip() == "cap":
            caps += 1
        plies += int(r.get("plies", 0) or 0)
    score = p1 + 0.5 * draws
    lo, hi = wilson_ci(score, n) if n else (0.0, 1.0)
    return {
        "games": n,
        "p1_wins": p1,
        "p2_wins": p2,
        "draws": draws,
        "p1_win_rate": p1 / n if n else 0.0,
        "p1_score_rate": score / n if n else 0.0,
        "ci_lo": lo,
        "ci_hi": hi,
        "draw_pct": draws / n if n else 0.0,
        "cap_pct": caps / n if n else 0.0,
        "mean_plies": plies / n if n else 0.0,
    }


def _cell_key(row: dict) -> tuple:
    return (
        str(row.get("sweep", "grid")).strip() or "grid",
        _agent_label(row),
        int(row["N"]), int(row["K"]), int(row["P"]),
        int(row["S"]), int(row["M"]),
        str(row["opening"]).strip(),
        str(row["phase2_first"]).strip(),
        str(row["move_type"]).strip(),
        str(row["drop_rule"]).strip(),
    )


def _agent_label(row: dict) -> str:
    a = str(row.get("spec_a", "")).strip()
    b = str(row.get("spec_b", "")).strip()
    if a and b:
        return a if a == b else f"{a} vs {b}"
    p1 = str(row.get("agent_p1", "")).strip()
    p2 = str(row.get("agent_p2", "")).strip()
    return p1 if p1 == p2 else f"{p1} vs {p2}"


def _sweep_of(row: dict) -> str:
    """Which sweep a raw game row belongs to.

    The raw CSV is arena's schema, which has no `sweep` column, so it is
    recovered from `config_name` - which `run_missing_cells` stamps.
    """
    name = str(row.get("config_name", "")).strip()
    return "occupancy" if "occ" in name else "grid"


def compute_cells(rows: list[dict]) -> list[dict]:
    """Group raw game rows into cells and compute P1 fairness stats per cell."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        r = dict(r)
        r.setdefault("sweep", _sweep_of(r))
        if not r["sweep"]:
            r["sweep"] = _sweep_of(r)
        groups[_cell_key(r)].append(r)

    out: list[dict] = []
    for key in sorted(groups, key=lambda k: (k[0], k[1], k[2], k[3], k[4],
                                             k[7], k[8])):
        sweep, agent, n, k, p, s, m, opening, phase2, mt, dr = key
        out.append({
            "sweep": sweep, "agent": agent,
            "N": n, "K": k, "P": p, "S": s, "M": m,
            "occupancy": 2 * p / (n * n),
            "opening": opening, "phase2_first": phase2,
            "move_type": mt, "drop_rule": dr,
            **_tally(groups[key]),
        })
    return out


def write_summary_csv(cells: list[dict], path: Path) -> None:
    """Write results/fairness.csv."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        w.writeheader()
        for c in cells:
            row = dict(c)
            for key in ("occupancy", "p1_win_rate", "p1_score_rate", "ci_lo",
                        "ci_hi", "draw_pct", "cap_pct"):
                row[key] = f"{row[key]:.4f}"
            row["mean_plies"] = f"{row['mean_plies']:.1f}"
            w.writerow(row)


def _board_label(c: dict) -> str:
    return f"{c['N']}x{c['N']} K={c['K']}"


def render_grid_table(cells: list[dict]) -> str:
    """Table D proper: the (N,K) x opening x phase2_first grid."""
    rows = []
    for c in (x for x in cells if x["sweep"] == "grid"):
        rows.append({
            "board": _board_label(c),
            "K": str(c["K"]),
            "opening": f"`{c['opening']}`",
            "phase2": f"`{c['phase2_first']}`",
            "p1": (f"{100 * c['p1_score_rate']:.1f}% "
                   f"({100 * c['ci_lo']:.1f}-{100 * c['ci_hi']:.1f})"),
            "draw": f"{100 * c['draw_pct']:.1f}%",
            "cap": f"{100 * c['cap_pct']:.1f}%",
            "n": str(c["games"]),
        })
    return markdown_table(
        rows, ["board", "K", "opening", "phase2", "p1", "draw", "cap", "n"],
        ["N x N", "K", "Opening", "Phase-2 first",
         "P1 score % (95% CI)", "draw %", "cap-hit %", "games"],
        {"K": "r", "p1": "r", "draw": "r", "cap": "r", "n": "r"})


def render_occupancy_table(cells: list[dict]) -> str:
    rows = []
    for c in sorted((x for x in cells if x["sweep"] == "occupancy"),
                    key=lambda x: (x["move_type"], x["P"])):
        rows.append({
            "occ": f"{100 * c['occupancy']:.0f}%",
            "P": str(c["P"]),
            "move": f"`{c['move_type']}`",
            "p1": (f"{100 * c['p1_score_rate']:.1f}% "
                   f"({100 * c['ci_lo']:.1f}-{100 * c['ci_hi']:.1f})"),
            "draw": f"{100 * c['draw_pct']:.1f}%",
            "cap": f"{100 * c['cap_pct']:.1f}%",
            "plies": f"{c['mean_plies']:.1f}",
            "n": str(c["games"]),
        })
    return markdown_table(
        rows, ["occ", "P", "move", "p1", "draw", "cap", "plies", "n"],
        ["occupancy", "P", "Move type", "P1 score % (95% CI)",
         "draw %", "cap-hit %", "avg plies", "games"],
        {"occ": "r", "P": "r", "p1": "r", "draw": "r", "cap": "r",
         "plies": "r", "n": "r"})


def _bias(c: dict) -> float:
    """How far this cell is from fair, in percentage points."""
    return abs(100 * c["p1_score_rate"] - 50.0)


def _is_fair(c: dict) -> bool:
    """True when the 95% CI covers 50% - i.e. we cannot distinguish it from
    fair at this sample size. Not the same as proving it fair."""
    return c["ci_lo"] <= 0.5 <= c["ci_hi"]


def verdict(cells: list[dict]) -> str:
    """The paragraph the issue actually asks for: is it fair, which opening is
    fairest, which config we ship, and why."""
    grid = [c for c in cells if c["sweep"] == "grid"]
    if not grid:
        return "_No grid cells measured._"

    by_opening: dict[str, list[dict]] = defaultdict(list)
    for c in grid:
        by_opening[c["opening"]].append(c)
    mean_bias = {o: sum(_bias(c) for c in cs) / len(cs)
                 for o, cs in by_opening.items()}
    fairest = min(mean_bias, key=mean_bias.get)

    fair_cells = [c for c in grid if _is_fair(c)]
    best = min(grid, key=_bias)
    worst = max(grid, key=_bias)

    lines = ["## Verdict", ""]
    lines.append(
        f"Across {len(grid)} cells ({sum(c['games'] for c in grid):,} games), "
        f"P1's score ranges from "
        f"{min(100 * c['p1_score_rate'] for c in grid):.1f}% to "
        f"{max(100 * c['p1_score_rate'] for c in grid):.1f}%. "
        f"{len(fair_cells)} of {len(grid)} cells have a 95% CI covering 50%, "
        f"so at 384 games a cell they cannot be distinguished from fair.")
    lines.append("")

    lines.append("**Mean distance from 50%, by opening** (lower is fairer):")
    lines.append("")
    for o in sorted(mean_bias, key=mean_bias.get):
        lines.append(f"- `{o}`: {mean_bias[o]:.1f} pp")
    lines.append("")

    alt = mean_bias.get("alternate")
    one22 = mean_bias.get("1-2-2")
    if alt is not None and one22 is not None:
        if one22 < alt - 1.0:
            claim = (f"**1-2-2 does measurably shrink the gap**: "
                     f"{one22:.1f} pp of bias against `alternate`'s "
                     f"{alt:.1f} pp. That is the opening to ship.")
        elif one22 > alt + 1.0:
            claim = (f"**1-2-2 does not help** - it is *worse* than "
                     f"`alternate` ({one22:.1f} pp against {alt:.1f} pp). "
                     f"This is a negative result about our own design and is "
                     f"reported as one: the opening was adopted to cancel P1's "
                     f"advantage and on this evidence it does not.")
        else:
            claim = (f"**1-2-2 is indistinguishable from `alternate`** "
                     f"({one22:.1f} pp against {alt:.1f} pp). The opening was "
                     f"adopted to cancel P1's advantage; we cannot show that "
                     f"it does, and report that rather than assert otherwise.")
        lines.append(claim)
        lines.append("")

    lines.append(
        f"Fairest single cell: {_board_label(best)}, `{best['opening']}`, "
        f"phase-2 first `{best['phase2_first']}` at "
        f"{100 * best['p1_score_rate']:.1f}% "
        f"({100 * best['ci_lo']:.1f}-{100 * best['ci_hi']:.1f}). "
        f"Most skewed: {_board_label(worst)}, `{worst['opening']}`, "
        f"`{worst['phase2_first']}` at "
        f"{100 * worst['p1_score_rate']:.1f}%.")
    lines.append("")

    occ = [c for c in cells if c["sweep"] == "occupancy"]
    if occ:
        lines.append("**Occupancy.** " + _occupancy_note(occ))
        lines.append("")

    lines.append(
        f"**What we ship.** STANDARD stays 8x8 K=5 P=10 (31% occupancy) with "
        f"the `1-2-2` opening"
        + ("" if fairest == "1-2-2" else
           f", which is not the fairest in this sweep - `{fairest}` is. We "
           f"keep 1-2-2 because the gap between them is inside the noise of "
           f"this grid and because it is the opening the rules were written "
           f"and tested around; the honest statement is that we cannot show "
           f"1-2-2 earns its place")
        + f". The turn cap and the phase-2-first flag are the two knobs that "
        f"move P1's score most, so both stay configurable and both are "
        f"reported here rather than buried in a default.")
    return "\n".join(lines)


def _occupancy_note(occ: list[dict]) -> str:
    """One or two sentences on what the density sweep showed."""
    bits = []
    for mt in sorted({c["move_type"] for c in occ}):
        cs = sorted((c for c in occ if c["move_type"] == mt),
                    key=lambda x: x["occupancy"])
        if not cs:
            continue
        lo, hi = cs[0], cs[-1]
        capped = [c for c in cs if c["cap_pct"] > 0.10]
        bit = (f"Under `{mt}`, P1's score goes from "
               f"{100 * lo['p1_score_rate']:.1f}% at "
               f"{100 * lo['occupancy']:.0f}% occupancy to "
               f"{100 * hi['p1_score_rate']:.1f}% at "
               f"{100 * hi['occupancy']:.0f}%")
        if capped:
            bit += (f"; the turn cap starts binding above "
                    f"{100 * min(c['occupancy'] for c in capped):.0f}% "
                    f"occupancy ({100 * max(c['cap_pct'] for c in capped):.0f}%"
                    f" of games cap out at the top of the sweep)")
        bits.append(bit + ".")
    return " ".join(bits)


def plot_heatmap(cells: list[dict], path: Path) -> None:
    """P1 score over the (N,K) grid, one panel per opening."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        print("matplotlib not installed, skipping the heatmap", file=sys.stderr)
        return

    grid = [c for c in cells if c["sweep"] == "grid"]
    if not grid:
        return
    openings = [o for o in DEFAULT_OPENINGS
                if any(c["opening"] == o for c in grid)]
    boards = sorted({(c["N"], c["K"]) for c in grid})
    phase2 = [p for p in DEFAULT_PHASE2
              if any(c["phase2_first"] == p for c in grid)]
    by = {(c["opening"], c["phase2_first"], c["N"], c["K"]): c for c in grid}

    fig, axes = plt.subplots(1, len(openings),
                             figsize=(3.4 * len(openings) + 1.6,
                                      0.6 * len(phase2) + 2.4),
                             squeeze=False, sharey=True)
    for j, o in enumerate(openings):
        ax = axes[0][j]
        m = np.full((len(phase2), len(boards)), np.nan)
        for r, p in enumerate(phase2):
            for col, (n, k) in enumerate(boards):
                c = by.get((o, p, n, k))
                if c:
                    m[r][col] = 100 * c["p1_score_rate"]
        im = ax.imshow(m, cmap="RdBu_r", vmin=20, vmax=80, aspect="auto")
        ax.set_xticks(range(len(boards)),
                      [f"{n}x{n}\nK={k}" for n, k in boards], fontsize=8)
        ax.set_yticks(range(len(phase2)), phase2, fontsize=9)
        ax.set_title(f"`{o}`".strip("`"), fontsize=11)
        for r in range(len(phase2)):
            for col in range(len(boards)):
                if not np.isnan(m[r][col]):
                    ax.text(col, r, f"{m[r][col]:.0f}", ha="center",
                            va="center", fontsize=8,
                            color="white" if abs(m[r][col] - 50) > 18 else "black")
    fig.colorbar(im, ax=axes[0].tolist(), label="P1 score % (50 = fair)",
                 fraction=0.035)
    fig.suptitle("Table D: P1 score across openings, phase-2 first and board size",
                 fontsize=12)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {path}")


def plot_occupancy(cells: list[dict], path: Path) -> None:
    """P1 score and cap-hit rate against board density."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return

    occ = [c for c in cells if c["sweep"] == "occupancy"]
    if not occ:
        return
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(10, 3.8))
    styles = {"teleport": ("#1f4e79", "o", "-"),
              "one_step": ("#c55a11", "s", "--")}
    for mt in sorted({c["move_type"] for c in occ}):
        cs = sorted((c for c in occ if c["move_type"] == mt),
                    key=lambda x: x["occupancy"])
        colour, marker, ls = styles.get(mt, ("grey", "^", ":"))
        xs = [100 * c["occupancy"] for c in cs]
        ys = [100 * c["p1_score_rate"] for c in cs]
        lo = [y - 100 * c["ci_lo"] for y, c in zip(ys, cs)]
        hi = [100 * c["ci_hi"] - y for y, c in zip(ys, cs)]
        ax.errorbar(xs, ys, yerr=[lo, hi], color=colour, marker=marker,
                    linestyle=ls, capsize=3, label=mt)
        ax2.plot(xs, [100 * c["cap_pct"] for c in cs], color=colour,
                 marker=marker, linestyle=ls, label=mt)
    ax.axhline(50, color="grey", ls=":", lw=0.9)
    ax.set_xlabel("placement occupancy  2P/N$^2$  (%)")
    ax.set_ylabel("P1 score % (95% CI)")
    ax.set_title("Fairness against density")
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)
    ax2.axhline(10, color="grey", ls=":", lw=0.9)
    ax2.set_xlabel("placement occupancy  2P/N$^2$  (%)")
    ax2.set_ylabel("games ending on the turn cap (%)")
    ax2.set_title("Where the cap starts deciding games")
    ax2.grid(alpha=.3)
    ax2.legend(fontsize=8)
    fig.suptitle(f"Occupancy sweep, {OCCUPANCY_BOARD[0]}x{OCCUPANCY_BOARD[0]} "
                 f"K={OCCUPANCY_BOARD[1]}", fontsize=12)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"wrote {path}")


def format_report(cells: list[dict], args: argparse.Namespace) -> str:
    agents = sorted({c["agent"] for c in cells})
    return "\n".join([
        "# Table D - fairness",
        "",
        f"Mirror matches ({', '.join('`' + a + '`' for a in agents)} on both "
        f"sides), colours swapped every game, {args.opening_plies} random "
        f"opening plies, 95% Wilson CI.",
        "",
        "`P1 score %` counts a draw as half a win, so 50% is exactly fair; "
        "raw win rate is in `results/fairness.csv`. In the grid sweep `P` is "
        "set per board size to hold placement occupancy near 31%, so the sweep "
        "varies board size and line length without also varying density.",
        "",
        "## The grid",
        "",
        render_grid_table(cells),
        "",
        "## Occupancy sweep",
        "",
        f"Fixed {OCCUPANCY_BOARD[0]}x{OCCUPANCY_BOARD[0]} K="
        f"{OCCUPANCY_BOARD[1]}, varying `P`.",
        "",
        render_occupancy_table(cells),
        "",
        verdict(cells),
        "",
        "Figures: `table_d.png` (grid heatmap), `fairness_occupancy.png`.",
        "",
    ])


def run_missing_cells(args: argparse.Namespace, raw_csv: Path) -> list[dict]:
    """Play every cell not already complete in raw_csv.

    Resumable: a cell is skipped once it has `--games` rows, so a run killed
    halfway re-runs only the cell it died in. Cells are named in
    `config_name`, which is also how the sweep is recovered on read-back.
    """
    counts: dict[str, int] = defaultdict(int)
    if raw_csv.exists():
        for r in read_csv_rows([raw_csv]):
            counts[str(r.get("config_name", "")).strip()] += 1

    # the agent is part of the cell name, not just the row: without it a
    # second agent's run would see the first agent's games and skip every cell
    jobs: list[tuple[str, GameConfig]] = []

    def add(name: str, **kw) -> None:
        """Build a cell, or skip it with a warning if the config is illegal.

        An overnight run over 57 cells must not die on cell 46 because one
        (N, K, P) combination violates `P >= K+2` - the first 45 cells'
        games would be lost with it. GameConfig is the authority on what is
        legal, so the check is "ask it and catch", not a second copy of its
        rules here.
        """
        try:
            jobs.append((name, GameConfig(S=args.S, M=args.M, **kw)))
        except ValueError as e:
            print(f"skipping {name}: {e}", file=sys.stderr)

    for (n, k, p) in args.boards:
        for o in args.openings:
            for p2 in args.phase2:
                add(f"grid-{n}x{n}K{k}P{p}-{o}-{p2}-{args.agent}",
                    N=n, K=k, P=p,
                    opening=OPENINGS[o], phase2_first=PHASE2[p2],
                    move_type=MOVE_TYPES[args.move_type],
                    drop_rule=DROP_RULES[args.drop_rule])
    n, k = OCCUPANCY_BOARD
    for p in args.occupancy_p:
        for mt in args.occupancy_move_types:
            add(f"occ-{n}x{n}K{k}P{p}-{mt}-{args.agent}",
                N=n, K=k, P=p,
                opening=OPENINGS[args.openings[0]],
                phase2_first=PHASE2[args.phase2[0]],
                move_type=MOVE_TYPES[mt],
                drop_rule=DROP_RULES[args.drop_rule])

    todo = [(name, cfg) for name, cfg in jobs if counts[name] < args.games]
    print(f"{len(jobs)} cells, {len(jobs) - len(todo)} already complete, "
          f"{len(todo)} to play = {len(todo) * args.games:,} games "
          f"with `{args.agent}` on both sides")
    for i, (name, cfg) in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}] {name}", file=sys.stderr)
        run_match(args.agent, args.agent, config=cfg, n_games=args.games,
                  seed=args.seed + 1000 * (i + 1), workers=args.workers,
                  opening_plies=args.opening_plies, out_csv=str(raw_csv),
                  config_name=name)
    return read_csv_rows([raw_csv]) if raw_csv.exists() else []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Table D - fairness.")
    ap.add_argument("--from-csv", nargs="+", default=None,
                    help="rebuild from existing raw CSV(s), run no games")
    ap.add_argument("--agent", default="alphabeta:3",
                    help="agent spec, played on both sides")
    ap.add_argument("--games", type=int, default=MIN_GAMES,
                    help="games per cell (default 384)")
    ap.add_argument("--openings", default=",".join(DEFAULT_OPENINGS))
    ap.add_argument("--phase2", default=",".join(DEFAULT_PHASE2))
    ap.add_argument("--boards", default=",".join(f"{n}x{k}x{p}"
                                                 for n, k, p in DEFAULT_BOARDS),
                    help="NxKxP triples, e.g. 8x5x10")
    ap.add_argument("--occupancy-p",
                    default=",".join(str(p) for p in DEFAULT_OCCUPANCY_P))
    ap.add_argument("--occupancy-move-types", default="teleport,one_step")
    ap.add_argument("--move-type", default="teleport", choices=sorted(MOVE_TYPES))
    ap.add_argument("--drop-rule", default="adjacent", choices=sorted(DROP_RULES))
    ap.add_argument("--S", type=int, default=DEFAULT_S)
    ap.add_argument("--M", type=int, default=DEFAULT_M)
    ap.add_argument("--opening-plies", type=int, default=3)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", default="results")
    args = ap.parse_args(argv)

    args.openings = [o.strip() for o in args.openings.split(",") if o.strip()]
    args.phase2 = [p.strip() for p in args.phase2.split(",") if p.strip()]
    args.boards = [tuple(int(x) for x in b.split("x"))
                   for b in args.boards.split(",") if b.strip()]
    args.occupancy_p = [int(p) for p in args.occupancy_p.split(",") if p.strip()]
    args.occupancy_move_types = [m.strip() for m in
                                 args.occupancy_move_types.split(",") if m.strip()]

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.from_csv:
        rows = read_csv_rows(args.from_csv)
        print(f"{len(rows):,} games from {', '.join(map(str, args.from_csv))}")
    else:
        if args.games < MIN_GAMES:
            print(f"warning: {args.games} games a cell cannot support a claim; "
                  f"{MIN_GAMES} is the floor", file=sys.stderr)
        rows = run_missing_cells(args, out_dir / "fairness_games.csv")

    cells = compute_cells(rows)
    write_summary_csv(cells, out_dir / "fairness.csv")
    (out_dir / "table_d.md").write_text(format_report(cells, args))
    plot_heatmap(cells, out_dir / "table_d.png")
    plot_occupancy(cells, out_dir / "fairness_occupancy.png")
    print(f"\n{render_grid_table(cells)}\n")
    print(verdict(cells))
    print(f"\nwrote {out_dir / 'fairness.csv'} and {out_dir / 'table_d.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
