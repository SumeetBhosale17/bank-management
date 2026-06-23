# Bank Management System — Interview Q&A & Concepts

> Everything you need to **explain, defend, and survive cross-questioning** on this
> project in a Zensar-style presentation round.
>
> This project intentionally uses **SQL (SQLite + SQLAlchemy)** instead of MongoDB.
> The original candidate used MongoDB and was grilled on *"why not SQL?"* and
> *"what is a foreign key?"*. By choosing SQL, **foreign keys and relationships
> become your strength, not your weak spot** — but you must also be ready to defend
> *why SQL over NoSQL*. Both directions are covered below.

---

## Table of Contents

1. [60-Second Project Pitch](#1-60-second-project-pitch)
2. [The Exact Questions From the Blog (Answered)](#2-the-exact-questions-from-the-blog-answered)
3. [Tech Stack — Defended Choice by Choice](#3-tech-stack--defended-choice-by-choice)
4. [Build Walkthrough — The Life of a Request](#4-build-walkthrough--the-life-of-a-request)
5. [Core Concepts in Depth](#5-core-concepts-in-depth)
6. [Database Design & Relationships](#6-database-design--relationships)
7. [Likely Follow-up / Curveball Questions](#7-likely-follow-up--curveball-questions)
8. [What I'd Improve for Production](#8-what-id-improve-for-production)
9. [One-Line Cheat Sheet](#9-one-line-cheat-sheet)

---

## 1. 60-Second Project Pitch

> "I built the **admin/back-end API for a bank** using **Python and FastAPI**. It
> exposes a REST API that lets an admin **create customers, open accounts, deposit,
> withdraw, transfer money between accounts, and view the last 10 transactions**.
>
> Data is stored in **SQLite** through the **SQLAlchemy ORM**, with three related
> tables — `customers`, `accounts`, and `transactions` — linked by **foreign keys**.
> All input and output is validated by **Pydantic** schemas, so malformed requests
> are rejected automatically with a clear error. FastAPI auto-generates interactive
> **Swagger docs at `/docs`**, which doubles as my test UI.
>
> The core banking rules — no overdrafts, atomic transfers, unique account numbers —
> live in a dedicated CRUD/service layer so they're independent of the web layer."

Memorise this. It answers "explain what you built" in one breath and seeds every
follow-up question with a hook you *want* them to pull on.

---

## 2. The Exact Questions From the Blog (Answered)

These are the **actual questions** asked in the round, adapted to this project.

### Q1. "Explain everything that you implemented."

Walk them through the **6 features** mapped to **endpoints**:

| # | Feature | HTTP method + endpoint | What it does |
|---|---------|------------------------|--------------|
| 1 | Create a customer | `POST /customers` | Validates name/email/phone, stores a customer, rejects duplicate emails |
| 2 | Open an account | `POST /accounts` | Creates an account **for an existing customer** with a unique account number and optional opening balance |
| 3 | Deposit | `POST /accounts/{acc}/deposit` | Increases balance, writes a `deposit` ledger entry |
| 4 | Withdraw | `POST /accounts/{acc}/withdraw` | Decreases balance **only if funds are sufficient**, writes a `withdraw` entry |
| 5 | Transfer | `POST /transfer` | Moves money between two accounts **atomically** (both sides succeed or neither does) |
| 6 | Recent transactions | `GET /accounts/{acc}/transactions` | Returns the latest 10 ledger entries, newest first |

Supporting endpoints: `GET /customers`, `GET /customers/{id}`, `GET /accounts/{acc}`,
and `GET /` (health check).

Then mention the **architecture in layers** (this is what impresses):

```
Client → Router (HTTP)  →  Schemas (validation)  →  CRUD/Service (rules)  →  ORM Models  →  SQLite
```

> Say: *"I separated concerns into layers — routing, validation, business logic, and
> data — so each piece is testable and replaceable. For example, I can swap SQLite
> for PostgreSQL by changing one connection string, because the business logic never
> talks to the database directly in raw SQL."*

### Q2. "Tell me about the different HTTP request methods."

| Method | Purpose | CRUD | Safe? | Idempotent? | Used here for |
|--------|---------|------|-------|-------------|---------------|
| **GET** | Read a resource | Read | ✅ yes | ✅ yes | Fetch customers, accounts, transactions |
| **POST** | Create / trigger an action | Create | ❌ no | ❌ no | Create customer, open account, deposit, withdraw, transfer |
| **PUT** | Replace a resource fully | Update | ❌ no | ✅ yes | (Not used — would update a whole customer record) |
| **PATCH** | Update part of a resource | Update | ❌ no | ❌ usually no | (Not used — e.g. change just a phone number) |
| **DELETE** | Remove a resource | Delete | ❌ no | ✅ yes | (Not used — e.g. close an account) |

Definitions they may probe:
- **Safe** = does not change server state (GET, HEAD). You can call it freely.
- **Idempotent** = calling it N times has the same effect as calling it once.
  - `GET` and `DELETE` are idempotent; deleting an already-deleted thing is still "gone".
  - `PUT` is idempotent (you set the full state to X every time).
  - **`POST` is *not* idempotent** — two deposit POSTs = two deposits. *(Great place
    to mention idempotency keys; see Q7.6.)*

> Why are my money operations POST and not PUT? Because depositing isn't "setting the
> balance to a value" — it's an **action** that depends on the current state
> (`balance += amount`). That's a non-idempotent command, which is classic POST.

### Q3. "How will you integrate this server with your front end?"

(The blog candidate hadn't built a frontend — neither is required here. Answer the
*integration model*, confidently.)

> "The backend is a **stateless JSON REST API**, so any frontend — React, Angular,
> a mobile app, or plain HTML+fetch — talks to it over HTTP. A React admin panel
> would:
> 1. Call endpoints with `fetch`/`axios`, e.g. `axios.post('/customers', {name, email, phone})`.
> 2. Read JSON responses and render them (a table of accounts, a transactions list).
> 3. Show validation errors returned as `422`/`400` next to the form fields.
>
> Two practical things I'd configure:
> - **CORS** (`fastapi.middleware.cors.CORSMiddleware`) so the browser allows the
>   frontend's origin to call the API.
> - The **auto-generated OpenAPI schema at `/openapi.json`** can generate a fully
>   typed TypeScript client, so the frontend and backend never drift out of sync."

Show you understand the **contract**: frontend and backend agree on URLs + JSON
shapes; Pydantic *is* that contract on the server side.

```jsx
// Example: opening an account from a React form
async function openAccount(form) {
  const res = await fetch("http://localhost:8000/accounts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      customer_id: form.customerId,
      account_number: form.accountNumber,
      initial_deposit: form.initialDeposit,
    }),
  });
  if (!res.ok) throw new Error((await res.json()).detail); // surface 400/422
  return res.json(); // the created account
}
```

### Q4. "Draw a DB diagram and explain how the models interact."

See [Section 6](#6-database-design--relationships) for the full ER diagram. The
30-second version:

```
CUSTOMER (1) ───< (many) ACCOUNT (1) ───< (many) TRANSACTION
```

- A **customer** can own **many accounts** (one-to-many).
- An **account** has **many transactions** — its ledger/history (one-to-many).
- The links are foreign keys: `accounts.customer_id → customers.id`,
  `transactions.account_id → accounts.id`.
- A transfer creates **two** transaction rows (one `transfer_out` on the source,
  one `transfer_in` on the destination) linked via `related_account_id`.

### Q5. "Why did you use SQLite/SQL and not MongoDB?" *(the reverse of the blog Q)*

This is your home turf because the data is **highly relational and transactional**.

> "Banking data is the textbook case for a **relational database**:
> 1. **Strong relationships** — customers own accounts, accounts own transactions.
>    These are natural foreign-key relationships, and I want the database itself to
>    *enforce* that you can't have an account with no owner, or a transaction
>    pointing at a non-existent account (**referential integrity**).
> 2. **ACID transactions** — a transfer must be **all-or-nothing**. Relational
>    databases give me real transactions: I debit one account and credit another in
>    a single commit; if anything fails, it rolls back and no money is lost or
>    created. This is non-negotiable for money.
> 3. **A fixed, well-known schema** — a customer always has a name, email, phone; an
>    account always has a number and balance. There's no benefit to schema-less
>    documents here.
> 4. **SQLite specifically** because it's **zero-config and file-based** — perfect
>    for a 3-hour hackathon and a demo. The ORM (SQLAlchemy) means I can move to
>    **PostgreSQL/MySQL in production by changing one line** — the connection string."

If they push *"but MongoDB is faster/scales better"*:

> "For read-heavy, denormalised, schema-flexible data (catalogs, logs, user
> profiles), Mongo is great. But money needs strict consistency over raw write
> throughput. I'd rather the database refuse an invalid transfer than scale a
> system that can silently corrupt balances. Mongo *does* support multi-document
> transactions now, but with relational data I'd be fighting the tool."

### Q6. "What is a foreign key, and how is it implemented (here / in MongoDB)?"

**Definition:**
> "A **foreign key** is a column in one table whose value must match a **primary
> key** in another table. It's how a relational database **links rows across tables**
> and **enforces referential integrity** — the DB will reject an account whose
> `customer_id` doesn't point to a real customer, and (with cascade) can clean up
> child rows when a parent is deleted."

**In this project (SQL):**
```python
# app/models.py
customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
account_id  = Column(Integer, ForeignKey("accounts.id"),  nullable=False)
```
Plus an important SQLite detail you should mention to show depth:
```python
# app/database.py — SQLite ignores FKs unless you turn the pragma ON per connection
cursor.execute("PRAGMA foreign_keys=ON")
```
> "I explicitly enabled `PRAGMA foreign_keys=ON` because SQLite, for historical
> reasons, doesn't enforce foreign keys by default. Without it, the FK columns would
> just be plain integers with no guarantees."

**In MongoDB (be ready, since the blog asked this):**
> "MongoDB has **no real foreign keys**. You either:
> 1. **Embed** the related data inside the parent document (denormalisation), or
> 2. Store a **manual reference** — an `ObjectId` of another document — and resolve
>    it in application code or with a `$lookup` aggregation.
>
> Crucially, Mongo does **not enforce** that the reference points to a real document
> — there's no referential integrity at the database level. That responsibility
> moves into your application. That's exactly why, for relational banking data, I
> preferred a SQL database that enforces these links for me."

---

## 3. Tech Stack — Defended Choice by Choice

| Layer | Choice | One-sentence defense |
|-------|--------|----------------------|
| Language | **Python** | Fast to write under time pressure; huge ecosystem; readable in a presentation. |
| Web framework | **FastAPI** | Async, extremely fast, and gives **automatic validation + interactive docs** for free. |
| Validation | **Pydantic v2** | Declarative request/response models; invalid data is rejected before my code runs. |
| ORM | **SQLAlchemy 2.0** | Work with Python objects instead of raw SQL; portable across databases. |
| Database | **SQLite** | Zero-config, file-based, built into Python — ideal for a hackathon, swappable later. |
| Server | **Uvicorn** | High-performance ASGI server that runs FastAPI's async app. |
| Tests | **pytest + TestClient** | Fast, readable end-to-end tests against the real app. |

### Why FastAPI (vs Flask/Django)?
- **Validation is built in** via Pydantic — Flask needs extra libraries (marshmallow,
  flask-restful) wired up by hand.
- **Automatic, interactive API docs** (`/docs` Swagger, `/redoc`) generated from the
  code — perfect for a demo where you have no frontend.
- **Type hints drive everything** — the function signature *is* the spec.
- **Async-native and very fast** (built on Starlette + Uvicorn), comparable to Node/Go.
- Lighter than Django for a pure API — no templates/admin/ORM baggage I don't need
  (though Django would also be a defensible "batteries-included" choice).

### Why Pydantic?
- It's the **validation and serialization boundary**. A `DepositRequest` with
  `amount: float = Field(gt=0)` means **negative or zero deposits are rejected
  automatically with a 422** — I never write that `if` check.
- Response models (`from_attributes=True`) let me return an ORM object and have it
  **serialised to exactly the JSON shape I declared** — no leaking internal fields.
- It's the **contract** the frontend codes against.

### Why SQLAlchemy + SQLite?
- SQLAlchemy lets me **think in objects and relationships**, not string SQL — safer
  (no SQL injection from hand-built queries) and **portable**.
- SQLite needs **no server, no install, no credentials** — it's a single file. Great
  for a timed hackathon. In production I'd point the same code at PostgreSQL by
  changing the connection URL.

---

## 4. Build Walkthrough — The Life of a Request

Trace a **deposit** end to end. Being able to narrate this proves you understand
your own code.

`POST /accounts/ACC1001/deposit` with body `{"amount": 500}`:

1. **Uvicorn** (ASGI server) receives the HTTP request and hands it to FastAPI.
2. **Routing**: FastAPI matches the path to `deposit()` in `app/routers/accounts.py`,
   extracting `account_number="ACC1001"` from the URL.
3. **Dependency injection**: `Depends(get_db)` opens a fresh SQLAlchemy **session**
   for this request (and guarantees it's closed afterwards via the `finally` block).
4. **Validation**: the JSON body is parsed into a `DepositRequest`. If `amount` were
   `-5` or missing, Pydantic returns **422 Unprocessable Entity** here — my code
   never runs.
5. **Business logic**: the router calls `crud.deposit(db, "ACC1001", request)`, which:
   - looks the account up by number (404 path if not found),
   - increases `balance`,
   - **stages a `Transaction` ledger row** (`_record_transaction`),
   - `db.commit()` — both the balance change and the ledger row are persisted
     **together in one transaction**.
6. **Serialization**: the updated `Account` ORM object is returned and Pydantic's
   `AccountResponse` turns it into JSON (only the declared fields).
7. **Response**: FastAPI sends `200 OK` with the account JSON. Session closes.

The **transfer** is the showcase: it changes **two** balances and writes **two**
ledger rows, then commits **once** — so it's **atomic**. Mention this unprompted.

---

## 5. Core Concepts in Depth

### REST (REpresentational State Transfer)
An architectural style for APIs. Key ideas you can state:
- **Resources** identified by URLs (`/customers/1`, `/accounts/ACC1001`).
- **HTTP methods** express the action (GET read, POST create, …).
- **Stateless**: every request carries everything needed; the server keeps no
  per-client session between requests. (Easier to scale — any server can handle any
  request.)
- **Standard status codes** communicate outcome (2xx success, 4xx client error,
  5xx server error).

### HTTP status codes used here
| Code | Meaning | When this API returns it |
|------|---------|--------------------------|
| `200 OK` | Success (read/update) | Deposit, withdraw, transfer, GETs |
| `201 Created` | Resource created | Create customer, open account |
| `400 Bad Request` | Broken business rule | Insufficient funds, duplicate email, transfer to self |
| `404 Not Found` | Resource doesn't exist | Unknown account/customer |
| `422 Unprocessable Entity` | Input failed validation | Negative amount, invalid email, missing field |
| `500 Internal Server Error` | Unhandled bug | (Should never happen on purpose) |

> Know the difference between **400 and 422**: 422 = the request was *well-formed but
> semantically invalid per the schema* (FastAPI/Pydantic raise this automatically).
> 400 = the request was valid input but **violates a business rule** I check myself
> (e.g. you simply don't have enough money).

### CRUD
The four basic persistent-storage operations, and how they map here:
| CRUD | SQL | HTTP | Example in this project |
|------|-----|------|-------------------------|
| Create | `INSERT` | POST | `create_customer`, `create_account` |
| Read | `SELECT` | GET | `get_account_by_number`, `get_recent_transactions` |
| Update | `UPDATE` | PUT/PATCH/POST | balance changes on deposit/withdraw |
| Delete | `DELETE` | DELETE | (cascade deletes configured, no endpoint exposed) |

### ORM (Object-Relational Mapping)
> "An ORM maps **database tables to Python classes** and **rows to objects**. Instead
> of writing `INSERT INTO customers ...`, I create a `Customer(...)` object and call
> `db.add()` / `db.commit()`. Benefits: I work in one language, I get portability
> across databases, and I avoid hand-writing SQL (which reduces injection risk).
> The trade-off is a layer of abstraction that can hide expensive queries — e.g. the
> **N+1 query problem** — which you fix with eager loading."

### Dependency Injection (`Depends`)
> "FastAPI's `Depends(get_db)` injects a database session into each endpoint. The
> framework calls `get_db()`, gives me the `db`, and runs my cleanup (`db.close()`)
> after the response. This keeps **resource management out of my handlers** and makes
> them **trivially testable** — I can override the dependency in tests."

### Transactions & Atomicity (ACID)
The single most important concept for a banking app:
- **A**tomicity — all steps of a transfer happen, or none do.
- **C**onsistency — the DB moves from one valid state to another (constraints hold).
- **I**solation — concurrent transactions don't see each other's half-done work.
- **D**urability — once committed, it survives a crash.

> "In `transfer()` I debit the source and credit the destination, write both ledger
> rows, then call `db.commit()` exactly once. If any step raised, the commit never
> happens and SQLAlchemy rolls back — the balances are untouched. That atomicity is
> why money can't be lost or duplicated."

### Pydantic validation vs business validation
- **Pydantic (schema) validation** = *shape and type* of data: "amount must be a
  positive number", "email must look like an email". Happens automatically → 422.
- **Business validation** = *rules about state*: "you can't withdraw more than your
  balance", "account numbers are unique". I check these in the CRUD layer → 400.

---

## 6. Database Design & Relationships

### ER Diagram

```
┌─────────────────────────┐
│        CUSTOMER         │
├─────────────────────────┤
│ id            PK        │
│ name                    │
│ email         UNIQUE    │
│ phone                   │
│ created_at              │
└───────────┬─────────────┘
            │ 1
            │
            │ owns (one-to-many)
            │
            │ many
┌───────────▼─────────────┐
│        ACCOUNT          │
├─────────────────────────┤
│ id              PK      │
│ account_number  UNIQUE  │
│ account_type            │
│ balance                 │
│ customer_id     FK ─────┼──► CUSTOMER.id
│ created_at              │
└───────────┬─────────────┘
            │ 1
            │
            │ has history (one-to-many)
            │
            │ many
┌───────────▼─────────────┐
│      TRANSACTION        │
├─────────────────────────┤
│ id                  PK  │
│ account_id          FK ─┼──► ACCOUNT.id   (the account this entry belongs to)
│ type                    │   (deposit/withdraw/transfer_in/transfer_out)
│ amount                  │
│ balance_after           │   (immutable snapshot = audit trail)
│ description             │
│ related_account_id  FK ─┼──► ACCOUNT.id   (the OTHER account, for transfers)
│ timestamp               │
└─────────────────────────┘
```

### How the models interact
- **Customer → Account**: one-to-many. `accounts.customer_id` is the FK. In Python,
  `customer.accounts` gives the list of that customer's accounts (the ORM
  `relationship`).
- **Account → Transaction**: one-to-many. `transactions.account_id` is the FK.
  `account.transactions` gives the ledger.
- **Transfer linkage**: a transfer writes **two** transaction rows. Each references
  the counterparty account through `related_account_id` — a *second* FK back to
  `accounts`. (This is why the model declares `foreign_keys=[account_id]` on the
  relationship: there are two FKs to the same table, so SQLAlchemy needs to know
  which one the `account` relationship uses.)
- **Cascade**: `cascade="all, delete-orphan"` means deleting a customer deletes their
  accounts, and deleting an account deletes its transactions — no orphan rows.

### Why store `balance_after` on each transaction?
> "It makes the transaction table an **immutable audit log**. Anyone can reconstruct
> the account's history and verify the running balance without recomputing from the
> start. In real banking, the ledger is the source of truth."

### Normalization (if asked)
The schema is **normalized**: customer details live once in `customers`, not copied
onto every account or transaction. Accounts reference the customer by `id`. This
avoids update anomalies (change a phone number in exactly one place).

---

## 7. Likely Follow-up / Curveball Questions

**7.1 "Why is `balance` a float? Isn't that dangerous for money?"**
> "Yes — floats have rounding errors (`0.1 + 0.2 != 0.3`). I used `float` for
> simplicity in the hackathon. In production I'd store money as **integer paise/cents**
> or use Python's `Decimal` with a SQL `NUMERIC(precision, scale)` column, so every
> amount is exact." *(Knowing this flaw and naming the fix scores more points than
> hiding it.)*

**7.2 "Two people withdraw at the same time — what happens?" (race condition)**
> "With SQLite and a single process it's effectively serialized, but in general this
> is a **race condition**: both reads see the old balance and both withdraw. The fix
> is **pessimistic locking** (`SELECT ... FOR UPDATE` to lock the row) or **optimistic
> locking** (a version column / conditional `UPDATE ... WHERE balance >= amount`), run
> inside a transaction so the check and the update are atomic."

**7.3 "How would you secure this? There's no auth."**
> "Right now anyone can call it. I'd add **authentication** (OAuth2 + JWT bearer
> tokens, which FastAPI supports first-class via `OAuth2PasswordBearer`) and
> **authorization** (only an authenticated admin role can hit these endpoints). I'd
> also enforce **HTTPS**, **rate limiting**, and audit logging."

**7.4 "`create_all()` creates tables — how do you change the schema later?"**
> "`Base.metadata.create_all()` only creates *missing* tables; it won't alter
> existing ones. For evolving a schema in production you use a **migration tool —
> Alembic** — which versions schema changes (add a column, etc.) and can roll them
> back."

**7.5 "What's the N+1 problem and do you have it?"**
> "If I listed every customer and then lazily loaded each one's accounts, that's 1
> query for customers + N queries for accounts = N+1. I'd fix it with **eager
> loading** (`joinedload`/`selectinload`). My current endpoints don't trigger it, but
> it's the classic ORM pitfall to watch for."

**7.6 "A deposit request is sent twice due to a network retry — double deposit?"**
> "Yes, because POST isn't idempotent. The standard fix is an **idempotency key** —
> the client sends a unique key per logical operation; the server records it and
> ignores duplicates. Stripe's API works this way."

**7.7 "Why a separate CRUD layer instead of putting logic in the routers?"**
> "Separation of concerns. Routers handle HTTP (status codes, parsing); the CRUD
> layer holds banking rules. I can unit-test the rules without HTTP, reuse them from
> a CLI or a background job, and swap the web framework without touching the logic."

**7.8 "What does `response_model` actually do?"**
> "It tells FastAPI the exact output shape. It (a) **filters** the response to only
> those fields — so I can't accidentally leak internal data — (b) **validates** the
> output, and (c) **documents** it in the OpenAPI schema."

**7.9 "How are you handling errors?"**
> "Pydantic returns 422 for bad input automatically. For business errors my CRUD
> functions raise `ValueError`, and the routers catch them and translate to
> `HTTPException` with a 400/404 and a clear `detail` message. So the client always
> gets a meaningful status code and message."

**7.10 "Primary key vs unique key vs foreign key?"**
> "**Primary key** uniquely identifies a row (one per table, not null) — my `id`
> columns. **Unique key** guarantees no duplicates in a column but isn't the row's
> identity and can be more than one — my `email` and `account_number`. **Foreign key**
> references another table's primary key to link rows and enforce integrity —
> `customer_id`, `account_id`."

**7.11 "Could a customer have multiple accounts? Show me where that's modeled."**
> "Yes — that's the one-to-many `Customer.accounts` relationship. Nothing stops a
> customer from owning ACC1001 (savings) and ACC1002 (current); each account row just
> carries the same `customer_id`."

---

## 8. What I'd Improve for Production

A crisp "I know this is a 3-hour build" list — say this *before* they ask:

1. **Money as `Decimal`/integer paise**, not `float`.
2. **Authentication & authorization** (JWT, admin role).
3. **Row-level locking** on balance updates to handle concurrency.
4. **Alembic migrations** instead of `create_all()`.
5. **PostgreSQL** instead of SQLite for real concurrency and scale.
6. **Idempotency keys** on money-moving POSTs.
7. **Structured logging, monitoring, and an audit trail** on every money movement.
8. **Pagination** on list endpoints; **rate limiting**; **CORS** locked to known origins.
9. A **React/Next.js admin frontend** consuming this API.

---

## 9. One-Line Cheat Sheet

- **What:** REST API admin panel for a bank (customers, accounts, deposit, withdraw, transfer, last-10 transactions).
- **Stack:** Python · FastAPI · Pydantic · SQLAlchemy · SQLite · Uvicorn · pytest.
- **Why SQL not Mongo:** relational data + ACID transactions + referential integrity = money's requirements.
- **Foreign key:** a column referencing another table's primary key; enforces integrity; `ForeignKey("customers.id")`; in SQLite needs `PRAGMA foreign_keys=ON`; Mongo has none (manual refs/embedding).
- **Transfer is atomic:** two balances + two ledger rows, one `commit`, all-or-nothing.
- **HTTP:** GET read (safe, idempotent), POST create/act (neither), PUT replace (idempotent), PATCH partial, DELETE remove (idempotent).
- **422 vs 400:** 422 = schema/validation (auto, Pydantic); 400 = business rule (I check it).
- **Biggest known flaw:** float for money → use Decimal/integer paise in production.
```
