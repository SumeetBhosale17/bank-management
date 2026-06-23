"""
Database configuration and session management.

This module is the single place where we:
  1. Build the SQLAlchemy `engine` (the actual connection pool to SQLite).
  2. Create a `SessionLocal` factory that hands out short-lived DB sessions.
  3. Expose `Base`, the declarative base every ORM model inherits from.
  4. Provide `get_db()`, a FastAPI dependency that opens one session per
     request and guarantees it is closed afterwards.
"""

import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

# The connection string. We read it from an env var so tests can point to a
# throwaway database without touching the real one. Default = local file.
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./bank.db")

# `check_same_thread=False` is required ONLY for SQLite: by default SQLite
# forbids using a connection across threads, but FastAPI may serve a request
# on a different thread than the one that created the connection.
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)


# SQLite does NOT enforce foreign keys unless you turn the pragma on for every
# new connection. Without this, the FK columns are just integers with no
# referential-integrity guarantees. This listener fires on each connect.
@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# A Session is your "unit of work": a staging area for objects you load/change
# before committing. autoflush/autocommit are off so we control transactions.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Every model class (Customer, Account, Transaction) subclasses this Base.
Base = declarative_base()


def get_db():
    """FastAPI dependency: yields a DB session, always closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
