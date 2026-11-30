"""Seed data counts, idempotency and intentional conflicts."""

from sqlalchemy import func, select

from app.models import (
    Buyer,
    CollectionCentre,
    Farmer,
    HarvestLot,
    PriceBook,
    StorageFacility,
    Transporter,
)
from app.seed.seed import seed_all


def _count(session, model) -> int:  # noqa: ANN001
    return int(session.scalar(select(func.count()).select_from(model)) or 0)


def test_seed_counts(db_session):
    assert _count(db_session, CollectionCentre) == 1
    assert _count(db_session, Farmer) == 6
    assert _count(db_session, HarvestLot) == 8
    assert _count(db_session, Buyer) == 8
    assert _count(db_session, Transporter) == 5
    assert _count(db_session, StorageFacility) == 4
    assert _count(db_session, PriceBook) == 3


def test_seeding_twice_does_not_duplicate(db_session):
    seed_all(db_session, reset=False)
    seed_all(db_session, reset=False)
    assert _count(db_session, Buyer) == 8
    assert _count(db_session, HarvestLot) == 8


def test_intentional_conflicts(db_session):
    assert db_session.get(Buyer, "BUY-02").capacity_remaining_kg == 0
    assert db_session.get(Buyer, "BUY-07").active is False
    assert db_session.get(StorageFacility, "ST-02").available_kg == 0
    assert db_session.get(Buyer, "BUY-06").requirements.get("organic") is True
    assert _count(db_session, StorageFacility) == 4
