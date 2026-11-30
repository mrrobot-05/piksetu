"""SQLAlchemy 2.0 engine, session factory and FastAPI dependency."""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

connect_args = (
    {"check_same_thread": False} if settings.is_sqlite else {}
)

engine = create_engine(settings.database_url, connect_args=connect_args, future=True)

if settings.is_sqlite:

    @event.listens_for(Engine, "connect")
    def _set_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Declarative base for all PikSetu ORM models."""


def get_db() -> Iterator[Session]:
    """Yield a request-scoped database session and always close it."""
    with SessionLocal() as session:
        yield session


def init_db() -> None:
    """Create all tables.

    MVP convenience only; proper migrations come in a later stage.
    """
    Base.metadata.create_all(engine)
