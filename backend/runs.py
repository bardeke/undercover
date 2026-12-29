"""Runs of the agent, with their cap, to-do list and summary."""

import json
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from backend.claim_records import claims_with_status
from backend.clock import now
from backend.db import Database
from backend.failures import record_failure
from backend.models import NewFailure, NewRun, NewSummary, NewTodos, Run, Status
from backend.stale_writes import refuse_stale

router = APIRouter()

STOPPED = "Stopped before it finished."


def run_fields(row: sqlite3.Row) -> Run:
    """Turn a row of the runs table into a run."""
    return Run(**{**dict(row), "todos": json.loads(row["todos"])})


def find_run(connection: sqlite3.Connection, run_id: int) -> Run:
    """Return one run, or a 404 if there's no such run."""
    row = connection.execute(
        "SELECT * FROM runs WHERE run_id = ?", (run_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no run {run_id}")
    return run_fields(row)


def unfinished_run(run_id: int, connection: Database) -> Run:
    """Return the run the path names if it hasn't finished, as a FastAPI dependency."""
    run = find_run(connection, run_id)
    if run.finished_at is not None:
        raise HTTPException(409, f"Run {run_id} has finished")
    return run


def stop_earlier_runs(connection: sqlite3.Connection, run_id: int) -> None:
    """Finish any earlier run left open, and fail each claim it left in progress.

    A claim that moves on while this runs is left as it is.
    """
    with connection:
        connection.execute(
            "UPDATE runs SET finished_at = ?, summary = ?"
            " WHERE finished_at IS NULL AND run_id != ?",
            (now(), STOPPED, run_id),
        )
    for claim in claims_with_status(connection, Status.IN_PROGRESS):
        record_failure(
            connection,
            claim,
            NewFailure(thread_id=f"run-{run_id}", reason="the run working it stopped"),
        )


@router.post("/runs", operation_id="start_run")
def start_run(new_run: NewRun, connection: Database) -> Run:
    """Start a run of the agent, cleaning up after any run that stopped part way."""
    with connection:
        row = connection.execute(
            "INSERT INTO runs (cap, started_at, todos) VALUES (?, ?, '[]')"
            " RETURNING run_id",
            (new_run.cap, now()),
        ).fetchone()
    stop_earlier_runs(connection, row["run_id"])
    return find_run(connection, row["run_id"])


@router.get("/runs/current", operation_id="get_current_run")
def get_current_run(connection: Database) -> Run | None:
    """Get the latest run of the agent, with its to-do list, or null before any."""
    row = connection.execute("SELECT * FROM runs ORDER BY run_id DESC").fetchone()
    return None if row is None else run_fields(row)


@router.put("/runs/{run_id}/todos", operation_id="write_todos")
def write_todos(
    run: Annotated[Run, Depends(unfinished_run)],
    todos: NewTodos,
    connection: Database,
) -> Run:
    """Replace the to-do list of a run that hasn't finished."""
    with connection:
        cursor = connection.execute(
            "UPDATE runs SET todos = ? WHERE run_id = ? AND finished_at IS NULL",
            (json.dumps(todos.model_dump(mode="json")["todos"]), run.run_id),
        )
    if cursor.rowcount == 0:
        refuse_stale(
            f"Run {run.run_id}", lambda: unfinished_run(run.run_id, connection)
        )
    return find_run(connection, run.run_id)


@router.post("/runs/{run_id}/finish", operation_id="finish_run")
def finish_run(
    run: Annotated[Run, Depends(unfinished_run)],
    summary: NewSummary,
    connection: Database,
) -> Run:
    """Finish a run with its summary for the handlers."""
    with connection:
        cursor = connection.execute(
            "UPDATE runs SET finished_at = ?, summary = ?"
            " WHERE run_id = ? AND finished_at IS NULL",
            (now(), summary.summary, run.run_id),
        )
    if cursor.rowcount == 0:
        refuse_stale(
            f"Run {run.run_id}", lambda: unfinished_run(run.run_id, connection)
        )
    return find_run(connection, run.run_id)
