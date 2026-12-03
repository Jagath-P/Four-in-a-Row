"""Move generation and the apply/undo pair. TODO(#3).

`apply` mutates the state and returns an UndoRecord; `undo` puts it back
exactly. Not copy-on-write: a depth-4 search visits millions of nodes and
copying the board at each one is the difference between depth 4 and depth 2.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from v2.core.state import GameState, Phase


class MoveKind(Enum):
    PLACE = "place"    # phase 1: put a new piece on an empty cell
    MOVE = "move"      # phase 2: pick a piece up and put it on an empty cell
    DROP = "drop"      # phase 2: bring a reserve piece back onto the board
    PASS = "pass"      # phase 2: legal only when nothing else is
    SWAP = "swap"      # pie-rule opening only: P2 takes P1's side


@dataclass(frozen=True, slots=True)
class Move:
    kind: MoveKind
    frm: int = -1      # source cell, MOVE only
    to: int = -1       # destination cell, PLACE / MOVE / DROP

    def __str__(self) -> str:
        if self.kind is MoveKind.MOVE:
            return f"move {self.frm}->{self.to}"
        if self.kind in (MoveKind.PLACE, MoveKind.DROP):
            return f"{self.kind.value} {self.to}"
        return self.kind.value

    def to_dict(self) -> dict:
        return {"kind": self.kind.value, "frm": self.frm, "to": self.to}

    @classmethod
    def from_dict(cls, d: dict) -> "Move":
        return cls(MoveKind(d["kind"]), d.get("frm", -1), d.get("to", -1))


@dataclass(slots=True)
class UndoRecord:
    """Everything `apply` changed, so `undo` can put it all back."""
    move: Move
    player: int
    cleared: list[tuple[int, int]] = field(default_factory=list)  # (cell, player)
    points: int = 0
    prev_phase: Phase = Phase.PLACEMENT
    prev_to_move: int = 0
    prev_key: int = 0
    prev_reserve: int = 0
    prev_turns_used: int = 0
    prev_placements_made: int = 0
    prev_winner: int | None = None


def legal_moves(state: GameState) -> list[Move]:
    """Every legal move for `state.to_move`. Never returns an empty list. TODO(#3).

    Phase 1 (PLACE): every empty cell except those where `would_complete_line`
    is true. If that leaves nothing, apply the Q1 fallback from
    docs/OPEN_QUESTIONS.md - the player forfeits the piece to their reserve.

    Phase 2, exactly one of:
      MOVE  - one of your pieces to any empty cell (TELEPORT), or to one of the
              8 neighbours (ONE_STEP)
      DROP  - from reserve onto an empty cell adjacent to one of your own
              (ADJACENT) or any empty cell (ANYWHERE); anywhere if you have no
              pieces on the board
      PASS  - only when nothing above is legal
    """
    raise NotImplementedError


def apply(state: GameState, move: Move) -> UndoRecord:
    """Play `move`, mutating `state`. TODO(#3).

    Order of operations, which matters:
      1. move/place/drop the piece and update the Zobrist key incrementally
      2. find_runs for the mover, clear them, credit points and reserve
      3. increment turns_used (phase 2 only)
      4. phase transition if placement just finished
      5. set `winner` if someone reached S, or if the cap is now exhausted
      6. flip to_move
    """
    raise NotImplementedError


def undo(state: GameState, rec: UndoRecord) -> None:
    """Exactly reverse `apply`, Zobrist key included. TODO(#3)."""
    raise NotImplementedError


def is_terminal(state: GameState) -> bool:
    return state.winner is not None
