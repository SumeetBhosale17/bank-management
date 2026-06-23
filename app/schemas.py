"""
Pydantic schemas — the validation & serialization layer.

Two jobs:
  * REQUEST models (CustomerCreate, DepositRequest, ...) validate and coerce
    incoming JSON. Bad input is rejected with a 422 before our code ever runs.
  * RESPONSE models (CustomerResponse, ...) define exactly what we send back,
    reading attributes straight off the SQLAlchemy objects.

`model_config = ConfigDict(from_attributes=True)` is what lets a response
schema be built from an ORM object instead of a dict (Pydantic v2 syntax;
the v1 name was `orm_mode = True`).
"""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# ----------------------------------------------------------------------------
# Customer
# ----------------------------------------------------------------------------
class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["Ravi Kumar"])
    email: EmailStr = Field(..., examples=["ravi@example.com"])
    phone: str = Field(..., min_length=7, max_length=15, examples=["9876543210"])


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    phone: str
    created_at: datetime


# ----------------------------------------------------------------------------
# Account
# ----------------------------------------------------------------------------
class AccountCreate(BaseModel):
    customer_id: int = Field(..., gt=0, description="ID of an existing customer")
    account_number: str = Field(
        ..., min_length=4, max_length=20, examples=["ACC1001"]
    )
    account_type: Literal["savings", "current"] = "savings"
    initial_deposit: float = Field(
        default=0.0, ge=0, description="Opening balance (optional, >= 0)"
    )


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_number: str
    account_type: str
    balance: float
    customer_id: int
    created_at: datetime


# ----------------------------------------------------------------------------
# Money operations
# ----------------------------------------------------------------------------
class DepositRequest(BaseModel):
    # gt=0 => Pydantic rejects zero or negative amounts automatically (422).
    amount: float = Field(..., gt=0, examples=[500.0])
    description: Optional[str] = None


class WithdrawRequest(BaseModel):
    amount: float = Field(..., gt=0, examples=[200.0])
    description: Optional[str] = None


class TransferRequest(BaseModel):
    from_account: str = Field(..., examples=["ACC1001"])
    to_account: str = Field(..., examples=["ACC1002"])
    amount: float = Field(..., gt=0, examples=[150.0])
    description: Optional[str] = None


class TransferResponse(BaseModel):
    from_account: AccountResponse
    to_account: AccountResponse
    amount: float


# ----------------------------------------------------------------------------
# Transaction (read-only ledger entries)
# ----------------------------------------------------------------------------
class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    type: str
    amount: float
    balance_after: float
    description: Optional[str]
    related_account_id: Optional[int]
    timestamp: datetime
