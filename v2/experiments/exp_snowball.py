"""Snowball: P(win | scored first).

Tests whether scoring first creates a runaway advantage (snowball) or a
handicap, and whether the effect reverses sign between ``one_step`` and
``teleport`` moves.

Can either read existing arena-format CSVs (e.g. from #12 and #15) via
``--from-csv`` or run the full ``(move_type, drop_rule, S, agent)`` grid
resumably into ``results/snowball_games.csv``:

    python -m v2.experiments.exp_snowball --from-csv results/ladder.csv results/fairness.csv
    python -m v2.experiments.exp_snowball --games 384 --workers 16
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from v2.core.config import PRESETS, DropRule, MoveType
from v2.experiments.arena import MIN_GAMES, run_match
from v2.experiments.elo import markdown_table, wilson_ci

DEFAULT_AGENTS = ["random", "greedy", "alphabeta:2"]
DEFAULT_MOVE_TYPES = ["teleport", "one_step"]
DEFAULT_DROP_RULES = ["adjacent", "anywhere"]
DEFAULT_S_VALUES = [1, 2, 3, 5]

MOVE_TYPES = {m.value: m for m in MoveType}
DROP_RULES = {d.value: d for d in DropRule}

CSV_FIELDS = (
    "move_type", "drop_rule", "S", "agent",
    "games", "scored_games", "no_score_games",
    "first_scorer_wins", "first_scorer_draws", "first_scorer_losses",
    "p_win_given_first", "ci_lo", "ci_hi",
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


def _is_symmetric(row: dict) -> bool:
    """True when both sides used the same agent spec/name.

    Asymmetric matches confound scoring first with being the stronger agent,
    so they are excluded by default.
    """
    spec_a = row.get("spec_a", "").strip()
    spec_b = row.get("spec_b", "").strip()
    if spec_a and spec_b:
        return spec_a == spec_b
    return row.get("agent_p1", "").strip() == row.get("agent_p2", "").strip()


def _agent_label(row: dict) -> str:
    spec_a = row.get("spec_a", "").strip()
    spec_b = row.get("spec_b", "").strip()
    if spec_a and spec_b:
        return spec_a if spec_a == spec_b else f"{spec_a} vs {spec_b}"
    p1 = row.get("agent_p1", "").strip()
    p2 = row.get("agent_p2", "").strip()
    return p1 if p1 == p2 else f"{p1} vs {p2}"


def _tally_rows(rows: list[dict]) -> dict:
    """Compute P(win | scored first) and 95% Wilson CI for a group of rows."""
    games = len(rows)
    scored = wins = draws = losses = 0
    for r in rows:
        fs = str(r.get("first_scorer", "")).strip()
        if fs not in ("1", "2"):
            continue
        scored += 1
        w = str(r.get("winner", "")).strip()
        if w == "0":
            draws += 1
        elif w == fs:
            wins += 1
        else:
            losses += 1
    score = wins + 0.5 * draws
    p = score / scored if scored else 0.0
    lo, hi = wilson_ci(score, scored) if scored else (0.0, 1.0)
    return {
        "games": games,
        "scored_games": scored,
        "no_score_games": games - scored,
        "first_scorer_wins": wins,
        "first_scorer_draws": draws,
        "first_scorer_losses": losses,
        "p_win_given_first": p,
        "ci_lo": lo,
        "ci_hi": hi,
    }


def compute_snowball(
    rows: list[dict],
    include_asymmetric: bool = False,
) -> list[dict]:
    """Group rows by (move_type, drop_rule, S, agent) and compute snowball stats."""
    groups: dict[tuple[str, str, int, str], list[dict]] = defaultdict(list)
    for r in rows:
        if not include_asymmetric and not _is_symmetric(r):
            continue
        key = (
            str(r["move_type"]).strip(),
            str(r["drop_rule"]).strip(),
            int(r["S"]),
            _agent_label(r),
        )
        groups[key].append(r)

    summary: list[dict] = []
    for (mt, dr, s_val, agent) in sorted(groups):
        stats = _tally_rows(groups[(mt, dr, s_val, agent)])
        summary.append({
            "move_type": mt,
            "drop_rule": dr,
            "S": s_val,
            "agent": agent,
            **stats,
        })
    return summary


def summarise_by_move_type(
    rows: list[dict],
    include_asymmetric: bool = False,
    min_s: int = 2,
) -> dict[str, dict]:
    """Aggregate P(win | scored first) per move_type for S >= min_s.

    S=1 is excluded by default because scoring first immediately ends the game
    (P = 100% by definition), which would mask the post-score dynamics.
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if not include_asymmetric and not _is_symmetric(r):
            continue
        if int(r["S"]) < min_s:
            continue
        groups[str(r["move_type"]).strip()].append(r)
    return {mt: _tally_rows(rs) for mt, rs in sorted(groups.items())}


def write_summary_csv(summary: list[dict], path: Path) -> None:
    """Write results/snowball.csv."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in summary:
            row = dict(r)
            for k in ("p_win_given_first", "ci_lo", "ci_hi"):
                row[k] = f"{row[k]:.4f}"
            w.writerow(row)


def plot_snowball(summary: list[dict], path: Path) -> None:
    """Plot P(win | scored first) vs S across move_type, drop_rule, and agent."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed, skipping plot", file=sys.stderr)
        return

    agents = sorted({r["agent"] for r in summary},
                    key=lambda a: (DEFAULT_AGENTS.index(a) if a in DEFAULT_AGENTS else 99, a))
    drop_rules = sorted({r["drop_rule"] for r in summary})
    s_values = sorted({r["S"] for r in summary})
    if not agents or not drop_rules or not s_values:
        return

    by_key = {(r["move_type"], r["drop_rule"], r["S"], r["agent"]): r for r in summary}
    n_rows, n_cols = len(drop_rules), len(agents)
    fig, axes = plt.subplots(
        n_rows, n_cols,
        figsize=(4.2 * n_cols, 3.2 * n_rows),
        sharex=True, sharey=True, squeeze=False,
    )

    styles = {
        "teleport": dict(color="#1f4e79", marker="o", linestyle="-", offset=-0.07),
        "one_step": dict(color="#c55a11", marker="s", linestyle="--", offset=0.07),
    }

    for i, dr in enumerate(drop_rules):
        for j, agent in enumerate(agents):
            ax = axes[i][j]
            ax.axhline(50.0, color="grey", lw=0.9, ls=":", zorder=1)
            for mt in ("teleport", "one_step"):
                xs, ys, lo_err, hi_err = [], [], [], []
                st = styles[mt]
                for s_val in s_values:
                    rec = by_key.get((mt, dr, s_val, agent))
                    if not rec or rec["scored_games"] == 0:
                        continue
                    p = 100.0 * rec["p_win_given_first"]
                    xs.append(s_val + st["offset"])
                    ys.append(p)
                    lo_err.append(max(0.0, p - 100.0 * rec["ci_lo"]))
                    hi_err.append(max(0.0, 100.0 * rec["ci_hi"] - p))
                if xs:
                    ax.errorbar(
                        xs, ys, yerr=[lo_err, hi_err],
                        label=mt if (i == 0 and j == 0) else None,
                        color=st["color"], marker=st["marker"],
                        linestyle=st["linestyle"], capsize=3, lw=1.6, ms=5,
                    )
            if i == 0:
                ax.set_title(agent, fontsize=11)
            if j == 0:
                ax.set_ylabel(f"drop={dr}\nP(win | scored first) %")
            if i == n_rows - 1:
                ax.set_xlabel("Target score S")
            ax.set_xticks(s_values)
            ax.set_ylim(0, 108)
            ax.grid(axis="y", alpha=0.25)

    handles, labels = axes[0][0].get_legend_handles_labels()
    if handles:
        fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False,
                   bbox_to_anchor=(0.5, 0.99))
    fig.suptitle("Snowball effect: P(win | scored first) with 95% Wilson CI",
                 y=1.03, fontsize=12)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def format_report(
    rows: list[dict],
    summary: list[dict],
    include_asymmetric: bool = False,
) -> str:
    """Render the markdown breakdown table and a quantitative verdict."""
    table_rows = []
    for r in summary:
        p = r["p_win_given_first"]
        lo, hi = r["ci_lo"], r["ci_hi"]
        table_rows.append({
            "move_type": f"`{r['move_type']}`",
            "drop_rule": f"`{r['drop_rule']}`",
            "S": str(r["S"]),
            "agent": f"`{r['agent']}`",
            "scored": f"{r['scored_games']}/{r['games']}",
            "p_win": f"{100 * p:.1f}% ({100 * lo:.1f}-{100 * hi:.1f}%)",
        })

    table_md = markdown_table(
        table_rows,
        ["move_type", "drop_rule", "S", "agent", "scored", "p_win"],
        ["Move type", "Drop rule", "S", "Agent", "Scored / Total", "P(win | scored first) (95% CI)"],
        {"S": "r", "scored": "r"},
    )

    by_mt = summarise_by_move_type(rows, include_asymmetric=include_asymmetric, min_s=2)
    lines = [
        "# Snowball test: P(win | scored first)",
        "",
        "Measured across symmetric self-play matches (95% Wilson CI).",
        "",
        table_md,
        "",
        "## Verdict (S >= 2)",
        "",
    ]

    for mt in ("teleport", "one_step"):
        if mt in by_mt:
            st = by_mt[mt]
            delta = 100.0 * (st["p_win_given_first"] - 0.5)
            lines.append(
                f"- **{mt}**: P(win | scored first) = "
                f"**{100 * st['p_win_given_first']:.1f}%** "
                f"(95% CI {100 * st['ci_lo']:.1f}%-{100 * st['ci_hi']:.1f}%, "
                f"n={st['scored_games']}; {delta:+.1f} pp vs 50%)"
            )

    if "teleport" in by_mt and "one_step" in by_mt:
        tp = by_mt["teleport"]["p_win_given_first"]
        os_ = by_mt["one_step"]["p_win_given_first"]
        lines.append("")
        if os_ > 0.55 and tp < 0.45:
            verdict = (
                f"The effect reverses sign as predicted: `one_step` snowballs "
                f"({100 * os_:.1f}%) while `teleport` penalizes the first scorer ({100 * tp:.1f}%)."
            )
        elif os_ > 0.55 and tp > 0.55:
            verdict = (
                f"Both move types snowball (`one_step` {100 * os_:.1f}%, "
                f"`teleport` {100 * tp:.1f}%): scoring first is a substantial advantage in both."
            )
        elif os_ > tp + 0.05:
            verdict = (
                f"`one_step` snowballs stronger ({100 * os_:.1f}%) than `teleport` ({100 * tp:.1f}%)."
            )
        else:
            verdict = (
                f"Both move types show similar P(win | scored first): "
                f"`teleport` {100 * tp:.1f}% vs `one_step` {100 * os_:.1f}%."
            )
        lines.append(verdict)

    return "\n".join(lines) + "\n"


def run_missing_cells(
    args: argparse.Namespace,
    raw_csv: Path,
) -> list[dict]:
    """Play any (move_type, drop_rule, S, agent) cells not yet complete in raw_csv."""
    existing: list[dict] = []
    counts: dict[tuple[str, str, int, str, str], int] = defaultdict(int)
    if raw_csv.exists():
        existing = read_csv_rows([raw_csv])
        for r in existing:
            key = (
                r["move_type"], r["drop_rule"], int(r["S"]),
                r.get("spec_a", ""), r.get("spec_b", ""),
            )
            counts[key] += 1

    base_cfg = PRESETS[args.config]
    cell_idx = 0
    for agent in args.agents:
        for mt in args.move_types:
            for dr in args.drop_rules:
                for s_val in args.s_values:
                    cell_idx += 1
                    key = (mt, dr, s_val, agent, agent)
                    if counts[key] >= args.games:
                        continue
                    cfg = replace(
                        base_cfg,
                        move_type=MOVE_TYPES[mt],
                        drop_rule=DROP_RULES[dr],
                        S=s_val,
                    )
                    run_match(
                        agent, agent,
                        config=cfg,
                        n_games=args.games,
                        seed=args.seed + cell_idx * 100,
                        workers=args.workers,
                        opening_plies=args.opening_plies,
                        out_csv=str(raw_csv),
                        config_name=f"{args.config}-{mt}-{dr}-S{s_val}",
                    )
    return read_csv_rows([raw_csv]) if raw_csv.exists() else existing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--from-csv", nargs="+", default=None,
        help="read existing arena-format CSV(s) instead of running new games",
    )
    ap.add_argument("--games", type=int, default=MIN_GAMES,
                    help="games per cell when running matches (default 384)")
    ap.add_argument("--config", default="small", choices=sorted(PRESETS),
                    help="base board preset when running matches")
    ap.add_argument("--agents", default=",".join(DEFAULT_AGENTS),
                    help="comma-separated agent specs for mirror matches")
    ap.add_argument("--move-types", default=",".join(DEFAULT_MOVE_TYPES))
    ap.add_argument("--drop-rules", default=",".join(DEFAULT_DROP_RULES))
    ap.add_argument("--s-values", default=",".join(str(s) for s in DEFAULT_S_VALUES))
    ap.add_argument("--opening-plies", type=int, default=3)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--include-asymmetric", action="store_true",
                    help="include non-mirror pairings from --from-csv")
    args = ap.parse_args(argv)

    args.agents = [a.strip() for a in args.agents.split(",") if a.strip()]
    args.move_types = [m.strip() for m in args.move_types.split(",") if m.strip()]
    args.drop_rules = [d.strip() for d in args.drop_rules.split(",") if d.strip()]
    args.s_values = [int(s.strip()) for s in args.s_values.split(",") if s.strip()]

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.from_csv:
        rows = read_csv_rows(args.from_csv)
    else:
        raw_csv = out_dir / "snowball_games.csv"
        rows = run_missing_cells(args, raw_csv)

    summary = compute_snowball(rows, include_asymmetric=args.include_asymmetric)
    write_summary_csv(summary, out_dir / "snowball.csv")
    plot_snowball(summary, out_dir / "snowball.png")
    report = format_report(rows, summary, include_asymmetric=args.include_asymmetric)
    (out_dir / "snowball.md").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
