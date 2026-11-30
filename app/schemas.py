"""Pydantic v2 response/request schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str
    db: str
    sie: str
    version: str
    time: datetime


class RunCreate(BaseModel):
    text: str = Field(min_length=1)
    language: str | None = None
    centre_id: str = "CC-01"


class RunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    input_type: str
    language: str | None
    status: str
    selected_option_id: str | None = None
    booking_id: str | None = None


class RunDetail(RunSummary):
    raw_text: str | None = None
    extracted: dict[str, Any] | None = None
    missing_fields: list[Any] | None = None
    clarification: dict[str, Any] | None = None
    matches: list[Any] | None = None
    plan: dict[str, Any] | None = None
    guard: dict[str, Any] | None = None
    approval: dict[str, Any] | None = None
    error: str | None = None


class TraceEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    step: str
    status: str
    model: str | None = None
    latency_ms: int | None = None
    input_summary: str | None = None
    output_summary: str | None = None
    started_at: datetime
    ended_at: datetime | None = None


class RunDetailWithTrace(RunDetail):
    trace: list[TraceEventOut] = Field(default_factory=list)
