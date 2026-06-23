"""
CRUD + business logic layer.

Why a separate layer? It keeps the *rules of banking* (you can't overdraw, you
can't transfer to yourself, emails are unique) in one place, independent of
HTTP. The routers stay thin: they translate HTTP <-> these functions.

Convention used here:
  * Functions return None / a model when something is "not found" and let the
    router decide the HTTP status.
  * Functions raise `ValueError` for broken business rules; routers convert
    that into an HTTP 400. This keeps web concerns out of the data layer.
"""

from typing import List, Optional, Tuple

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app import models, schemas


# ----------------------------------------------------------------------------
# Internal helper
# ----------------------------------------------------------------------------
def _record_transaction(
    db: Session,
    account: models.Account,
    txn_type: str,
    amount: float,
    balance_after: float,
    description: Optional[str] = None,
    related_account_id: Optional[int] = None,
) -> models.Transaction:
    """Stage a ledger entry. Does NOT commit — the caller controls the
    transaction boundary so multi-step operations stay atomic."""
    txn = models.Transaction(
        account_id=account.id,
        type=txn_type,
        amount=amount,
        balance_after=balance_after,
        description=description,
        related_account_id=related_account_id,
    )
    db.add(txn)
    return txn


# ----------------------------------------------------------------------------
# Customers
# ----------------------------------------------------------------------------
def create_customer(db: Session, customer: schemas.CustomerCreate) -> models.Customer:
    if db.query(models.Customer).filter(models.Customer.email == customer.email).first():
        raise ValueError(f"A customer with email '{customer.email}' already exists")

    db_customer = models.Customer(
        name=customer.name,
        email=customer.email,
        phone=customer.phone,
    )
    db.add(db_customer)
    db.commit()
    db.refresh(db_customer)  # reload so id / created_at are populated
    return db_customer


def get_customer(db: Session, customer_id: int) -> Optional[models.Customer]:
    return db.query(models.Customer).filter(models.Customer.id == customer_id).first()


def get_customers(db: Session, skip: int = 0, limit: int = 100) -> List[models.Customer]:
    return db.query(models.Customer).offset(skip).limit(limit).all()


# ----------------------------------------------------------------------------
# Accounts
# ----------------------------------------------------------------------------
def get_account_by_number(db: Session, account_number: str) -> Optional[models.Account]:
    return (
        db.query(models.Account)
        .filter(models.Account.account_number == account_number)
        .first()
    )


def create_account(db: Session, account: schemas.AccountCreate) -> models.Account:
    # 1. The owning customer must exist (referential integrity at the app level).
    if not get_customer(db, account.customer_id):
        raise ValueError(f"Customer with id {account.customer_id} not found")

    # 2. Account numbers are unique.
    if get_account_by_number(db, account.account_number):
        raise ValueError(f"Account number '{account.account_number}' already exists")

    db_account = models.Account(
        account_number=account.account_number,
        account_type=account.account_type,
        balance=account.initial_deposit,
        customer_id=account.customer_id,
    )
    db.add(db_account)
    db.commit()
    db.refresh(db_account)

    # Seed the ledger with the opening balance so history is complete.
    if account.initial_deposit > 0:
        _record_transaction(
            db, db_account, "deposit", account.initial_deposit,
            db_account.balance, "Initial deposit",
        )
        db.commit()
        db.refresh(db_account)

    return db_account


# ----------------------------------------------------------------------------
# Money operations
# ----------------------------------------------------------------------------
def deposit(
    db: Session, account_number: str, request: schemas.DepositRequest
) -> models.Account:
    account = get_account_by_number(db, account_number)
    if not account:
        raise ValueError(f"Account '{account_number}' not found")

    account.balance += request.amount
    _record_transaction(
        db, account, "deposit", request.amount, account.balance,
        request.description or "Deposit",
    )
    db.commit()
    db.refresh(account)
    return account


def withdraw(
    db: Session, account_number: str, request: schemas.WithdrawRequest
) -> models.Account:
    account = get_account_by_number(db, account_number)
    if not account:
        raise ValueError(f"Account '{account_number}' not found")

    if account.balance < request.amount:
        raise ValueError("Insufficient funds")

    account.balance -= request.amount
    _record_transaction(
        db, account, "withdraw", request.amount, account.balance,
        request.description or "Withdrawal",
    )
    db.commit()
    db.refresh(account)
    return account


def transfer(
    db: Session, request: schemas.TransferRequest
) -> Tuple[models.Account, models.Account]:
    if request.from_account == request.to_account:
        raise ValueError("Cannot transfer to the same account")

    source = get_account_by_number(db, request.from_account)
    if not source:
        raise ValueError(f"Source account '{request.from_account}' not found")

    dest = get_account_by_number(db, request.to_account)
    if not dest:
        raise ValueError(f"Destination account '{request.to_account}' not found")

    if source.balance < request.amount:
        raise ValueError("Insufficient funds in source account")

    # --- ATOMIC: both legs + both ledger entries commit together, or not at
    # all. If anything below failed, db.commit() never runs and nothing is
    # persisted (no money vanishes or is duplicated). ---
    source.balance -= request.amount
    dest.balance += request.amount

    _record_transaction(
        db, source, "transfer_out", request.amount, source.balance,
        request.description or f"Transfer to {dest.account_number}",
        related_account_id=dest.id,
    )
    _record_transaction(
        db, dest, "transfer_in", request.amount, dest.balance,
        f"Transfer from {source.account_number}",
        related_account_id=source.id,
    )

    db.commit()
    db.refresh(source)
    db.refresh(dest)
    return source, dest


# ----------------------------------------------------------------------------
# Transaction history
# ----------------------------------------------------------------------------
def get_recent_transactions(
    db: Session, account_number: str, limit: int = 10
) -> List[models.Transaction]:
    account = get_account_by_number(db, account_number)
    if not account:
        raise ValueError(f"Account '{account_number}' not found")

    return (
        db.query(models.Transaction)
        .filter(models.Transaction.account_id == account.id)
        # newest first; id is the tie-breaker when timestamps collide.
        .order_by(desc(models.Transaction.timestamp), desc(models.Transaction.id))
        .limit(limit)
        .all()
    )
