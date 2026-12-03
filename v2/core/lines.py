"""Line detection and clearing. TODO(#3).

Patterns are precomputed once per config. They are called *patterns* rather
than *windows* because the TA raised square shapes as an alternative scoring
shape; keeping the type general makes that an afternoon later instead of a
rewrite.
"""
from __future__ import annotations

from dataclasses import dataclass

from v2.core.config import GameConfig
from v2.core.state import GameState


@dataclass(frozen=True)
class Patterns:
    """All scoring shapes for a config, plus a reverse index by cell."""
    shapes: tuple[tuple[int, ...], ...]       # each is a tuple of K flat cell indices
    by_cell: tuple[tuple[int, ...], ...]      # cell -> indices into `shapes`

    def __len__(self) -> int:
        return len(self.shapes)


def build_patterns(config: GameConfig) -> Patterns:
    """Every run of K cells along a row, column or either diagonal. TODO(#3).

    `by_cell[i]` must list every shape containing cell i. The eval (#7) and the
    phase-1 legality check both depend on it; a full board scan instead is the
    difference between a usable bot and an unusable one.
    """
    raise NotImplementedError


def patterns_for(config: GameConfig) -> Patterns:
    """Cached accessor, so a config is only ever analysed once. TODO(#3)."""
    raise NotImplementedError


def find_runs(state: GameState, player: int) -> list[list[int]]:
    """Every *maximal* run of >= K of `player`'s pieces. TODO(#3).

    Maximal matters: a run of K+1 is one line worth one point, and the whole
    run is removed. Returns a list of cell-index lists.
    """
    raise NotImplementedError


def clear_runs(state: GameState, player: int, runs: list[list[int]]) -> int:
    """Remove the union of `runs`, credit the points, return the points. TODO(#3).

    One point per run. Two crossing runs score 2 and the shared cell is removed
    once. Every removed cell adds one piece to `player`'s reserve.

    No loop: clears cannot cascade. Removing pieces can only shorten or split
    runs, never lengthen one, so no clear can create a new run of K for either
    player. Find once, clear once.
    """
    raise NotImplementedError


def would_complete_line(state: GameState, player: int, cell: int) -> bool:
    """Would putting `player` on `cell` make K or more in a row? TODO(#3).

    Used by the phase-1 legality filter. Check only the shapes containing
    `cell` via `Patterns.by_cell`.
    """
    raise NotImplementedError
