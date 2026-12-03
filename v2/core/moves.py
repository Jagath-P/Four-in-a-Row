"""Move generation and the apply/undo pair.

`apply` mutates the state and returns an UndoRecord; `undo` puts it back
exactly. Not copy-on-write: a depth-4 search visits millions of nodes and
copying the board at each one is the difference between depth 4 and depth 2.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from v2.core.config import DropRule, GameConfig, MoveType
from v2.core.lines import clear_runs, runs_through, would_complete_line
from v2.core.openings import phase2_first_player, placement_schedule
from v2.core.state import EMPTY, NEIGHBOURS, P1, P2, GameState, Phase, in_bounds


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


_NEIGH: dict[GameConfig, tuple[tuple[int, ...], ...]] = {}
_SCHED: dict[GameConfig, tuple[list[int], int]] = {}


def neighbours_for(config: GameConfig) -> tuple[tuple[int, ...], ...]:
    """`neighbours[cell]` = the up-to-8 king-move neighbours of `cell`."""
    nb = _NEIGH.get(config)
    if nb is None:
        N = config.N
        nb = _NEIGH[config] = tuple(
            tuple((r + dr) * N + c + dc for dr, dc in NEIGHBOURS if in_bounds(r + dr, c + dc, N))
            for r, c in (divmod(i, N) for i in range(N * N)))
    return nb


def schedule_for(config: GameConfig) -> tuple[list[int], int]:
    """(placement schedule, first player of phase 2), cached per config."""
    s = _SCHED.get(config)
    if s is None:
        sched = placement_schedule(config)
        s = _SCHED[config] = (sched, phase2_first_player(config, sched))
    return s


PASS_MOVE = Move(MoveKind.PASS)
_TABLES: dict[GameConfig, tuple] = {}


def _move_tables(config: GameConfig) -> tuple:
    """Prebuilt Move objects: (place[t], drop[t], move[f][t]).

    Move is immutable, so the same instance can be handed out every time.
    Building ~440 fresh dataclasses per node was most of the search's cost.
    """
    t = _TABLES.get(config)
    if t is None:
        n = config.cells
        t = _TABLES[config] = (
            tuple(Move(MoveKind.PLACE, -1, i) for i in range(n)),
            tuple(Move(MoveKind.DROP, -1, i) for i in range(n)),
            tuple(tuple(Move(MoveKind.MOVE, f, i) for i in range(n)) for f in range(n)))
    return t


def legal_moves(state: GameState) -> list[Move]:
    """Every legal move for `state.to_move`. Never returns an empty list.

    Phase 1 (PLACE): every empty cell except those where `would_complete_line`
    is true. If that leaves nothing, the Q1 fallback from
    docs/OPEN_QUESTIONS.md applies: the only move is PASS, which forfeits the
    piece to the player's reserve.

    Phase 2, exactly one of:
      MOVE  - one of your pieces to any empty cell (TELEPORT), or to one of the
              8 neighbours (ONE_STEP)
      DROP  - from reserve onto an empty cell adjacent to one of your own
              (ADJACENT) or any empty cell (ANYWHERE); anywhere if you have no
              pieces on the board
      PASS  - only when nothing above is legal
    """
    if state.winner is not None:
        return [PASS_MOVE]
    board, me, cfg = state.board, state.to_move, state.config
    place, drop, move = _move_tables(cfg)
    if state.phase is Phase.PLACEMENT:
        out = [place[i] for i, v in enumerate(board)
               if v == EMPTY and not would_complete_line(state, me, i)]
        return out or [PASS_MOVE]

    empties = [i for i, v in enumerate(board) if v == EMPTY]
    mine = [i for i, v in enumerate(board) if v == me]
    out: list[Move] = []
    if cfg.move_type is MoveType.TELEPORT:
        for f in mine:
            row = move[f]
            out += [row[t] for t in empties]
    else:
        nb = neighbours_for(cfg)
        for f in mine:
            row = move[f]
            out += [row[t] for t in nb[f] if board[t] == EMPTY]
    if state.reserves[me] > 0:
        if cfg.drop_rule is DropRule.ANYWHERE or not mine:
            targets = empties
        else:
            nb = neighbours_for(cfg)
            targets = [t for t in empties if any(board[j] == me for j in nb[t])]
        out += [drop[t] for t in targets]
    return out or [PASS_MOVE]


def apply(state: GameState, move: Move) -> UndoRecord:
    """Play `move`, mutating `state`.

    Order of operations, which matters:
      1. move/place/drop the piece and update the Zobrist key incrementally
      2. find runs for the mover, clear them, credit points and reserve
      3. increment turns_used (phase 2 only)
      4. phase transition if placement just finished
      5. set `winner` if someone reached S, or if the cap is now exhausted
      6. hand the turn over (phase 1 follows the opening's schedule)
    """
    me = state.to_move
    z = state.zobrist
    board = state.board
    rec = UndoRecord(move, me, prev_phase=state.phase, prev_to_move=me,
                     prev_key=state.zobrist_key, prev_reserve=state.reserves[me],
                     prev_turns_used=state.turns_used[me],
                     prev_placements_made=state.placements_made,
                     prev_winner=state.winner)
    key = state.zobrist_key ^ z.to_move[me] ^ z.phase[state.phase]
    kind = move.kind

    # 1. the piece itself
    if kind is MoveKind.PLACE:
        board[move.to] = me
        key ^= z.cell[move.to][me]
    elif kind is MoveKind.MOVE:
        board[move.frm] = EMPTY
        board[move.to] = me
        key ^= z.cell[move.frm][me] ^ z.cell[move.to][me]
    elif kind is MoveKind.DROP:
        r = state.reserves[me]
        key ^= z.reserves[me][r] ^ z.reserves[me][r - 1]
        state.reserves[me] = r - 1
        board[move.to] = me
        key ^= z.cell[move.to][me]
    elif kind is MoveKind.PASS and state.phase is Phase.PLACEMENT:
        # Q1 fallback: no legal placement, the piece goes to reserve instead
        r = state.reserves[me]
        key ^= z.reserves[me][r] ^ z.reserves[me][r + 1]
        state.reserves[me] = r + 1
    elif kind is MoveKind.SWAP:
        raise ValueError("SWAP is handled by the referee, not apply()")
    state.zobrist_key = key

    # 2. clearing - only the destination can be in a new run (see lines.py)
    if move.to >= 0 and state.phase is Phase.MOVEMENT:
        runs = runs_through(state, me, move.to)
        if runs:
            rec.cleared = [(c, me) for c in {c for run in runs for c in run}]
            rec.points = clear_runs(state, me, runs)
    key = state.zobrist_key

    cfg = state.config
    if state.phase is Phase.PLACEMENT:
        state.placements_made += 1
        sched, first2 = schedule_for(cfg)
        if state.placements_made >= len(sched):
            # 4. placement is over
            state.phase = Phase.MOVEMENT
            nxt = first2
        else:
            nxt = sched[state.placements_made]
    else:
        # 3. turn counting
        t = state.turns_used[me]
        key ^= z.turns_used[me][t] ^ z.turns_used[me][t + 1]
        state.turns_used[me] = t + 1
        nxt = 3 - me

    # 5. game end
    if state.scores[me] >= cfg.S:
        state.winner = me
    elif (state.phase is Phase.MOVEMENT and state.turns_used[P1] >= cfg.M
          and state.turns_used[P2] >= cfg.M):
        s1, s2 = state.scores[P1], state.scores[P2]
        state.winner = P1 if s1 > s2 else P2 if s2 > s1 else 0
    if state.winner is not None:
        state.phase = Phase.OVER

    # 6. hand over
    state.to_move = nxt
    state.zobrist_key = key ^ z.to_move[nxt] ^ z.phase[state.phase]
    return rec


def undo(state: GameState, rec: UndoRecord) -> None:
    """Exactly reverse `apply`, Zobrist key included."""
    me, move, board = rec.player, rec.move, state.board
    for c, p in rec.cleared:
        board[c] = p
    if rec.points:
        state.scores[me] -= rec.points
    kind = move.kind
    if kind is MoveKind.PLACE or kind is MoveKind.DROP:
        board[move.to] = EMPTY
    elif kind is MoveKind.MOVE:
        board[move.to] = EMPTY
        board[move.frm] = me
    state.reserves[me] = rec.prev_reserve
    state.turns_used[me] = rec.prev_turns_used
    state.placements_made = rec.prev_placements_made
    state.phase = rec.prev_phase
    state.to_move = rec.prev_to_move
    state.winner = rec.prev_winner
    state.zobrist_key = rec.prev_key


def is_terminal(state: GameState) -> bool:
    return state.winner is not None
