"""The agent interface. Fully implemented except where marked."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from v2.core.moves import Move
from v2.core.state import GameState


@dataclass(frozen=True)
class Budget:
    """How much thinking an agent is allowed. Only set what applies."""
    depth: int | None = None
    time_s: float | None = None
    nodes: int | None = None
    iterations: int | None = None   # MCTS

    @staticmethod
    def of_depth(d: int) -> "Budget":
        return Budget(depth=d)

    @staticmethod
    def of_time(s: float) -> "Budget":
        return Budget(time_s=s)


@runtime_checkable
class Agent(Protocol):
    """Every bot implements this. `stats()` feeds the nodes/move and s/move
    columns of every results table, so fill it in even if some fields stay 0.

    `wants_swap` is optional; agents that do not define it get the default
    policy below.
    """
    name: str

    def choose(self, state: GameState, budget: Budget) -> Move: ...

    def stats(self) -> dict: ...


def default_wants_swap(state: GameState) -> bool:
    """Should the player to move take the pie-rule swap? The default policy.

    This reads the pie rule literally. The placer is meant to choose an opening
    they would be content to hand over, so the question is not "is having a
    piece on the board better than not having one" - it always is, and a policy
    asking that swaps every game and measures nothing - but "was that placement
    too good to leave standing".

    With exactly one piece down, the value of a placement in a connect game is
    its centrality, and centrality is counted exactly by how many K-windows run
    through the cell. So the swap is taken when the placement sits above the
    median cell by that count. No weights, no search: the one position where
    this decision is made has a single piece on it, and nothing a weight could
    say about it is better grounded than the window count.
    """
    from v2.core.lines import patterns_for   # core imports base; top-level cycles
    from v2.core.state import EMPTY

    cfg = state.config
    placed = next((c for c, v in enumerate(state.board) if v != EMPTY), None)
    if placed is None:
        return False
    by_cell = patterns_for(cfg).by_cell
    counts = sorted(len(by_cell[c]) for c in range(cfg.cells))
    return len(by_cell[placed]) > counts[len(counts) // 2]


def wants_swap(agent, state: GameState) -> bool:
    """The agent's own pie-rule policy if it has one, else the default.

    Asked by the referee rather than returned from `choose`, and deliberately
    not a member of `legal_moves`. The swap exchanges which *agent* sits on
    which side, which is not a property of `GameState` at all: `apply()` cannot
    perform it, a search cannot model it, and an agent cannot return it as a
    move without the referee special-casing the answer. Asking directly is the
    smaller and more honest interface - see #31, which is the bug report for
    the version of this that did not exist.
    """
    own = getattr(agent, "wants_swap", None)
    if own is not None:
        return bool(own(state))
    return default_wants_swap(state)


#: Flags understood after the depth in an alphabeta spec, mapped to the
#: constructor keyword they set. Table B (#13) drives its rows through these.
_AB_FLAGS = {
    "no-ordering": ("ordering", False),
    "no-tt": ("tt", False),
    "no-iterative": ("iterative", False),
    "no-filter": ("candidate_filter", False),
    "no-beam": ("beam", None),
    "plain": None,  # expands to all of the above
}


def parse_spec(spec: str, seed: int = 0, weights: dict | None = None) -> Agent:
    """Build an agent from a string.

    One parser shared by the arena, the experiments and the web UI, so a spec
    written in a CLI flag means the same thing everywhere:

        random
        greedy
        minimax:3
        alphabeta:4
        alphabeta:4,no-tt,no-ordering
        alphabeta:3,plain          -- every optional feature off
        alphabeta:4,beam=40        -- beam width
        alphabeta:4,radius=3       -- candidate filter radius
        mcts:1000
        mcts:1000,uniform          -- unbiased playouts
        mcts:1000,c=0.7            -- UCT exploration constant

    `seed` is threaded into the agent so parallel arena workers never share an
    RNG, and `weights` lets the eval ablation (#14) swap the weight dict
    without going through a file.
    """
    # imported here: these modules import base, so a top-level import cycles
    from v2.agents.alphabeta import AlphaBetaAgent
    from v2.agents.greedy import GreedyAgent
    from v2.agents.mcts import MCTSAgent
    from v2.agents.minimax import MinimaxAgent
    from v2.agents.random_agent import RandomAgent

    head, _, rest = spec.strip().partition(":")
    head = head.strip().lower()
    parts = [p.strip() for p in rest.split(",") if p.strip()]

    def number(default: int) -> int:
        if not parts:
            return default
        try:
            return int(parts[0])
        except ValueError:
            raise ValueError(f"{spec!r}: expected a number after {head!r}, "
                             f"got {parts[0]!r}") from None

    if head == "random":
        return RandomAgent(seed=seed)
    if head == "greedy":
        return GreedyAgent(seed=seed, weights=weights)
    if head == "minimax":
        return MinimaxAgent(depth=number(2), weights=weights, seed=seed)
    if head == "mcts":
        iterations = number(1000)
        kw: dict = {}
        flags = set()
        for flag in parts[1:]:
            key, _, value = flag.partition("=")
            if key == "c" and value:
                kw["c"] = float(value)      # #10 sweeps this
            elif flag in ("uniform", "biased"):
                flags.add(flag)
            else:
                raise ValueError(f"{spec!r}: unknown mcts flag {flag!r}; "
                                 f"expected uniform, biased or c=N")
        return MCTSAgent(iterations=iterations, seed=seed, weights=weights,
                         biased_playouts="uniform" not in flags, **kw)
    if head == "alphabeta":
        kwargs: dict = {"depth": number(3), "weights": weights, "seed": seed}
        for flag in parts[1:]:
            key, _, value = flag.partition("=")
            if key == "beam" and value:
                kwargs["beam"] = int(value)
            elif key == "radius" and value:
                kwargs["candidate_radius"] = int(value)
            elif key == "plain":
                for f, pair in _AB_FLAGS.items():
                    if pair:
                        kwargs[pair[0]] = pair[1]
            elif key in _AB_FLAGS and _AB_FLAGS[key]:
                k, v = _AB_FLAGS[key]
                kwargs[k] = v
            else:
                raise ValueError(
                    f"{spec!r}: unknown alphabeta flag {flag!r}; "
                    f"expected one of {sorted(_AB_FLAGS)} or beam=N / radius=N")
        return AlphaBetaAgent(**kwargs)

    raise ValueError(f"unknown agent spec {spec!r}; expected one of "
                     f"random, greedy, minimax:D, alphabeta:D, mcts:N")
