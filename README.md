# 🏦 Bank Management System (Admin API)

A REST API admin panel for a bank, built for a **Zensar-style hackathon round**.
An admin can **create customers, open accounts, deposit, withdraw, transfer money
between accounts, and view the last 10 transactions**.

**Stack:** Python · FastAPI · Pydantic · SQLAlchemy · SQLite · Uvicorn · pytest

> 📘 Four companion docs ship with this project:
> - **[INTERVIEW_QA.md](INTERVIEW_QA.md)** — every question you might get (the exact
>   ones from the drive blog), tech-stack defense, concepts in depth, curveballs.
> - **[SYSTEM_DESIGN.md](SYSTEM_DESIGN.md)** — design the system yourself: a 6-step
>   method, architecture, REST, scaling, and the pen-and-paper deliverable.
> - **[DATABASE_DESIGN.md](DATABASE_DESIGN.md)** — design the database yourself: ER
>   modeling, keys, relationships, normalization, ACID, indexes, SQL vs NoSQL.
> - **[DEVELOPMENT_GUIDE.md](DEVELOPMENT_GUIDE.md)** — rebuild the whole project from
>   scratch with no external help: commands, code, and the thought process.

---

## Features → Endpoints

| Feature | Method & Endpoint |
|---------|-------------------|
| Create a customer | `POST /customers` |
| List / get customers | `GET /customers`, `GET /customers/{id}` |
| Open an account | `POST /accounts` |
| Get account by number | `GET /accounts/{account_number}` |
| Deposit money | `POST /accounts/{account_number}/deposit` |
| Withdraw money | `POST /accounts/{account_number}/withdraw` |
| Transfer money | `POST /transfer` |
| Recent 10 transactions | `GET /accounts/{account_number}/transactions` |
| Health check | `GET /` |

Interactive API docs are auto-generated at **`/docs`** (Swagger) and **`/redoc`**.

---

## Quick Start

```bash
# 1. Create & activate a virtual environment
python -m venv venv
venv\Scripts\Activate.ps1        # Windows PowerShell
# source venv/bin/activate       # macOS / Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the server
uvicorn app.main:app --reload

# 4. Open the interactive docs
#    http://127.0.0.1:8000/docs
```

### Run the tests
```bash
pytest -v          # 11 tests: happy path + edge cases
```

---

## Try It (end-to-end flow)

```bash
# 1) Create a customer  -> note the returned "id"
curl -X POST localhost:8000/customers -H "Content-Type: application/json" \
  -d "{\"name\":\"Ravi Kumar\",\"email\":\"ravi@example.com\",\"phone\":\"9876543210\"}"

# 2) Open an account for that customer (use the id from step 1)
curl -X POST localhost:8000/accounts -H "Content-Type: application/json" \
  -d "{\"customer_id\":1,\"account_number\":\"ACC1001\",\"initial_deposit\":1000}"

# 3) Open a second account
curl -X POST localhost:8000/accounts -H "Content-Type: application/json" \
  -d "{\"customer_id\":1,\"account_number\":\"ACC1002\"}"

# 4) Transfer money between them
curl -X POST localhost:8000/transfer -H "Content-Type: application/json" \
  -d "{\"from_account\":\"ACC1001\",\"to_account\":\"ACC1002\",\"amount\":250}"

# 5) View ACC1002's transaction history
curl localhost:8000/accounts/ACC1002/transactions
```

---

## Architecture

```
HTTP → Router (app/routers/)  →  Schemas (app/schemas.py)  →  CRUD/Service (app/crud.py)
                                                                      │
                                                       Models (app/models.py)
                                                                      │
                                                       Database (app/database.py → SQLite)
```

Each layer has one job: routing handles HTTP, schemas validate, CRUD holds the
banking rules, models define the tables, and the database layer manages the engine
and sessions.

### Data model

```
CUSTOMER 1──< ACCOUNT 1──< TRANSACTION
```

- One **customer** owns many **accounts** (FK `accounts.customer_id`).
- One **account** has many **transactions** (FK `transactions.account_id`).
- A **transfer** writes two ledger rows linked by `related_account_id`, committed
  atomically.

---

## Project Structure

```
bank-management/
├── app/
│   ├── database.py        # engine, session, Base, get_db dependency
│   ├── models.py          # Customer, Account, Transaction (+ relationships/FKs)
│   ├── schemas.py         # Pydantic request/response models
│   ├── crud.py            # business logic (no overdraft, atomic transfer)
│   ├── main.py            # FastAPI app, mounts routers
│   └── routers/
│       ├── customers.py
│       ├── accounts.py
│       └── transactions.py
├── tests/test_api.py      # 11 end-to-end tests
├── requirements.txt
├── README.md
├── INTERVIEW_QA.md        # Q&A, tech-stack defense, concepts
├── SYSTEM_DESIGN.md       # design the system yourself
├── DATABASE_DESIGN.md     # design the database yourself
└── DEVELOPMENT_GUIDE.md   # build from scratch, step by step
```

---

## Notes & Known Trade-offs

This is a hackathon-scoped build. Deliberate simplifications (all discussed in
[INTERVIEW_QA.md](INTERVIEW_QA.md) §8):

- **Money stored as `float`** — fine for a demo; production should use `Decimal` or
  integer paise.
- **No authentication** — production needs JWT auth + an admin role.
- **`create_all()` instead of migrations** — production should use Alembic.
- **SQLite** — swap for PostgreSQL in production by changing one connection string.
```
