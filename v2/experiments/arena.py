"""The match runner every results table comes out of. TODO(#11).

Four things it must get right, because all four are ways to produce numbers
that look fine and mean nothing:

1. random_opening_plies - deterministic bots play one game 384 times otherwise
2. colour swapping - P1 has an advantage, so an unswapped match measures the
   advantage rather than the agents
3. sample size - SE on a win rate is sqrt(p(1-p)/n). n=10 is +/-31% at 95% and
   cannot distinguish anything; n=384 is about +/-5%. 384 is the floor
4. seeding - every game's seed in the CSV so a surprising game can be replayed
"""
from __future__ import annotations

from v2.core.config import STANDARD, GameConfig

#: Minimum games per match. Anything less cannot support a claim.
MIN_GAMES = 384

CSV_FIELDS = (
    "game_idx", "seed", "agent_p1", "agent_p2", "config_name", "N", "K", "P",
    "S", "M", "opening", "move_type", "drop_rule", "phase2_first",
    "winner", "score_p1", "score_p2", "plies", "phase2_turns_p1",
    "phase2_turns_p2", "first_scorer", "terminal_reason",
    "mean_time_p1", "mean_time_p2", "mean_nodes_p1", "mean_nodes_p2",
)


def run_match(spec_a: str, spec_b: str, config: GameConfig = STANDARD,
              n_games: int = MIN_GAMES, seed: int = 0, workers: int = 4,
              random_opening_plies: int = 3, out_csv: str | None = None) -> list:
    """Play `n_games` with colours swapped every other game. TODO(#11).

    Appends to `out_csv`, never overwrites - a crashed 10-hour run that loses
    its results is the worst outcome in this milestone.
    """
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    """CLI. TODO(#11).

    python -m v2.experiments.arena --a alphabeta:3 --b greedy \\
        --games 384 --config standard --out results/ladder.csv
    """
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
