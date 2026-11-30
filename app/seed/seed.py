"""Idempotent seeding of synthetic reference data."""

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    Approval,
    Booking,
    Buyer,
    CollectionCentre,
    CoordinationRun,
    Farmer,
    GuardResult,
    HarvestLot,
    PriceBook,
    RecordEmbedding,
    SIEUsage,
    StorageFacility,
    TraceEvent,
    Transporter,
)
from app.seed.data import (
    BUYERS,
    CENTRE,
    FARMERS,
    LOTS,
    PRICE_BOOK,
    STORAGE,
    TRANSPORTERS,
)

# Children before parents so SQLite foreign keys stay satisfied during reset.
_RESET_ORDER = [
    Approval,
    GuardResult,
    SIEUsage,
    RecordEmbedding,
    TraceEvent,
    Booking,
    CoordinationRun,
    HarvestLot,
    Farmer,
    Buyer,
    Transporter,
    StorageFacility,
    PriceBook,
    CollectionCentre,
]

_SEEDED_MODELS = [
    CollectionCentre,
    Farmer,
    HarvestLot,
    Buyer,
    Transporter,
    StorageFacility,
    PriceBook,
]


def seed_all(session: Session, reset: bool = False) -> dict[str, int]:
    """Seed reference rows by ID; existing IDs are left untouched.

    Returns total row counts per seeded table after commit.
    """
    if reset:
        for model in _RESET_ORDER:
            session.execute(delete(model))
        session.commit()

    def ensure(model, values: dict) -> None:  # noqa: ANN001
        if session.get(model, values["id"]) is None:
            session.add(model(**values))

    ensure(CollectionCentre, CENTRE)
    for values in FARMERS:
        ensure(Farmer, values)
    for values in LOTS:
        ensure(HarvestLot, values)
    for values in BUYERS:
        ensure(Buyer, values)
    for values in TRANSPORTERS:
        ensure(Transporter, values)
    for values in STORAGE:
        ensure(StorageFacility, values)
    for values in PRICE_BOOK:
        ensure(PriceBook, values)

    session.commit()

    return {
        model.__tablename__: int(session.scalar(select(func.count()).select_from(model)) or 0)
        for model in _SEEDED_MODELS
    }
