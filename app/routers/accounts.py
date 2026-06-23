"""
Account endpoints:
  * open an account for a customer
  * look an account up by its number
  * deposit / withdraw
  * read the recent transaction history
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.post(
    "",
    response_model=schemas.AccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Open an account for a customer",
)
def open_account(account: schemas.AccountCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_account(db, account)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get(
    "/{account_number}",
    response_model=schemas.AccountResponse,
    summary="Get account details by account number",
)
def get_account(account_number: str, db: Session = Depends(get_db)):
    account = crud.get_account_by_number(db, account_number)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.post(
    "/{account_number}/deposit",
    response_model=schemas.AccountResponse,
    summary="Deposit money into an account",
)
def deposit(
    account_number: str,
    request: schemas.DepositRequest,
    db: Session = Depends(get_db),
):
    try:
        return crud.deposit(db, account_number, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post(
    "/{account_number}/withdraw",
    response_model=schemas.AccountResponse,
    summary="Withdraw money from an account",
)
def withdraw(
    account_number: str,
    request: schemas.WithdrawRequest,
    db: Session = Depends(get_db),
):
    try:
        return crud.withdraw(db, account_number, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get(
    "/{account_number}/transactions",
    response_model=List[schemas.TransactionResponse],
    summary="Get the most recent transactions (default 10)",
)
def account_transactions(
    account_number: str,
    limit: int = 10,
    db: Session = Depends(get_db),
):
    try:
        return crud.get_recent_transactions(db, account_number, limit)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
