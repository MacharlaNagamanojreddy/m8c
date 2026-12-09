"""Durable, sequential LangGraph runner for persisted workflow plans.

The graph is intentionally a small dispatcher. The database remains the authority for
workflow, step, tool, and approval state; checkpoints make graph progress recoverable.
"""

from __future__ import annotations

import uuid
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph


class RunState(TypedDict, total=False):
    workflow_id: str
    owner_id: str
    stop_reason: str | None


def build_graph(step_runner):
    """Build a graph that advances one persisted step at a time."""

    def advance(state: RunState) -> dict[str, Any]:
        result = step_runner(uuid.UUID(state["workflow_id"]), uuid.UUID(state["owner_id"]))
        return {"stop_reason": result.get("stop_reason")}

    graph = StateGraph(RunState)
    graph.add_node("advance", advance)
    graph.add_edge(START, "advance")
    graph.add_conditional_edges(
        "advance",
        lambda state: END if state.get("stop_reason") else "advance",
        {END: END, "advance": "advance"},
    )
    return graph


def run_graph(step_runner, *, workflow_id: str, owner_id: str, thread_id: str, database_url: str):
    """Run to a pause or terminal state, persisting graph state in PostgreSQL."""
    try:
        from langgraph.checkpoint.postgres import PostgresSaver
    except ImportError as exc:  # deployment dependency error, never silently run in-memory
        raise RuntimeError("PostgreSQL LangGraph checkpoint support is not installed.") from exc

    # LangGraph's psycopg saver accepts libpq URLs, while the app uses SQLAlchemy URLs.
    conn_string = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    with PostgresSaver.from_conn_string(conn_string) as checkpointer:
        app = build_graph(step_runner).compile(checkpointer=checkpointer)
        return app.invoke(
            {"workflow_id": workflow_id, "owner_id": owner_id, "stop_reason": None},
            config={"configurable": {"thread_id": thread_id}},
        )


def setup_checkpointer(database_url: str) -> None:
    """Create checkpoint tables/indexes before serving requests (outside request txns)."""
    from langgraph.checkpoint.postgres import PostgresSaver

    conn_string = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    with PostgresSaver.from_conn_string(conn_string) as checkpointer:
        checkpointer.setup()
