"""Synchronous database resources owned by the calling application."""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import DatabaseSettings


def create_db_engine(settings: DatabaseSettings) -> Engine:
    """Build a lazy connection pool with a bounded connection timeout."""
    return create_engine(
        settings.url(),
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 5},
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create independent sessions. Callers own transactions and cleanup."""
    return sessionmaker(bind=engine)
