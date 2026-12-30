"""SQLAlchemy database engine, session management, and initialization helpers."""

from collections.abc import Generator
import logging

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

# SQLite requires check_same_thread=False when used with FastAPI's threadpool
connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class that all SQLAlchemy database models inherit from
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Provide a database session per request and always close it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create the SQLite database file and all tables if they do not exist."""
    # Import models here so SQLAlchemy registers them on Base.metadata
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    logger.info("Database initialized successfully (%s).", settings.DATABASE_URL)


def check_database_connection() -> tuple[bool, str]:
    """Run a lightweight query to verify that the database is reachable."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True, "Database connection is healthy."
    except SQLAlchemyError as exc:
        logger.error("Database health check failed: %s", exc)
        return False, f"Database connection error: {exc}"
