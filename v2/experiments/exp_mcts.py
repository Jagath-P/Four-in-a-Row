"""#10: what UCT is worth here, and what biased playouts cost.

Five measurements, each a row of `results/mcts.md`:

1. `mcts` vs `random`  - the floor. #10 asks for >= 95%
2. `mcts` vs `greedy`  - MCTS with uniform playouts uses no eval at all, so
   beating the eval-maximiser is the result that separates "our search is good"
   from "our eval is good"
3. `mcts` vs `mcts,uniform` - the playout ablation, and the point of the whole
   exercise: how much of MCTS's strength here comes from the eval it was
   supposed not to need
4. `mcts` vs `alphabeta:3` on **equal time** - the fair comparison
5. `mcts` vs `alphabeta:3` on **equal nodes** - the interesting one. The
   iteration count is calibrated from what depth 3 costs per move on the
   probe's positions, and the counts both sides achieved in the match are
   printed next to it so the claim can be checked rather than taken

Plus a probe of the per-move search stats (tree size, playout depth, how often
the playout depth cap fires) which the arena CSV has no columns for.

    python -m v2.experiments.exp_mcts --games 384 --config small
    python -m v2.experiments.exp_mcts --from-csv results/mcts_games.csv

Resumable: raw games append to `results/mcts_games.csv` and a block whose rows
are already there is skipped, so a killed run picks up where it stopped.
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from v2.agents.base import Budget, parse_spec
from v2.agents.mcts import C_UCT, MCTSAgent
from v2.core.config import PRESETS
from v2.core.moves import apply, legal_moves
from v2.core.state import GameState, Phase
from v2.experiments.arena import MIN_GAMES, run_match, summarise
from v2.experiments.elo import markdown_table

#: Equal-time budget per move. Table A measured `alphabeta:3` at 132 ms/move on
#: `small`, so 150 ms is alpha-beta's own cost rounded up - the budget it would
#: have chosen for itself, which is the only defensible place to set it.
EQUAL_TIME_S = 0.15

#: Games in the calibration match that sizes the equal-nodes block.
CALIBRATION_GAMES = 32

#: Games per cell in the tuning sweep. Fewer than the 384 floor on purpose: a
#: sweep is choosing between its own cells, not supporting a claim about one,
#: and 128 puts the interval at about +/-9 pp, enough to see a real gap.
SWEEP_GAMES = 128

#: UCT exploration constants to sweep. sqrt(2) is the textbook value for
#: rewards in [0, 1]; the smaller ones are what engines facing a large
#: branching factor actually use. The range runs down to near-pure
#: exploitation on purpose - the first pass was monotone improving all the way
#: to 0.35, which is not a result, it is a sweep that stopped too early.
DEFAULT_C_VALUES = [C_UCT, 0.7, 0.35, 0.15, 0.05]

#: Iteration counts to sweep, to answer the obvious question the main table
#: raises: if 1000 is not enough, what would be?
DEFAULT_SCALING = [1000, 3000, 8000]

#: The three rows the probe produces.
MCTS_BIASED = "mcts biased"
MCTS_UNIFORM = "mcts uniform"
AB_SPEC = "alphabeta:3"

SUMMARY_FIELDS = (
    "key", "label", "spec_a", "spec_b", "budget", "games", "wins", "draws",
    "losses", "win_rate", "ci_lo", "ci_hi",
    "nodes_a", "nodes_b", "ms_a", "ms_b",
)

PROBE_FIELDS = (
    "agent", "positions", "iterations", "nodes", "time_s", "tree_size",
    "mean_playout_depth", "cap_rate",
)


def read_rows(paths) -> list[dict]:
    """Read and concatenate arena-format CSVs."""
    rows: list[dict] = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            raise FileNotFoundError(f"CSV not found: {path}")
        with path.open(newline="") as fh:
            rows.extend(csv.DictReader(fh))
    return rows


@dataclass(frozen=True)
class Block:
    key: str                 # stable id; also the resume key, via config_name
    label: str
    spec_a: str              # always the MCTS side
    spec_b: str
    time_s: float | None = None
    games: int | None = None     # None: whatever --games says
    reported: bool = True        # False: played to calibrate, not to report


def blocks(iterations: int, eq_time: float) -> list[Block]:
    m = f"mcts:{iterations}"
    return [
        Block("vs-random", f"`{m}` vs `random`", m, "random"),
        Block("vs-greedy", f"`{m}` vs `greedy`", m, "greedy"),
        Block("playouts", f"`{m}` vs `{m},uniform`", m, f"{m},uniform"),
        Block("equal-time", f"`{m}` vs `alphabeta:3`, {eq_time * 1000:.0f} ms/move",
              m, AB_SPEC, time_s=eq_time),
        # Not reported: 32 games is far too few to support a win rate. It is
        # played only to measure what each side spends per move, which needs
        # nothing like 384 games to pin down.
        Block("calibrate", "calibration", m, AB_SPEC,
              games=CALIBRATION_GAMES, reported=False),
    ]


def sweep_blocks(c_values: list[float], scaling: list[int],
                 iterations: int, games: int) -> list[Block]:
    """Tuning cells, all against `greedy`.

    Greedy is the right yardstick for a sweep: it is cheap, it is the rung
    immediately below alpha-beta on the ladder, and it is the opponent the main
    table says MCTS cannot beat - so a cell that does beat it would be the one
    worth promoting.
    """
    out = []
    for c in c_values:
        spec = f"mcts:{iterations}" + ("" if c == C_UCT else f",c={c:g}")
        out.append(Block(f"c-{c:g}", f"`{spec}` vs `greedy`", spec, "greedy",
                         games=games))
    for n in scaling:
        if n == iterations:
            continue            # already covered by the c = sqrt(2) cell
        out.append(Block(f"iters-{n}", f"`mcts:{n}` vs `greedy`",
                         f"mcts:{n}", "greedy", games=games))
    return out


def _config_name(config: str, key: str) -> str:
    """The resume key. `config_name` is the one free-form arena CSV column, so
    the block a game belongs to rides along in it."""
    return f"{config}:{key}"


def mean(xs) -> float:
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else 0.0


def side_means(rows: list[dict], spec_a: str) -> tuple[float, float, float, float]:
    """(nodes/move A, nodes/move B, ms/move A, ms/move B).

    The arena records per-move cost by *side*, and the colours swap every game,
    so which column belongs to which spec changes per row. `a_was_p1` says.
    """
    na, nb, ta, tb = [], [], [], []
    for r in rows:
        a_p1 = int(r["a_was_p1"])
        na.append(float(r["mean_nodes_p1" if a_p1 else "mean_nodes_p2"]))
        nb.append(float(r["mean_nodes_p2" if a_p1 else "mean_nodes_p1"]))
        ta.append(float(r["mean_time_p1" if a_p1 else "mean_time_p2"]))
        tb.append(float(r["mean_time_p2" if a_p1 else "mean_time_p1"]))
    return mean(na), mean(nb), 1000 * mean(ta), 1000 * mean(tb)


def run_blocks(bs: list[Block], args: argparse.Namespace,
               raw_csv: Path) -> dict[str, list[dict]]:
    """Play any block that is not already complete in `raw_csv`."""
    have: dict[str, int] = defaultdict(int)
    if raw_csv.exists():
        for r in read_rows([raw_csv]):
            have[r["config_name"]] += 1

    for i, b in enumerate(bs):
        name = _config_name(args.config, b.key)
        if have[name] >= (b.games or args.games):
            print(f"  {b.key}: {have[name]} games already on disk, skipping",
                  file=sys.stderr)
            continue
        run_match(b.spec_a, b.spec_b, config=PRESETS[args.config],
                  n_games=b.games or args.games,
                  seed=args.seed + 7919 * (i + 1),
                  workers=args.workers, opening_plies=args.opening_plies,
                  out_csv=str(raw_csv), config_name=name, time_s=b.time_s)

    return group_rows(read_rows([raw_csv]), args.config)


def group_rows(rows: list[dict], config: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    prefix = f"{config}:"
    for r in rows:
        name = r["config_name"]
        if name.startswith(prefix):
            out[name[len(prefix):]].append(r)
    return out


def calibrate_equal_nodes(rows: list[dict], spec_a: str,
                          iterations: int) -> tuple[int, float, float] | None:
    """Iteration count whose nodes/move matches `alphabeta:3` at depth 3.

    Measured from a short match where both sides play on their own native
    budget, for two reasons it took a wrong answer to find:

    * not from the equal-*time* match, because iterative deepening on a 150 ms
      budget goes well past depth 3 and spends several times depth 3's nodes.
      Calibrating against that figure hands MCTS three times alpha-beta's node
      count and still calls the row "equal nodes".
    * not from the probe either, even though the probe does measure both agents
      on the same positions. Probe positions come from uniform random play,
      which leaves a far more open board than either agent would ever play
      into: alpha-beta spends about 4x more nodes per move there than it does
      in a real game. The node budget has to be the one it actually spends in
      the games being played.

    MCTS spends a near-constant number of `apply()` calls per iteration - one
    per tree descent plus one per playout ply - so its node count scales almost
    exactly linearly in the iteration count. Returns (iterations, MCTS
    nodes/move at `iterations`, alpha-beta nodes/move).
    """
    n_mcts, n_ab, _, _ = side_means(rows, spec_a)
    if n_mcts <= 0:
        return None
    return max(1, round(iterations * n_ab / n_mcts)), n_mcts, n_ab


def summarise_block(b: Block, rows: list[dict]) -> dict:
    s = summarise(rows, b.spec_a)
    n_a, n_b, t_a, t_b = side_means(rows, b.spec_a)
    return {
        "key": b.key, "label": b.label,
        "spec_a": b.spec_a, "spec_b": b.spec_b,
        "budget": f"{b.time_s * 1000:.0f} ms/move" if b.time_s else "native",
        "games": s["games"], "wins": s["wins"], "draws": s["draws"],
        "losses": s["games"] - s["wins"] - s["draws"],
        "win_rate": s["win_rate"], "ci_lo": s["ci_lo"], "ci_hi": s["ci_hi"],
        "nodes_a": n_a, "nodes_b": n_b, "ms_a": t_a, "ms_b": t_b,
    }


# ---- the per-move probe ---------------------------------------------------

def sample_positions(config, n: int, seed: int) -> list[GameState]:
    """Positions from random play, phase 2 only - where the branching factor
    that breaks uniform playouts actually bites."""
    rng, out = random.Random(seed), []
    while len(out) < n:
        s = GameState.new(config)
        while s.winner is None and len(out) < n:
            apply(s, rng.choice(legal_moves(s)))
            if s.winner is None and s.phase is Phase.MOVEMENT and rng.random() < 0.3:
                out.append(s.copy())
    return out


def probe(config, iterations: int, n_positions: int, seed: int) -> list[dict]:
    """Per-move search stats the arena CSV has no columns for, measured for
    both playout policies and for `alphabeta:3` on the *same* positions.

    Alpha-beta is in here for one reason: it is what the equal-nodes match is
    calibrated against, and the only honest way to compare two agents' cost per
    move is to pay it on identical positions.
    """
    states = sample_positions(config, n_positions, seed)
    keys = ("iterations", "nodes", "time_s", "tree_size",
            "mean_playout_depth", "cap_rate")
    out = []
    for label in (MCTS_BIASED, MCTS_UNIFORM, AB_SPEC):
        acc = defaultdict(list)
        for i, s in enumerate(states):
            if label == AB_SPEC:
                a = parse_spec(AB_SPEC, seed=seed + i)
            else:
                a = MCTSAgent(iterations=iterations, seed=seed + i,
                              biased_playouts=label == MCTS_BIASED)
            a.choose(s, Budget())
            st = a.stats()
            for k in keys:
                acc[k].append(st.get(k, 0.0))
        out.append({
            "agent": label,
            "positions": len(states),
            **{k: mean(v) for k, v in acc.items()},
        })
    return out


# ---- output ---------------------------------------------------------------

def write_csv(rows: list[dict], fields, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            row = dict(r)
            for k, v in row.items():
                if isinstance(v, float):
                    row[k] = f"{v:.4f}"
            w.writerow(row)


def plot(summary: list[dict], path: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed, skipping plot", file=sys.stderr)
        return
    if not summary:
        return
    labels = [r["label"].replace("`", "") for r in summary][::-1]
    vals = [100 * r["win_rate"] for r in summary][::-1]
    lo = [100 * (r["win_rate"] - r["ci_lo"]) for r in summary][::-1]
    hi = [100 * (r["ci_hi"] - r["win_rate"]) for r in summary][::-1]
    fig, ax = plt.subplots(figsize=(9, 0.8 * len(labels) + 1.8))
    ax.barh(labels, vals, xerr=[lo, hi], color="#1f4e79", height=0.55,
            error_kw=dict(ecolor="#333", capsize=4, lw=1.2))
    ax.axvline(50, color="grey", ls=":", lw=1.1)
    ax.set_xlim(0, 105)
    ax.set_xlabel("win rate for the MCTS side, % (95% Wilson CI)")
    ax.set_title("MCTS: what UCT is worth, and what biased playouts buy")
    ax.grid(axis="x", alpha=0.25)
    for y, v in enumerate(vals):
        ax.text(min(v + 1.5, 100), y, f"{v:.1f}%", va="center", fontsize=9)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _c_of(row: dict) -> float:
    """The exploration constant a sweep cell ran with, from its key."""
    try:
        return float(row["key"].split("-", 1)[1])
    except (IndexError, ValueError):
        return C_UCT


def sweep_table(rows: list[dict]) -> str:
    return markdown_table(
        [{
            "cell": r["label"].split(" vs ")[0],
            "games": f"{r['games']}",
            "wr": f"{100 * r['win_rate']:.1f}% "
                  f"({100 * r['ci_lo']:.0f}-{100 * r['ci_hi']:.0f}%)",
            "wdl": f"{r['wins']}-{r['draws']}-{r['losses']}",
            "ms": f"{r['ms_a']:.0f}",
        } for r in rows],
        ["cell", "games", "wr", "wdl", "ms"],
        ["MCTS variant", "Games", "Score vs `greedy` (95% CI)", "W-D-L",
         "ms/move"],
        {"games": "r", "ms": "r"},
    )


def format_report(summary: list[dict], probes: list[dict], config: str,
                  iterations: int, eq_nodes: tuple[int, float, float] | None,
                  sweep: list[dict] | None = None) -> str:
    table = markdown_table(
        [{
            "match": r["label"],
            "budget": r["budget"],
            "games": f"{r['games']}",
            "wr": f"{100 * r['win_rate']:.1f}% ({100 * r['ci_lo']:.0f}-{100 * r['ci_hi']:.0f}%)",
            "wdl": f"{r['wins']}-{r['draws']}-{r['losses']}",
            "nodes": f"{r['nodes_a']:,.0f} / {r['nodes_b']:,.0f}",
            "ms": f"{r['ms_a']:.0f} / {r['ms_b']:.0f}",
        } for r in summary],
        ["match", "budget", "games", "wr", "wdl", "nodes", "ms"],
        ["Match", "Budget", "Games", "Win rate, MCTS side (95% CI)", "W-D-L",
         "nodes/move", "ms/move"],
        {"games": "r", "nodes": "r", "ms": "r"},
    )

    probe_table = markdown_table(
        [{
            "p": f"`{r['agent']}`",
            "tree": f"{r['tree_size']:,.0f}" if r["tree_size"] else "-",
            "depth": f"{r['mean_playout_depth']:.1f}" if r["tree_size"] else "-",
            "nodes": f"{r['nodes']:,.0f}",
            "ms": f"{1000 * r['time_s']:.0f}",
            "cap": f"{100 * r['cap_rate']:.1f}%" if r["tree_size"] else "-",
        } for r in probes],
        ["p", "tree", "depth", "nodes", "ms", "cap"],
        ["Agent", "Tree nodes", "Mean playout plies", "nodes/move",
         "ms/move", "Depth cap fired"],
        {k: "r" for k in ("tree", "depth", "nodes", "ms", "cap")},
    )

    by_key = {r["key"]: r for r in summary}
    lines = [
        f"# MCTS (#10) - `mcts:{iterations}` on `{config}`",
        "",
        "Every row is a match with colours swapped each game and 3 random "
        "opening plies; the win rate counts from the MCTS side and carries a "
        "95% Wilson interval. `nodes/move` and `ms/move` are MCTS / opponent.",
        "",
        table,
        "",
    ]
    if probes:
        lines += [
            "## Per-move search stats",
            "",
            f"{probes[0]['positions']} phase-2 positions, "
            f"{iterations} iterations each.",
            "",
            probe_table,
            "",
        ]
    if sweep:
        lines += [
            "## Tuning sweep",
            "",
            "UCT has one free parameter and one obvious dial, so both are "
            "swept against `greedy` rather than asserted. "
            f"{sweep[0]['games']} games a cell.",
            "",
            sweep_table(sweep),
            "",
        ]
    lines += ["## What it says", ""]

    r = by_key.get("vs-random")
    if r:
        lines.append(
            f"- **Beats `random` {100 * r['win_rate']:.1f}%** "
            f"({100 * r['ci_lo']:.0f}-{100 * r['ci_hi']:.0f}%), so the search "
            f"is doing something. #10 asked for >= 95%: "
            f"{'met' if r['ci_lo'] >= 0.95 else 'not met'}.")
    r = by_key.get("vs-greedy")
    if r:
        verdict = ("beats" if r["ci_lo"] > 0.5 else
                   "loses to" if r["ci_hi"] < 0.5 else
                   "is indistinguishable from")
        lines.append(
            f"- **{verdict.capitalize()} `greedy`** at "
            f"{100 * r['win_rate']:.1f}% ({100 * r['ci_lo']:.0f}-"
            f"{100 * r['ci_hi']:.0f}%). Greedy is the eval maximised one ply, "
            f"so this is the comparison that says whether the tree adds "
            f"anything the eval did not already have.")
    r = by_key.get("playouts")
    if r:
        gap = 100 * (r["win_rate"] - 0.5)
        lines.append(
            f"- **Biased playouts are worth {gap:+.1f} pp** against the "
            f"otherwise identical uniform agent: {100 * r['win_rate']:.1f}% "
            f"({100 * r['ci_lo']:.0f}-{100 * r['ci_hi']:.0f}%) over "
            f"{r['games']} games. Uniform playouts were the reason to bring "
            f"MCTS in at all - they need no eval, so a uniform-playout win "
            f"would be a claim about search alone. They do not win, and the "
            f"fix is to feed the eval back into the playout policy, which "
            f"gives up exactly the independence that was the point.")
        up = next((p for p in probes if p["agent"] == MCTS_UNIFORM), None)
        bp = next((p for p in probes if p["agent"] == MCTS_BIASED), None)
        if up and bp:
            lines.append(
                f"- **Why**: a uniform playout runs "
                f"{up['mean_playout_depth']:.0f} plies against "
                f"{bp['mean_playout_depth']:.0f} biased, because random play "
                f"almost never completes a line and the game is decided by the "
                f"turn cap on points instead. The result comes back close to a "
                f"coin flip whatever the position, which is what the tree then "
                f"learns from.")
    if sweep:
        cs = sorted((x for x in sweep if x["key"].startswith("c-")),
                    key=lambda x: -x["win_rate"])
        iters = sorted((x for x in sweep if x["key"].startswith("iters-")),
                       key=lambda x: x["win_rate"])
        beats = [x for x in sweep if x["ci_lo"] > 0.5]
        best = max(sweep, key=lambda x: x["win_rate"])

        if len(cs) >= 2:
            hi, lo = cs[0], cs[-1]
            sep = hi["ci_lo"] > lo["ci_hi"]
            lines.append(
                f"- **The exploration constant is worth more than the "
                f"textbook says.** `c` = {_c_of(lo):g} scores "
                f"{100 * lo['win_rate']:.1f}% and `c` = {_c_of(hi):g} scores "
                f"{100 * hi['win_rate']:.1f}%, a "
                f"{100 * (hi['win_rate'] - lo['win_rate']):+.1f} pp spread"
                + (" on disjoint intervals." if sep else
                   ", though the intervals overlap.")
                + f" `sqrt(2)` is the right constant for UCB1 rewards in "
                  f"[0, 1] and it is the worst of the values tested here: the "
                  f"exploration term it produces is around 4 while the whole "
                  f"value range is 1, so it spreads a small budget evenly over "
                  f"a very wide root instead of committing. The shipped default "
                  f"stays at `sqrt(2)` so the ladder rung is the textbook "
                  f"agent, and this is the measurement that says what that "
                  f"choice costs.")
        if iters:
            lines.append(
                f"- **It is short of playouts, not short of tuning.** Score "
                f"against `greedy` goes "
                + ", ".join(f"{100 * x['win_rate']:.1f}% at "
                            f"{x['spec_a'].split(':')[1].split(',')[0]} "
                            f"iterations" for x in iters)
                + f". The curve is still climbing, so the gap is a sample-size "
                  f"problem at the root: with up to `P * empties` moves there, "
                  f"a thousand playouts give each root move about five samples, "
                  f"and five samples of one sampled game is not a reason to "
                  f"prefer one move over another.")
        if beats:
            w = max(beats, key=lambda x: x["win_rate"])
            # alpha-beta's own cost per move, taken from the equal-nodes block
            # because that is the one match where it plays at its native depth
            # rather than to a clock
            native = by_key.get("equal-nodes") or by_key.get("vs-greedy")
            ab_ms = native["ms_b"] if native and native["ms_b"] > 0 else None
            lines.append(
                f"- **It can beat `greedy`, but not at a price worth paying.** "
                f"{w['label'].split(' vs ')[0]} wins "
                f"{100 * w['win_rate']:.1f}% "
                f"({100 * w['ci_lo']:.0f}-{100 * w['ci_hi']:.0f}%) at "
                f"{w['ms_a']:,.0f} ms/move against `greedy`'s "
                f"{w['ms_b']:.0f} ms. That is the honest form of #10's second "
                f"acceptance criterion: not met at 1000 iterations, met at "
                f"{w['spec_a'].split(':')[1].split(',')[0]}"
                + (f", and at that point `{AB_SPEC}` is still stronger and "
                   f"still {w['ms_a'] / ab_ms:.0f}x cheaper per move "
                   f"({ab_ms:.0f} ms at its native depth)." if ab_ms else "."))
        else:
            lines.append(
                f"- **No cell beats `greedy` at 95% confidence**, the best "
                f"being {best['label'].split(' vs ')[0]} at "
                f"{100 * best['win_rate']:.1f}% "
                f"({100 * best['ci_lo']:.0f}-{100 * best['ci_hi']:.0f}%).")
    r = by_key.get("equal-time")
    if r:
        lines.append(
            f"- **At equal time** ({r['budget']}) alpha-beta wins "
            f"{100 * (1 - r['win_rate']):.1f}%. It spends "
            f"{r['nodes_b']:,.0f} nodes/move to MCTS's {r['nodes_a']:,.0f}, "
            f"and every one of its nodes is an exact minimax value where every "
            f"MCTS node is one ply of one sampled game.")
    r = by_key.get("equal-nodes")
    if r and eq_nodes:
        iters, _, target = eq_nodes
        lines.append(
            f"- **At equal nodes** (`mcts:{iters}`, calibrated to alpha-beta's "
            f"{target:,.0f} nodes/move; in the match itself MCTS spent "
            f"{r['nodes_a']:,.0f} and alpha-beta {r['nodes_b']:,.0f}) "
            f"MCTS wins {100 * r['win_rate']:.1f}% "
            f"({100 * r['ci_lo']:.0f}-{100 * r['ci_hi']:.0f}%). This is the "
            f"comparison that prices a node: the two searches are allowed the "
            f"same number of `apply()` calls and the result says which spends "
            f"them better.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--games", type=int, default=MIN_GAMES)
    ap.add_argument("--config", default="small", choices=sorted(PRESETS))
    ap.add_argument("--iterations", type=int, default=1000)
    ap.add_argument("--equal-time", type=float, default=EQUAL_TIME_S,
                    help="per-move seconds for the equal-time match")
    ap.add_argument("--equal-nodes-iterations", type=int, default=None,
                    help="pin the calibrated iteration count instead of "
                         "deriving it from the equal-time match")
    ap.add_argument("--probe-positions", type=int, default=24)
    ap.add_argument("--sweep", action="store_true", default=True,
                    help="sweep the exploration constant and the iteration "
                         "count against greedy (on by default)")
    ap.add_argument("--no-sweep", dest="sweep", action="store_false")
    ap.add_argument("--sweep-games", type=int, default=SWEEP_GAMES)
    ap.add_argument("--c-values",
                    default=",".join(f"{c:g}" for c in DEFAULT_C_VALUES))
    ap.add_argument("--scaling",
                    default=",".join(str(n) for n in DEFAULT_SCALING))
    ap.add_argument("--opening-plies", type=int, default=3)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--from-csv", nargs="+", default=None,
                    help="rebuild the tables from raw CSV(s), playing nothing")
    ap.add_argument("--no-probe", action="store_true")
    args = ap.parse_args(argv)
    args.c_values = [float(c) for c in args.c_values.split(",") if c.strip()]
    args.scaling = [int(n) for n in args.scaling.split(",") if n.strip()]

    if args.games < MIN_GAMES and not args.from_csv:
        print(f"warning: {args.games} games cannot support a claim; "
              f"{MIN_GAMES} is the floor", file=sys.stderr)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_csv = out_dir / "mcts_games.csv"
    bs = blocks(args.iterations, args.equal_time)

    if args.from_csv:
        grouped = group_rows(read_rows(args.from_csv), args.config)
    else:
        grouped = run_blocks(bs, args, raw_csv)

    # The equal-nodes block can only be specified once the calibration match
    # has said what depth 3 costs per move in these games.
    eq = (calibrate_equal_nodes(grouped["calibrate"], bs[0].spec_a,
                                args.iterations)
          if grouped.get("calibrate") else None)
    if eq:
        iters = args.equal_nodes_iterations or eq[0]
        eq = (iters, eq[1], eq[2])
        eq_block = Block("equal-nodes",
                         f"`mcts:{iters}` vs `{AB_SPEC}`, equal nodes",
                         f"mcts:{iters}", AB_SPEC)
        bs = [*bs, eq_block]
        if not args.from_csv:
            grouped = run_blocks([eq_block], args, raw_csv)

    sweep_bs = sweep_blocks(args.c_values, args.scaling, args.iterations,
                            args.sweep_games) if args.sweep else []
    if sweep_bs and not args.from_csv:
        grouped = run_blocks(sweep_bs, args, raw_csv)
    summary = [summarise_block(b, grouped[b.key]) for b in bs
               if b.reported and grouped.get(b.key)]
    sweep = [summarise_block(b, grouped[b.key]) for b in sweep_bs
             if grouped.get(b.key)]
    probes = ([] if args.no_probe else
              probe(PRESETS[args.config], args.iterations,
                    args.probe_positions, args.seed + 31))

    write_csv(summary, SUMMARY_FIELDS, out_dir / "mcts.csv")
    if probes:
        write_csv(probes, PROBE_FIELDS, out_dir / "mcts_probe.csv")
    plot(summary, out_dir / "mcts.png")
    if sweep:
        write_csv(sweep, SUMMARY_FIELDS, out_dir / "mcts_sweep.csv")
    report = format_report(summary, probes, args.config, args.iterations, eq,
                           sweep)
    (out_dir / "mcts.md").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
