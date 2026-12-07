"""#31: does the pie rule do anything, now that an agent can actually take it?

Table D (#15) has a `pie` row, and before this it measured nothing. Two faults
compounded: `legal_moves` never returned SWAP, so no agent could elect it, and
Table D plays the same spec on both sides, where exchanging two identical
agents is a no-op by construction. The pie row was the alternate row, measured
twice. #31 is the bug report; this is the measurement it asked for.

The fix made the swap a decision (`agents.base.wants_swap`, asked by the
referee), so the question can finally be put. The quantity that answers it is
**not** the P1 win rate. Swapping exchanges which agent sits on side 1, so with
identical agents the distribution over *sides* cannot move - and that is not an
artifact, it is the truth: with identical players the pie rule changes nothing
about who wins from side 1. What it changes is who ends up there. So this
measures three numbers per cell:

* `P(side 1 wins)` - the Table D number, for continuity
* `P(placer wins)` - the agent that made the first placement, wherever it ended
  up sitting. This is the fairness number the pie rule is *about*: the placer
  is supposed to lose any advantage from placing first, because the opponent
  will simply take the position if it is good
* `P(chooser wins)` - the agent that was offered the swap

For an asymmetric pairing the seat-based numbers mix the two agents - the
placer is A in half the games and B in the other half - so those cells also
report A's win rate conditioned on its seat: `A as placer` and `A as chooser`.
The gap between them is what the pie rule is supposed to create, and comparing
that gap across openings is what isolates it from the plain P1 advantage.

Both opening-randomisation regimes are run, because neither is sufficient
alone:

* `0 random plies` - the placer chooses its own first placement, which is what
  the pie rule is a claim about. Games still differ: every tie-break is a
  per-agent seeded RNG and the seed changes per game. But they are correlated,
  and the house rule in docs/CONVENTIONS.md exists for that reason.
* `3 random plies` - the same methodology as Table A and Table D, so the
  numbers are comparable with them, at the cost of handing the first placement
  to the dice. The swap decision is still the agent's, which is the whole point
  of #31; only the placement it is reacting to is random.

    python -m v2.experiments.exp_pie --games 384
    python -m v2.experiments.exp_pie --from-csv results/pie_games.csv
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
from v2.core.config import PRESETS, Opening
from v2.core.referee import play_game
from v2.experiments.arena import MIN_GAMES
from v2.experiments.elo import markdown_table, wilson_ci

DEFAULT_OPENINGS = ["alternate", "1-2-2", "pie"]
DEFAULT_PAIRINGS = ["greedy|greedy", "alphabeta:2|alphabeta:2",
                    "alphabeta:2|greedy"]

OPENINGS = {o.value: o for o in Opening}

RAW_FIELDS = (
    "config_name", "opening", "spec_a", "spec_b", "a_was_p1", "opening_plies",
    "seed", "winner", "swapped", "plies", "terminal_reason",
    "score_p1", "score_p2", "first_placement",
)

SUMMARY_FIELDS = (
    "config_name", "opening", "pairing", "mirror", "opening_plies", "games",
    "swap_rate",
    "p1_win_rate", "p1_ci_lo", "p1_ci_hi",
    "placer_win_rate", "placer_ci_lo", "placer_ci_hi",
    "chooser_win_rate",
    "a_as_placer", "a_as_placer_lo", "a_as_placer_hi",
    "a_as_chooser", "a_as_chooser_lo", "a_as_chooser_hi",
    "pct_draw", "mean_plies",
)


@dataclass(frozen=True)
class Job:
    config_name: str
    opening: str
    spec_a: str
    spec_b: str
    seed: int
    a_was_p1: bool
    opening_plies: int
    depth: int | None


def _play(job: Job) -> dict:
    cfg = replace(PRESETS[job.config_name], opening=OPENINGS[job.opening])
    a = parse_spec(job.spec_a, seed=job.seed * 2)
    b = parse_spec(job.spec_b, seed=job.seed * 2 + 1)
    p1, p2 = (a, b) if job.a_was_p1 else (b, a)
    budget = Budget.of_depth(job.depth) if job.depth else Budget()
    r = play_game(p1, p2, cfg, seed=job.seed,
                  random_opening_plies=job.opening_plies, budget=budget)
    swapped = any(m["kind"] == "swap" for m in r.moves)
    first = next((m["to"] for m in r.moves if m["kind"] == "place"), -1)
    return {
        "config_name": job.config_name, "opening": job.opening,
        "spec_a": job.spec_a, "spec_b": job.spec_b,
        "a_was_p1": int(job.a_was_p1), "opening_plies": job.opening_plies,
        "seed": job.seed,
        "winner": r.winner, "swapped": int(swapped),
        "plies": r.plies, "terminal_reason": r.terminal_reason,
        "score_p1": r.final_scores[1], "score_p2": r.final_scores[2],
        "first_placement": first,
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
    return (row["opening"], row["spec_a"], row["spec_b"],
            int(row["opening_plies"]))


def run_grid(args: argparse.Namespace, raw_csv: Path) -> list[dict]:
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
        for spec_a, spec_b in args.pairings:
            for plies in args.opening_plies:
                for opening in args.openings:
                    cell += 1
                    label = f"{opening} {spec_a} v {spec_b} [{plies} rnd]"
                    done = have[(opening, spec_a, spec_b, plies)]
                    if done >= args.games:
                        print(f"  {label}: {done} games on disk, skipping",
                              file=sys.stderr)
                        continue
                    jobs = [Job(args.config, opening, spec_a, spec_b,
                                seed=args.seed + cell * 1_000_003 + i,
                                a_was_p1=(i % 2 == 0),
                                opening_plies=plies, depth=args.depth)
                            for i in range(done, args.games)]
                    with Pool(args.workers) as pool:
                        for i, row in enumerate(
                                pool.imap_unordered(_play, jobs, chunksize=4), 1):
                            writer.writerow(row)
                            fh.flush()
                            if i % 64 == 0 or i == len(jobs):
                                print(f"\r  {label} {i}/{len(jobs)}", end="",
                                      file=sys.stderr, flush=True)
                    print(file=sys.stderr)
    finally:
        fh.close()
    return read_rows([raw_csv])


def _pairing_label(spec_a: str, spec_b: str) -> str:
    return (f"`{spec_a}` mirror" if spec_a == spec_b
            else f"`{spec_a}` vs `{spec_b}`")


def _score(winner: str, side: str) -> float:
    """Match points for `side`: 1 for a win, 0.5 for a draw, 0 for a loss."""
    return 1.0 if winner == side else 0.5 if winner == "0" else 0.0


def _other(side: str) -> str:
    return "2" if side == "1" else "1"


def _placer_side(row: dict) -> str:
    """Which side the agent that made the first placement ended up on.

    Every placement schedule starts with player 1, so the placer is on side 1
    unless the swap fired, in which case it is on side 2. That one line is the
    whole measurement.
    """
    return "2" if int(row["swapped"]) else "1"


def _a_side(row: dict) -> str:
    """Which side spec A ended up on.

    The swap has to be followed here too, and forgetting it is not a small
    error: A is seated by `a_was_p1` but a taken swap moves it to the other
    side, so scoring A against its *initial* seat reports the side-1 win rate
    under A's name. It shows up as the stronger agent winning 0% of the games
    it placed in, which is how this was caught.
    """
    side = "1" if int(row["a_was_p1"]) else "2"
    return _other(side) if int(row["swapped"]) else side


def _rate(rows: list[dict], side_of) -> tuple[float, float, float, int]:
    """(win rate, ci_lo, ci_hi, n) for whichever side `side_of(row)` names."""
    n = len(rows)
    if not n:
        return 0.0, 0.0, 1.0, 0
    score = sum(_score(str(r["winner"]), side_of(r)) for r in rows)
    lo, hi = wilson_ci(score, n)
    return score / n, lo, hi, n


def summarise(rows: list[dict]) -> list[dict]:
    """One row per (pairing, opening-randomisation, opening)."""
    groups: dict[tuple[str, str, str, int], list[dict]] = defaultdict(list)
    for r in rows:
        groups[_key(r)].append(r)

    order = {o: i for i, o in enumerate(DEFAULT_OPENINGS)}
    out = []
    for key in sorted(groups, key=lambda k: (k[1], k[2], k[3],
                                             order.get(k[0], 99))):
        opening, spec_a, spec_b, plies = key
        g = groups[key]
        n = len(g)
        swaps = sum(1 for r in g if int(r["swapped"]))
        draws = sum(1 for r in g if str(r["winner"]) == "0")

        p1, p1_lo, p1_hi, _ = _rate(g, lambda r: "1")
        pl, pl_lo, pl_hi, _ = _rate(g, _placer_side)
        # A's own win rate, split by the seat it started in. For a mirror
        # pairing these are the placer and chooser rates again; for an
        # asymmetric one they are the only way to tell the agent apart from the
        # seat. `a_was_p1` is the seat A *placed* from, so the two groups are
        # "A placed" and "A was offered the swap" - and `_a_side` then follows
        # the swap to work out where A actually finished.
        ap, ap_lo, ap_hi, _ = _rate([r for r in g if int(r["a_was_p1"])], _a_side)
        ac, ac_lo, ac_hi, _ = _rate([r for r in g if not int(r["a_was_p1"])],
                                    _a_side)
        out.append({
            "config_name": g[0]["config_name"],
            "opening": opening,
            "pairing": _pairing_label(spec_a, spec_b),
            "mirror": int(spec_a == spec_b),
            "opening_plies": plies,
            "games": n,
            "swap_rate": swaps / n if n else 0.0,
            "p1_win_rate": p1, "p1_ci_lo": p1_lo, "p1_ci_hi": p1_hi,
            "placer_win_rate": pl, "placer_ci_lo": pl_lo, "placer_ci_hi": pl_hi,
            "chooser_win_rate": 1.0 - pl,
            "a_as_placer": ap, "a_as_placer_lo": ap_lo, "a_as_placer_hi": ap_hi,
            "a_as_chooser": ac, "a_as_chooser_lo": ac_lo,
            "a_as_chooser_hi": ac_hi,
            "pct_draw": draws / n if n else 0.0,
            "mean_plies": statistics.fmean(int(r["plies"]) for r in g) if n else 0.0,
        })
    return out


def write_csv(rows: list[dict], fields, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v)
                        for k, v in r.items()})


def plot(summary: list[dict], path: Path) -> None:
    """P(placer wins) per opening, per pairing, against the 50% line. The
    comparison that matters is pie against the other two openings."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed, skipping plot", file=sys.stderr)
        return
    pairings = sorted({f"{r['pairing']}\n{r['opening_plies']} rnd plies"
                       for r in summary})
    openings = [o for o in DEFAULT_OPENINGS
                if any(r["opening"] == o for r in summary)]
    if not pairings or not openings:
        return
    by = {(f"{r['pairing']}\n{r['opening_plies']} rnd plies",
           r["opening"]): r for r in summary}

    fig, ax = plt.subplots(figsize=(1.6 * len(pairings) * len(openings) + 3, 4.4))
    width = 0.8 / len(openings)
    colors = {"alternate": "#1f4e79", "1-2-2": "#5b9bd5", "pie": "#c55a11"}
    for k, o in enumerate(openings):
        xs, ys, lo, hi = [], [], [], []
        for i, p in enumerate(pairings):
            r = by.get((p, o))
            if not r:
                continue
            xs.append(i + (k - (len(openings) - 1) / 2) * width)
            ys.append(100 * r["placer_win_rate"])
            lo.append(100 * (r["placer_win_rate"] - r["placer_ci_lo"]))
            hi.append(100 * (r["placer_ci_hi"] - r["placer_win_rate"]))
        ax.bar(xs, ys, width=width * 0.92, label=o, color=colors.get(o),
               yerr=[lo, hi], error_kw=dict(ecolor="#333", capsize=3, lw=1.1))
    ax.axhline(50, color="grey", ls=":", lw=1.2)
    ax.set_xticks(range(len(pairings)))
    ax.set_xticklabels([p.replace("`", "") for p in pairings], fontsize=9)
    ax.set_ylabel("P(the agent who placed first wins), %")
    ax.set_title("Does the pie rule take the first-placement advantage away?")
    ax.legend(frameon=False, ncol=len(openings))
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _pct_ci(v: float, lo: float, hi: float) -> str:
    return f"{100 * v:.1f}% ({100 * lo:.0f}-{100 * hi:.0f}%)"


def format_report(summary: list[dict], config: str) -> str:
    table = markdown_table(
        [{
            "pairing": r["pairing"],
            "rnd": str(r["opening_plies"]),
            "opening": f"`{r['opening']}`",
            "games": str(r["games"]),
            "swap": f"{100 * r['swap_rate']:.1f}%",
            "p1": _pct_ci(r["p1_win_rate"], r["p1_ci_lo"], r["p1_ci_hi"]),
            "placer": _pct_ci(r["placer_win_rate"], r["placer_ci_lo"],
                              r["placer_ci_hi"]),
            "ap": "-" if r["mirror"] else _pct_ci(
                r["a_as_placer"], r["a_as_placer_lo"], r["a_as_placer_hi"]),
            "ac": "-" if r["mirror"] else _pct_ci(
                r["a_as_chooser"], r["a_as_chooser_lo"], r["a_as_chooser_hi"]),
        } for r in summary],
        ["pairing", "rnd", "opening", "games", "swap", "p1", "placer",
         "ap", "ac"],
        ["Pairing", "Rnd plies", "Opening", "Games", "Swap elected",
         "P(side 1 wins)", "P(placer wins)", "A as placer", "A as chooser"],
        {k: "r" for k in ("rnd", "games", "swap", "p1", "placer", "ap", "ac")},
    )

    lines = [
        "# The pie rule, measured (#31)",
        "",
        f"`{config}` preset, colours balanced over every cell, 95% Wilson "
        f"intervals, a draw counting half to both sides. The **placer** is the "
        f"agent that made the first placement, scored wherever the swap left "
        f"it sitting; the **chooser** is the one that was offered the swap. "
        f"`A as placer` / `A as chooser` are the first-named agent's own win "
        f"rate in each seat, which is the only way to tell the agent apart "
        f"from the seat in an asymmetric pairing.",
        "",
        table,
        "",
        "## What it says",
        "",
    ]

    byp: dict[tuple[str, int], dict[str, dict]] = defaultdict(dict)
    for r in summary:
        byp[(r["pairing"], r["opening_plies"])][r["opening"]] = r

    for (pairing, plies), byo in sorted(byp.items()):
        pie, base = byo.get("pie"), byo.get("alternate")
        if not pie or not base:
            continue
        lines += [f"**{pairing}, {plies} random opening plies**", ""]
        lines.append(
            f"- The swap is elected in {100 * pie['swap_rate']:.1f}% of `pie` "
            f"games. Before #31 it was about 3%, and each of those was the "
            f"random opening rolling SWAP out of the legal list by accident "
            f"rather than an agent choosing it.")
        skew = max(abs(r["p1_win_rate"] - 0.5) for r in byo.values())
        if plies == 0 and skew > 0.25:
            lines.append(
                f"- **Read the side rates in this block with care.** With no "
                f"random opening these agents play nearly the same game every "
                f"time - a seeded tie-break is the only thing that varies - "
                f"and one opening here sits {100 * skew:.0f} pp from even. "
                f"That is closer to one game repeated 384 times than to a "
                f"sample of 384, which is the failure docs/CONVENTIONS.md "
                f"warns about. Take fairness numbers from the 3-random-ply "
                f"block; this block is here because it is the only one where "
                f"the first placement is the *placer's own choice*, which is "
                f"what the pie rule is a claim about.")
        delta = 100 * (pie["placer_win_rate"] - base["placer_win_rate"])
        separated = (pie["placer_ci_hi"] < base["placer_ci_lo"]
                     or base["placer_ci_hi"] < pie["placer_ci_lo"])
        lines.append(
            f"- P(placer wins): {100 * base['placer_win_rate']:.1f}% under "
            f"`alternate`, {100 * pie['placer_win_rate']:.1f}% under `pie`, "
            f"{delta:+.1f} pp"
            + (". The intervals are disjoint, so the pie rule moves it."
               if separated else
               ", which the intervals cannot separate from no effect."))
        if pie["mirror"]:
            d1 = 100 * (pie["p1_win_rate"] - base["p1_win_rate"])
            lines.append(
                f"- P(side 1 wins) barely moves ({d1:+.1f} pp), and must not: "
                f"in a mirror pairing the swap exchanges two identical agents, "
                f"so it cannot change the distribution over *sides*. That "
                f"invariance is a check on the harness, not a finding about "
                f"the pie rule - reading it as one is exactly the mistake #31 "
                f"was filed about.")
        else:
            gap_pie = 100 * (pie["a_as_chooser"] - pie["a_as_placer"])
            gap_base = 100 * (base["a_as_chooser"] - base["a_as_placer"])
            lines.append(
                f"- Choosing the side is worth {gap_pie:+.1f} pp to the "
                f"first-named agent under `pie`, against {gap_base:+.1f} pp "
                f"for the same seat under `alternate` where there is nothing "
                f"to choose. The difference, {gap_pie - gap_base:+.1f} pp, is "
                f"the pie rule's effect with agent strength held fixed - which "
                f"is the asymmetric measurement #31 asked for.")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--games", type=int, default=MIN_GAMES)
    ap.add_argument("--config", default="small", choices=sorted(PRESETS))
    ap.add_argument("--openings", default=",".join(DEFAULT_OPENINGS))
    ap.add_argument("--pairings", default=",".join(DEFAULT_PAIRINGS),
                    help="comma-separated `spec_a|spec_b` pairs")
    ap.add_argument("--opening-plies", default="0,3",
                    help="comma-separated random-opening-ply counts to run; "
                         "0 lets the placer choose its own first placement, "
                         "3 matches the methodology of Tables A and D")
    ap.add_argument("--depth", type=int, default=None)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--from-csv", nargs="+", default=None)
    args = ap.parse_args(argv)

    args.openings = [o.strip() for o in args.openings.split(",") if o.strip()]
    for o in args.openings:
        if o not in OPENINGS:
            ap.error(f"unknown opening {o!r}; expected one of {sorted(OPENINGS)}")
    args.pairings = [tuple(p.split("|", 1)) for p in args.pairings.split(",")
                     if p.strip()]
    args.opening_plies = [int(n) for n in args.opening_plies.split(",")
                          if n.strip()]
    for p in args.pairings:
        if len(p) != 2:
            ap.error(f"pairing {p!r} must be written `spec_a|spec_b`")
    if args.games % 2 and not args.from_csv:
        ap.error("--games must be even so colours balance")
    if args.games < MIN_GAMES and not args.from_csv:
        print(f"warning: {args.games} games cannot support a claim; "
              f"{MIN_GAMES} is the floor", file=sys.stderr)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_csv = out_dir / "pie_games.csv"

    rows = read_rows(args.from_csv) if args.from_csv else run_grid(args, raw_csv)
    keep = {(o, a, b, n) for o in args.openings for a, b in args.pairings
            for n in args.opening_plies}
    rows = [r for r in rows if _key(r) in keep]
    summary = summarise(rows)

    write_csv(summary, SUMMARY_FIELDS, out_dir / "pie.csv")
    plot(summary, out_dir / "pie.png")
    report = format_report(summary, args.config)
    (out_dir / "pie.md").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
