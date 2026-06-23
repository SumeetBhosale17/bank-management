"""
SQLAlchemy ORM models — the database schema expressed as Python classes.

Relationships (the heart of the "database relationships" requirement):

    Customer  1 ───< many  Account        (one customer can hold many accounts)
    Account   1 ───< many  Transaction    (one account has a transaction history)

`customer_id` and `account_id` are FOREIGN KEYS. They are what make these
tables relational instead of three disconnected spreadsheets.
"""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow() -> datetime:
    """Timezone-aware UTC timestamp (datetime.utcnow is deprecated in 3.12+)."""
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    phone = Column(String, nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    # ORM-level convenience: customer.accounts gives a list of Account objects.
    # cascade="all, delete-orphan" => deleting a customer deletes their accounts.
    accounts = relationship(
        "Account",
        back_populates="customer",
        cascade="all, delete-orphan",
    )


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True, index=True)
    # The human-facing account number (e.g. "ACC1001"). Unique & indexed
    # because every money operation looks an account up by this value.
    account_number = Column(String, unique=True, nullable=False, index=True)
    account_type = Column(String, nullable=False, default="savings")
    balance = Column(Float, nullable=False, default=0.0)

    # FOREIGN KEY -> customers.id. This is the column that links an account
    # to exactly one owning customer.
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    customer = relationship("Customer", back_populates="accounts")
    transactions = relationship(
        "Transaction",
        back_populates="account",
        cascade="all, delete-orphan",
        foreign_keys="Transaction.account_id",
    )


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)

    # The account this ledger entry belongs to (FK -> accounts.id).
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)

    # deposit | withdraw | transfer_in | transfer_out
    type = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    # Snapshot of the account balance AFTER this transaction was applied.
    # Storing it makes the transaction history an immutable audit trail.
    balance_after = Column(Float, nullable=False)
    description = Column(String, nullable=True)

    # For transfers: the "other side" account. Nullable because deposits and
    # withdrawals have no counterparty. A second FK -> accounts.id.
    related_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)

    timestamp = Column(DateTime, default=_utcnow, index=True)

    # Because Transaction has TWO foreign keys to accounts (account_id and
    # related_account_id), SQLAlchemy needs us to disambiguate which FK this
    # relationship uses.
    account = relationship(
        "Account",
        back_populates="transactions",
        foreign_keys=[account_id],
    )
