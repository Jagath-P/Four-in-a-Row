"""Game configuration. Fully implemented - do not change the field names."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Opening(Enum):
    ALTERNATE = "alternate"
    ONE_TWO_TWO = "1-2-2"
    PIE = "pie"


class MoveType(Enum):
    TELEPORT = "teleport"
    ONE_STEP = "one_step"


class DropRule(Enum):
    ADJACENT = "adjacent"
    ANYWHERE = "anywhere"


class Phase2First(Enum):
    """Who takes the first turn of phase 2."""
    P1 = "p1"
    P2 = "p2"
    NOT_LAST = "not-last"  # whoever did not place the final piece


@dataclass(frozen=True)
class GameConfig:
    N: int = 8               # board side
    K: int = 5               # pieces in a row that make a line
    P: int = 10              # pieces per player
    S: int = 3               # points needed to win
    M: int = 50              # max phase-2 turns per player
    opening: Opening = Opening.ONE_TWO_TWO
    move_type: MoveType = MoveType.TELEPORT
    drop_rule: DropRule = DropRule.ADJACENT
    phase2_first: Phase2First = Phase2First.NOT_LAST

    def __post_init__(self) -> None:
        if not 6 <= self.N <= 10:
            raise ValueError(f"N must be 6..10, got {self.N}")
        if not 4 <= self.K <= 6:
            raise ValueError(f"K must be 4..6, got {self.K}")
        if self.P < self.K + 2:
            raise ValueError(f"P must be >= K+2 = {self.K + 2}, got {self.P}")
        if self.P % 2 != 0:
            # keeps the 1-2-2 schedule well defined; see docs/OPEN_QUESTIONS.md Q4
            raise ValueError(f"P must be even, got {self.P}")
        if 2 * self.P > self.N * self.N:
            raise ValueError(f"2*P={2 * self.P} does not fit in {self.N}x{self.N}")
        if not 1 <= self.S <= 5:
            raise ValueError(f"S must be 1..5, got {self.S}")
        if self.M < 1:
            raise ValueError(f"M must be >= 1, got {self.M}")
        if self.K > self.N:
            raise ValueError(f"K={self.K} cannot exceed N={self.N}")

    @property
    def cells(self) -> int:
        return self.N * self.N

    @property
    def occupancy(self) -> float:
        """Fraction of the board filled once placement ends."""
        return 2 * self.P / self.cells

    def to_dict(self) -> dict:
        return {
            "N": self.N, "K": self.K, "P": self.P, "S": self.S, "M": self.M,
            "opening": self.opening.value,
            "move_type": self.move_type.value,
            "drop_rule": self.drop_rule.value,
            "phase2_first": self.phase2_first.value,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "GameConfig":
        return cls(
            N=d["N"], K=d["K"], P=d["P"], S=d["S"], M=d["M"],
            opening=Opening(d["opening"]),
            move_type=MoveType(d["move_type"]),
            drop_rule=DropRule(d["drop_rule"]),
            phase2_first=Phase2First(d["phase2_first"]),
        )


#: The config the game ships as. Experiments default to this.
STANDARD = GameConfig()

#: Demo preset: shortest possible game, for showing the whole arc in the
#: presentation. NOT for experiments - S=1 means the first line wins outright,
#: and since the 1-2-2 schedule ends on P1, NOT_LAST hands P2 the first phase-2
#: move and therefore the game. Measured: P1 wins 12.8% (384 games,
#: greedy v greedy). Use SMALL for cheap experiment cells instead.
QUICK = GameConfig(N=6, K=4, P=6, S=1, M=30)

#: The cheap experiment config. Balanced and short: P1 wins 50.3%
#: (45.3-55.2, 384 games, greedy v greedy), 21.7 plies average, no draws, the
#: turn cap never binds. Roughly 70x faster per game than STANDARD at the same
#: search depth, which is what makes 384 games per cell affordable everywhere.
SMALL = GameConfig(N=6, K=4, P=8, S=2, M=30)

PRESETS = {"standard": STANDARD, "small": SMALL, "quick": QUICK,
           "large": GameConfig(N=10, K=6, P=12, S=3, M=60)}

#: Configs the experiments should use. QUICK is excluded deliberately.
EXPERIMENT_PRESETS = {"standard": STANDARD, "small": SMALL}
