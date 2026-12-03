"""Every frozen name exists and is importable. Guards against someone renaming
a field and breaking four people at once."""
import inspect


def test_core_interface():
    from v2.core import lines, moves, openings, referee, state
    for fn, params in [
        (moves.legal_moves, ["state"]),
        (moves.apply, ["state", "move"]),
        (moves.undo, ["state", "rec"]),
        (lines.find_runs, ["state", "player"]),
        (lines.clear_runs, ["state", "player", "runs"]),
        (lines.would_complete_line, ["state", "player", "cell"]),
        (lines.build_patterns, ["config"]),
        (openings.placement_schedule, ["config"]),
    ]:
        assert list(inspect.signature(fn).parameters) == params, fn.__name__
    assert list(inspect.signature(referee.play_game).parameters)[:5] == [
        "agent_a", "agent_b", "config", "seed", "random_opening_plies"]
    for f in ("config", "board", "to_move", "phase", "reserves", "scores",
              "turns_used", "placements_made", "zobrist_key", "winner"):
        assert f in state.GameState.__dataclass_fields__, f


def test_record_and_agent_interface():
    from v2.agents.base import Agent, Budget
    from v2.core.referee import GameRecord
    for f in ("config", "seed", "agent_names", "winner", "final_scores", "plies",
              "phase2_turns", "first_scorer", "score_events", "moves",
              "per_move_time", "per_move_nodes", "terminal_reason"):
        assert f in GameRecord.__dataclass_fields__, f
    assert {"depth", "time_s", "nodes", "iterations"} <= set(Budget.__dataclass_fields__)
    assert hasattr(Agent, "choose") and hasattr(Agent, "stats")


def test_every_agent_class_exists():
    from v2.agents.alphabeta import AlphaBetaAgent
    from v2.agents.greedy import GreedyAgent
    from v2.agents.mcts import MCTSAgent
    from v2.agents.minimax import MinimaxAgent
    from v2.agents.random_agent import RandomAgent
    for cls in (RandomAgent, GreedyAgent, MinimaxAgent, AlphaBetaAgent, MCTSAgent):
        a = cls()
        assert isinstance(a.name, str) and a.name
        assert callable(a.choose) and callable(a.stats)
