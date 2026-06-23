# Development Guide — Build This Bank Management System From Scratch

> **Goal:** by reading only this file, you can rebuild the entire project on a blank
> machine — every command, every file, and *the thought process behind each step*.
> Aimed at a 3-hour hackathon: build in the order below and you'll always have a
> runnable thing.
>
> **What you're building:** a REST API admin panel for a bank — create customers,
> open accounts, deposit, withdraw, transfer money, view the last 10 transactions.
>
> **Stack:** Python · FastAPI · Pydantic · SQLAlchemy · SQLite · Uvicorn · pytest.

---

## 0. The Plan (read this first — 5 minutes of design saves an hour)

In the real round you get **1 hour with pen & paper** before coding. Spend it
producing exactly three things:

**(a) The features → endpoints table**

| Feature | Endpoint |
|---------|----------|
| Create customer | `POST /customers` |
| Open account | `POST /accounts` |
| Deposit | `POST /accounts/{acc}/deposit` |
| Withdraw | `POST /accounts/{acc}/withdraw` |
| Transfer | `POST /transfer` |
| Last 10 transactions | `GET /accounts/{acc}/transactions` |

**(b) The data model (3 tables, 2 relationships)**

```
CUSTOMER 1──< ACCOUNT 1──< TRANSACTION
(name,email,    (account_number,   (type, amount,
 phone)          balance,           balance_after,
                 customer_id FK)     account_id FK)
```

**(c) The layered architecture** — this is the bit that wins the presentation:

```
HTTP request
   │
   ▼
Router      (app/routers/*.py)   – HTTP in/out, status codes
   │
   ▼
Schemas     (app/schemas.py)     – validate input / shape output  (Pydantic)
   │
   ▼
CRUD/Service(app/crud.py)        – banking rules (no overdraft, atomic transfer)
   │
   ▼
Models      (app/models.py)      – tables as classes              (SQLAlchemy)
   │
   ▼
Database    (app/database.py)    – engine + session               (SQLite)
```

> **Why layers?** Each layer has one job and can be tested or replaced on its own.
> The business rules never touch raw SQL, and the web layer never touches the DB
> directly. This is the single most important thing to be able to explain.

**Build order** (bottom-up, because each layer depends on the one below):
`database → models → schemas → crud → routers → main → run → test`.

---

## 1. Prerequisites & Project Setup

You need **Python 3.10+** (this project was built on 3.13).

```bash
# 1. Make and enter the project folder
mkdir bank-management && cd bank-management

# 2. Create an isolated virtual environment (keeps deps out of system Python)
python -m venv venv

# 3. Activate it
#    Windows (PowerShell):
venv\Scripts\Activate.ps1
#    Windows (cmd):
venv\Scripts\activate.bat
#    macOS / Linux:
source venv/bin/activate
```

> **Why a virtual environment?** It isolates this project's dependencies so they
> don't clash with other projects or your global Python. Standard professional
> practice — interviewers notice when it's missing.

**Create `requirements.txt`:**
```text
fastapi==0.115.6
uvicorn[standard]==0.34.0
pydantic==2.10.4
email-validator==2.2.0
SQLAlchemy==2.0.36
httpx==0.28.1
pytest==8.3.4
```

> - `fastapi` – the web framework. `uvicorn` – the server that runs it.
> - `pydantic` – validation (FastAPI depends on it); `email-validator` enables the
>   `EmailStr` type.
> - `SQLAlchemy` – the ORM. The **SQLite driver is built into Python**, so there's no
>   DB package to install.
> - `httpx` + `pytest` – testing.

**Install everything:**
```bash
pip install -r requirements.txt
```

**Final folder layout you're going to create:**
```
bank-management/
├── app/
│   ├── __init__.py
│   ├── database.py        # engine, session, Base, get_db
│   ├── models.py          # Customer, Account, Transaction (tables)
│   ├── schemas.py         # Pydantic request/response models
│   ├── crud.py            # business logic
│   ├── main.py            # FastAPI app, wires routers
│   └── routers/
│       ├── __init__.py
│       ├── customers.py
│       ├── accounts.py
│       └── transactions.py
├── tests/
│   ├── __init__.py
│   └── test_api.py
├── requirements.txt
└── .gitignore
```

```bash
# create the package folders
mkdir app app\routers tests          # Windows
# mkdir -p app/routers tests          # macOS/Linux
```

Make `app/__init__.py`, `app/routers/__init__.py`, and `tests/__init__.py` (they can
be empty — they just mark the folders as Python packages so `from app... import`
works).

---

## 2. The Database Layer — `app/database.py`

**Thought process:** before any table or query, you need three things: an **engine**
(the connection to SQLite), a **session factory** (sessions are your "unit of work"
for reads/writes), and a **Base** class that every model inherits. You also want a
`get_db()` helper so each web request gets its own session that's always closed.

```python
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

# Read the DB location from an env var (so tests can override it); default to a file.
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./bank.db")

# check_same_thread=False is REQUIRED for SQLite + FastAPI: requests may run on
# different threads than the one that created the connection.
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

# SQLite ignores foreign keys unless you turn this pragma ON for every connection.
@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    """FastAPI dependency: one session per request, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

**Key points to remember (and be able to explain):**
- `check_same_thread=False` → only for SQLite, because of threading.
- `PRAGMA foreign_keys=ON` → SQLite doesn't enforce FKs by default; this is the line
  that makes your foreign keys real. Great talking point.
- `get_db()` is a **generator dependency**: the code after `yield` (`db.close()`)
  runs once the request is done — automatic cleanup.

---

## 3. The Models — `app/models.py`

**Thought process:** turn your three boxes from the design into classes. The columns
are obvious; the *relationships* and *foreign keys* are what matter. A customer has
many accounts; an account has many transactions.

```python
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base

def _utcnow() -> datetime:
    return datetime.now(timezone.utc)

class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    phone = Column(String, nullable=False)
    created_at = Column(DateTime, default=_utcnow)
    # one customer -> many accounts
    accounts = relationship("Account", back_populates="customer",
                            cascade="all, delete-orphan")

class Account(Base):
    __tablename__ = "accounts"
    id = Column(Integer, primary_key=True, index=True)
    account_number = Column(String, unique=True, nullable=False, index=True)
    account_type = Column(String, nullable=False, default="savings")
    balance = Column(Float, nullable=False, default=0.0)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)  # FK
    created_at = Column(DateTime, default=_utcnow)
    customer = relationship("Customer", back_populates="accounts")
    transactions = relationship("Transaction", back_populates="account",
                                cascade="all, delete-orphan",
                                foreign_keys="Transaction.account_id")

class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)      # FK
    type = Column(String, nullable=False)         # deposit/withdraw/transfer_in/out
    amount = Column(Float, nullable=False)
    balance_after = Column(Float, nullable=False) # audit snapshot
    description = Column(String, nullable=True)
    related_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)  # FK
    timestamp = Column(DateTime, default=_utcnow, index=True)
    account = relationship("Account", back_populates="transactions",
                           foreign_keys=[account_id])
```

**Why these decisions:**
- `email` and `account_number` are `unique=True, index=True` — uniqueness is a real
  constraint, and you look accounts up by number constantly so it should be indexed.
- `balance_after` makes the transactions table an **immutable audit log** — you can
  replay history.
- `related_account_id` is a **second FK to `accounts`** so a transfer row can point at
  the counterparty. Because there are now *two* FKs to `accounts`, you must tell
  SQLAlchemy `foreign_keys=[account_id]` on the `account` relationship, otherwise it
  can't guess which FK to use (and raises an error).
- `cascade="all, delete-orphan"` keeps the DB clean: delete a customer → their
  accounts and transactions go too.

> **Gotcha:** never use `datetime.utcnow` (deprecated and naive). Use
> `datetime.now(timezone.utc)`.

---

## 4. The Schemas — `app/schemas.py`

**Thought process:** define the **JSON contract**. For each operation, what comes
*in* (a `...Create`/`...Request`) and what goes *out* (a `...Response`). Put the
validation rules right here so bad data is rejected before your logic runs.

```python
from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field

class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=15)

class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # build from an ORM object
    id: int
    name: str
    email: EmailStr
    phone: str
    created_at: datetime

class AccountCreate(BaseModel):
    customer_id: int = Field(..., gt=0)
    account_number: str = Field(..., min_length=4, max_length=20)
    account_type: Literal["savings", "current"] = "savings"
    initial_deposit: float = Field(default=0.0, ge=0)

class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_number: str
    account_type: str
    balance: float
    customer_id: int
    created_at: datetime

class DepositRequest(BaseModel):
    amount: float = Field(..., gt=0)     # gt=0 => negatives/zero auto-rejected (422)
    description: Optional[str] = None

class WithdrawRequest(BaseModel):
    amount: float = Field(..., gt=0)
    description: Optional[str] = None

class TransferRequest(BaseModel):
    from_account: str
    to_account: str
    amount: float = Field(..., gt=0)
    description: Optional[str] = None

class TransferResponse(BaseModel):
    from_account: AccountResponse
    to_account: AccountResponse
    amount: float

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
```

**Why this matters:**
- `Field(..., gt=0)` — the `...` means **required**; `gt=0` means **greater than 0**.
  A `-10` deposit is rejected automatically with a 422 — you never write that check.
- `EmailStr` validates email format (needs `email-validator`, already installed).
- `Literal["savings", "current"]` restricts account type to known values.
- `from_attributes=True` (was `orm_mode` in Pydantic v1) lets a response model read
  attributes off a SQLAlchemy object, so you can `return account` directly.
- Separating **Create** from **Response** means you control exactly which fields go in
  and out — you never accidentally accept an `id` or leak an internal field.

---

## 5. The Business Logic — `app/crud.py`

**Thought process:** this is the brain. Keep it free of HTTP. Each function does one
banking operation and enforces the rules. Return `None` for "not found" and **raise
`ValueError` for broken rules** — the routers will translate those into HTTP codes.

The transfer is the star: do **both** balance changes + **both** ledger rows, then
**commit once** → atomic.

```python
from typing import List, Optional, Tuple
from sqlalchemy import desc
from sqlalchemy.orm import Session
from app import models, schemas

def _record_transaction(db, account, txn_type, amount, balance_after,
                        description=None, related_account_id=None):
    """Stage (don't commit) a ledger row; caller controls the transaction."""
    txn = models.Transaction(account_id=account.id, type=txn_type, amount=amount,
                             balance_after=balance_after, description=description,
                             related_account_id=related_account_id)
    db.add(txn)
    return txn

# ---- Customers ----
def create_customer(db, customer):
    if db.query(models.Customer).filter(models.Customer.email == customer.email).first():
        raise ValueError(f"A customer with email '{customer.email}' already exists")
    db_customer = models.Customer(name=customer.name, email=customer.email,
                                  phone=customer.phone)
    db.add(db_customer); db.commit(); db.refresh(db_customer)
    return db_customer

def get_customer(db, customer_id):
    return db.query(models.Customer).filter(models.Customer.id == customer_id).first()

def get_customers(db, skip=0, limit=100):
    return db.query(models.Customer).offset(skip).limit(limit).all()

# ---- Accounts ----
def get_account_by_number(db, account_number):
    return db.query(models.Account).filter(
        models.Account.account_number == account_number).first()

def create_account(db, account):
    if not get_customer(db, account.customer_id):
        raise ValueError(f"Customer with id {account.customer_id} not found")
    if get_account_by_number(db, account.account_number):
        raise ValueError(f"Account number '{account.account_number}' already exists")
    db_account = models.Account(account_number=account.account_number,
                                account_type=account.account_type,
                                balance=account.initial_deposit,
                                customer_id=account.customer_id)
    db.add(db_account); db.commit(); db.refresh(db_account)
    if account.initial_deposit > 0:
        _record_transaction(db, db_account, "deposit", account.initial_deposit,
                            db_account.balance, "Initial deposit")
        db.commit(); db.refresh(db_account)
    return db_account

# ---- Money ----
def deposit(db, account_number, request):
    account = get_account_by_number(db, account_number)
    if not account:
        raise ValueError(f"Account '{account_number}' not found")
    account.balance += request.amount
    _record_transaction(db, account, "deposit", request.amount, account.balance,
                        request.description or "Deposit")
    db.commit(); db.refresh(account)
    return account

def withdraw(db, account_number, request):
    account = get_account_by_number(db, account_number)
    if not account:
        raise ValueError(f"Account '{account_number}' not found")
    if account.balance < request.amount:
        raise ValueError("Insufficient funds")
    account.balance -= request.amount
    _record_transaction(db, account, "withdraw", request.amount, account.balance,
                        request.description or "Withdrawal")
    db.commit(); db.refresh(account)
    return account

def transfer(db, request):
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
    # ATOMIC: both legs + both ledger rows, single commit.
    source.balance -= request.amount
    dest.balance += request.amount
    _record_transaction(db, source, "transfer_out", request.amount, source.balance,
                        request.description or f"Transfer to {dest.account_number}",
                        related_account_id=dest.id)
    _record_transaction(db, dest, "transfer_in", request.amount, dest.balance,
                        f"Transfer from {source.account_number}",
                        related_account_id=source.id)
    db.commit(); db.refresh(source); db.refresh(dest)
    return source, dest

# ---- History ----
def get_recent_transactions(db, account_number, limit=10):
    account = get_account_by_number(db, account_number)
    if not account:
        raise ValueError(f"Account '{account_number}' not found")
    return (db.query(models.Transaction)
            .filter(models.Transaction.account_id == account.id)
            .order_by(desc(models.Transaction.timestamp), desc(models.Transaction.id))
            .limit(limit).all())
```

**Why this matters:**
- `db.refresh(obj)` after commit reloads server-generated fields (`id`,
  `created_at`) so the object you return is complete.
- `_record_transaction` **doesn't commit** — that's deliberate. The caller decides
  the transaction boundary, which is what makes `transfer` atomic (two rows, one
  commit).
- Ordering by `timestamp DESC, id DESC` returns newest-first and uses `id` as a
  tie-breaker when two transactions share a timestamp.

---

## 6. The Routers — `app/routers/*.py`

**Thought process:** thin HTTP adapters. Parse the request (FastAPI + Pydantic do
this), call the matching CRUD function, and translate `ValueError`/`None` into HTTP
status codes. Group related endpoints with an `APIRouter` and a `prefix`.

**`app/routers/customers.py`:**
```python
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/customers", tags=["Customers"])

@router.post("", response_model=schemas.CustomerResponse,
             status_code=status.HTTP_201_CREATED)
def create_customer(customer: schemas.CustomerCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_customer(db, customer)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.get("", response_model=List[schemas.CustomerResponse])
def list_customers(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_customers(db, skip=skip, limit=limit)

@router.get("/{customer_id}", response_model=schemas.CustomerResponse)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = crud.get_customer(db, customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer
```

**`app/routers/accounts.py`:** same shape — `open_account` (POST ""),
`get_account` (GET "/{account_number}"), `deposit` and `withdraw`
(POST "/{account_number}/deposit" and ".../withdraw"), and `account_transactions`
(GET "/{account_number}/transactions"). Each wraps a `crud.*` call in
`try/except ValueError → HTTPException`. (Full code is in the repo.)

**`app/routers/transactions.py`** (the transfer):
```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/transfer", tags=["Transfer"])

@router.post("", response_model=schemas.TransferResponse)
def transfer(request: schemas.TransferRequest, db: Session = Depends(get_db)):
    try:
        source, dest = crud.transfer(db, request)
        return schemas.TransferResponse(
            from_account=schemas.AccountResponse.model_validate(source),
            to_account=schemas.AccountResponse.model_validate(dest),
            amount=request.amount)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
```

**Why this matters:**
- `Depends(get_db)` injects the session; FastAPI handles open/close.
- `response_model=...` filters and validates the output and documents it.
- `status_code=201` for creates (correct REST semantics).
- The `try/except ValueError` is the seam between business errors and HTTP: rule
  violations become `400`, missing things become `404`, bad input is already `422`.

---

## 7. Wiring It Together — `app/main.py`

**Thought process:** create the FastAPI app, create the tables, and mount the routers.

```python
from fastapi import FastAPI
from app import models  # noqa: F401  (import so models register on Base)
from app.database import Base, engine
from app.routers import accounts, customers, transactions

Base.metadata.create_all(bind=engine)   # create tables that don't exist yet

app = FastAPI(title="Bank Management System", version="1.0.0",
              description="Admin panel API for a bank.")

app.include_router(customers.router)
app.include_router(accounts.router)
app.include_router(transactions.router)

@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "service": "Bank Management System", "docs": "/docs"}
```

> `Base.metadata.create_all()` creates *missing* tables on startup — perfect for a
> hackathon. In production you'd use **Alembic** migrations instead (it can also
> *alter* existing tables; `create_all` can't).

---

## 8. Run It

```bash
uvicorn app.main:app --reload
```
- `app.main:app` = "in module `app/main.py`, the variable named `app`".
- `--reload` = auto-restart on code changes (development only).

Open **http://127.0.0.1:8000/docs** — FastAPI's interactive Swagger UI. This is your
demo and manual test tool. Try the endpoints in order:
1. `POST /customers` → note the returned `id`.
2. `POST /accounts` with that `customer_id` and an `account_number` like `ACC1001`.
3. `POST /accounts/ACC1001/deposit` `{"amount": 1000}`.
4. Open a second account `ACC1002`, then `POST /transfer`.
5. `GET /accounts/ACC1001/transactions` to see the ledger.

Quick `curl` smoke test (or use the Swagger "Try it out" buttons):
```bash
curl -X POST localhost:8000/customers -H "Content-Type: application/json" \
  -d "{\"name\":\"Ravi\",\"email\":\"ravi@example.com\",\"phone\":\"9876543210\"}"
```

---

## 9. Test It — `tests/test_api.py`

**Thought process:** FastAPI ships a `TestClient` that drives the real app
in-process — no running server needed. Point it at a **throwaway database** by setting
`DATABASE_URL` *before* importing the app, and reset the schema between tests.

```python
import os
os.environ["DATABASE_URL"] = "sqlite:///./test_bank.db"  # BEFORE importing app

import pytest
from fastapi.testclient import TestClient
from app.database import Base, engine
from app.main import app

client = TestClient(app)

@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

def test_transfer_moves_money_atomically():
    cust = client.post("/customers", json={"name":"R","email":"r@e.com","phone":"9000000001"}).json()
    client.post("/accounts", json={"customer_id":cust["id"],"account_number":"ACC1001","initial_deposit":1000})
    client.post("/accounts", json={"customer_id":cust["id"],"account_number":"ACC1002"})
    r = client.post("/transfer", json={"from_account":"ACC1001","to_account":"ACC1002","amount":300})
    assert r.status_code == 200
    assert r.json()["from_account"]["balance"] == 700.0
    assert r.json()["to_account"]["balance"] == 300.0
```

(The repo's `tests/test_api.py` has 11 tests covering the happy path **and** the edge
cases: duplicate email → 400, invalid email → 422, overdraft → 400, negative deposit
→ 422, insufficient transfer → 400, and "only the latest 10 transactions, newest
first".)

**Run the tests:**
```bash
pytest -v
```
Expected: `11 passed`.

> **Why test the edge cases?** Interviewers love asking "what happens if someone
> withdraws more than they have?" Having a test named `test_overdraw_rejected` is a
> mic-drop answer.

---

## 10. The 3-Hour Hackathon Playbook (time budget)

You won't finish everything. **Build in this order** so you always have something
runnable and a clear story:

| Time | Do | Why |
|------|----|----|
| 0:00–0:20 | `database.py` + `models.py` | Nothing works without the schema; relationships are your headline. |
| 0:20–0:35 | `schemas.py` | The contract; unlocks validation for free. |
| 0:35–1:10 | `crud.py` | The actual banking logic — the substance of the round. |
| 1:10–1:40 | `routers/` + `main.py` | Expose it; now `/docs` works and you can demo. |
| 1:40–2:00 | Manual test via `/docs`, then a couple of `pytest` cases | Proof it works + edge-case talking points. |

**If you're running out of time, ship in this priority:** create customer → open
account → deposit → withdraw → transactions list → transfer. Even half of these,
**cleanly layered and explainable**, beats a messy "complete" blob. The blog says it
plainly: *"they were not expecting a complete application… our approach was the key
factor."*

**Talking points to drop unprompted during the demo:**
- "Notice the layered architecture — routing, validation, logic, data."
- "The transfer is atomic — two balances and two ledger rows in one commit."
- "I enabled `PRAGMA foreign_keys=ON` because SQLite doesn't enforce FKs by default."
- "Pydantic rejects bad input with a 422 before my code runs."
- "I know `float` for money is a flaw — production would use `Decimal`/integer paise."

---

## 11. Common Errors & Fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ImportError: email-validator is not installed` | `EmailStr` needs it | `pip install email-validator` (it's in requirements) |
| `sqlite3.OperationalError: no such table` | App ran before `create_all()` | Ensure `Base.metadata.create_all(bind=engine)` runs in `main.py`; restart |
| Foreign keys not enforced | SQLite default | Confirm the `PRAGMA foreign_keys=ON` event listener in `database.py` |
| `AmbiguousForeignKeysError` on `Transaction` | Two FKs to `accounts` | Add `foreign_keys=[account_id]` to the `account` relationship |
| `422` on every request | JSON doesn't match the schema | Check field names/types against `schemas.py`; read the `detail` in the response |
| Tests pollute `bank.db` | Forgot the env override | Set `DATABASE_URL` **before** importing `app` in the test file |
| `RuntimeError: working outside of context` / session closed | Using `db` after request | Don't store sessions; get a fresh one via `Depends(get_db)` |

---

## 12. Recap — What You Can Now Explain

You built, from nothing:
- A **layered FastAPI REST API** (router → schema → crud → model → db).
- **Three related tables** with real **foreign keys** and **cascade deletes**.
- **Pydantic validation** that rejects bad input automatically.
- **Atomic money transfers** with a full **audit-trail ledger**.
- **11 passing tests** including the edge cases.
- A clear story for **why SQL over NoSQL** and **what you'd harden for production**.

That's a complete, defensible project — and you can rebuild it from this file alone.
```
