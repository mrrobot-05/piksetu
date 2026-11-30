"""SQLAlchemy 2.0 ORM models for Stage 1.

Reference entities use readable synthetic string IDs (useful in traces); runs and
bookings use UUID strings. Money is Numeric(12, 2), quantities are Numeric(12, 3)
kilograms, and all timestamps are timezone-aware UTC.
"""

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CollectionCentre(Base):
    __tablename__ = "collection_centres"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    district: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(100))
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)


class Farmer(Base):
    __tablename__ = "farmers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    village: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(8), default="mr")
    centre_id: Mapped[str] = mapped_column(ForeignKey("collection_centres.id"))


class HarvestLot(Base):
    __tablename__ = "harvest_lots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    farmer_id: Mapped[str] = mapped_column(ForeignKey("farmers.id"))
    centre_id: Mapped[str] = mapped_column(ForeignKey("collection_centres.id"))
    crop: Mapped[str] = mapped_column(String(64), default="tomato")
    variety: Mapped[str | None] = mapped_column(String(100), nullable=True)
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    grade: Mapped[str] = mapped_column(String(2))
    harvest_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    available_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Buyer(Base):
    __tablename__ = "buyers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    legal_name: Mapped[str | None] = mapped_column(String(250), nullable=True)
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    crops: Mapped[list[str]] = mapped_column(JSON, default=list)
    accepted_grades: Mapped[list[str]] = mapped_column(JSON, default=list)
    min_qty_kg: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    max_qty_kg: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    price_per_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    commission_pct: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    payment_days: Mapped[int] = mapped_column(Integer, default=7)
    max_distance_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    capacity_remaining_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    dispatch_deadline_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requirements: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Transporter(Base):
    __tablename__ = "transporters"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    vehicle_type: Mapped[str] = mapped_column(String(64))
    capacity_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    rate_per_km: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    base_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    districts: Mapped[list[str]] = mapped_column(JSON, default=list)
    available_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    available_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class StorageFacility(Base):
    __tablename__ = "storage_facilities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    capacity_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    available_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    rate_per_kg_day: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    crops: Mapped[list[str]] = mapped_column(JSON, default=list)
    temperature_controlled: Mapped[bool] = mapped_column(Boolean, default=False)
    available_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    available_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class PriceBook(Base):
    __tablename__ = "price_book"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    crop: Mapped[str] = mapped_column(String(64))
    grade: Mapped[str] = mapped_column(String(2))
    base_price_per_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    mandi_fee_pct: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    loading_fee_per_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    effective_date: Mapped[date] = mapped_column(Date)


class CoordinationRun(Base):
    __tablename__ = "coordination_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    input_type: Mapped[str] = mapped_column(String(16), default="text")
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str | None] = mapped_column(String(8), nullable=True)
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="received")
    extracted: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    missing_fields: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    clarification: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    matches: Mapped[list[dict[str, object]] | None] = mapped_column(JSON, nullable=True)
    plan: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    selected_option_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    guard: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    approval: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    booking_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class TraceEvent(Base):
    __tablename__ = "trace_events"
    __table_args__ = (UniqueConstraint("run_id", "seq", name="uq_trace_run_seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("coordination_runs.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    step: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id: Mapped[str] = mapped_column(
        ForeignKey("coordination_runs.id", ondelete="CASCADE"), unique=True
    )
    lot_id: Mapped[str] = mapped_column(ForeignKey("harvest_lots.id"))
    buyer_id: Mapped[str] = mapped_column(ForeignKey("buyers.id"))
    transporter_id: Mapped[str] = mapped_column(ForeignKey("transporters.id"))
    storage_id: Mapped[str | None] = mapped_column(
        ForeignKey("storage_facilities.id"), nullable=True
    )
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    transport_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    storage_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    other_deductions: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    net_proceeds: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    dispatch_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_diff: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    readback: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("coordination_runs.id", ondelete="CASCADE"))
    approved_by: Mapped[str] = mapped_column(String(100))
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    decision: Mapped[str] = mapped_column(String(16))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)


class GuardResult(Base):
    __tablename__ = "guard_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("coordination_runs.id", ondelete="CASCADE"))
    target: Mapped[str] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    verdict: Mapped[str] = mapped_column(String(32))
    categories: Mapped[list[str]] = mapped_column(JSON, default=list)
    reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    passed: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SIEUsage(Base):
    __tablename__ = "sie_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str | None] = mapped_column(
        ForeignKey("coordination_runs.id", ondelete="CASCADE"), nullable=True
    )
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    operation: Mapped[str] = mapped_column(String(100))
    input_units: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_units: Mapped[int | None] = mapped_column(Integer, nullable=True)
    credits_debited: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class RecordEmbedding(Base):
    __tablename__ = "record_embeddings"
    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", "model", name="uq_embedding_entity_model"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(100))
    dims: Mapped[int] = mapped_column(Integer)
    vector: Mapped[list[float]] = mapped_column(JSON)
    text_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
