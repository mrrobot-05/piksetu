"""Minimal coordination-run endpoints for Stage 1.

Stage 1 only records text runs and traces. It does not call SIE, does not extract
fields and does not create bookings. Later stages add those steps explicitly.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CoordinationRun, TraceEvent
from app.schemas import (
    RunCreate,
    RunDetail,
    RunDetailWithTrace,
    RunSummary,
    TraceEventOut,
)

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.post("", response_model=RunDetail, status_code=status.HTTP_201_CREATED)
def create_run(payload: RunCreate, db: Session = Depends(get_db)) -> CoordinationRun:
    now = datetime.now(timezone.utc)
    run_id = str(uuid.uuid4())

    run = CoordinationRun(
        id=run_id,
        created_at=now,
        input_type="text",
        raw_text=payload.text,
        language=payload.language,
        source_filename=None,
        status="received",
    )
    trace = TraceEvent(
        run_id=run_id,
        seq=1,
        step="received",
        status="ok",
        started_at=now,
        ended_at=now,
        latency_ms=0,
        model=None,
        input_summary="text run received",
        output_summary="status=received; no extraction performed",
        payload={"centre_id": payload.centre_id, "input_type": "text"},
    )

    db.add(run)
    db.add(trace)
    db.commit()
    db.refresh(run)
    return run


@router.get("", response_model=list[RunSummary])
def list_runs(db: Session = Depends(get_db)) -> list[CoordinationRun]:
    return list(
        db.scalars(
            select(CoordinationRun).order_by(CoordinationRun.created_at.desc()).limit(50)
        ).all()
    )


@router.get("/{run_id}", response_model=RunDetailWithTrace)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunDetailWithTrace:
    run = db.get(CoordinationRun, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="run not found")

    traces = db.scalars(
        select(TraceEvent).where(TraceEvent.run_id == run_id).order_by(TraceEvent.seq.asc())
    ).all()

    data = RunDetail.model_validate(run).model_dump()
    data["trace"] = [TraceEventOut.model_validate(item).model_dump() for item in traces]
    return RunDetailWithTrace(**data)


@router.post("/{run_id}/clarify")
def clarify_run(run_id: str) -> None:  # noqa: ARG001 - deliberate Stage 4 placeholder
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Stage 4: clarification is not implemented yet",
    )
