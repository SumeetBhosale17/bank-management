# System Design — Bank Management System

> **Goal of this file:** teach you to **design this system yourself, on a blank sheet
> of paper**, and answer any system-design question thrown at you in the round.
>
> Remember the format from the drive: **1 hour of pen-and-paper design first**, then
> code. The design *is* graded — *"our approach to build the system was the key
> factor."* So this file is structured as: **(1) a repeatable method**, **(2) the
> concepts behind each step**, and **(3) the exact thing to draw on paper**.

---

## Table of Contents

1. [What "System Design" Means Here](#1-what-system-design-means-here)
2. [The 6-Step Design Method (use this live)](#2-the-6-step-design-method-use-this-live)
3. [Step 1 — Requirements (functional & non-functional)](#3-step-1--requirements)
4. [Step 2 — Identify Entities & Resources](#4-step-2--identify-entities--resources)
5. [Step 3 — Design the API (the contract)](#5-step-3--design-the-api-the-contract)
6. [Step 4 — Architecture: Layers & Components](#6-step-4--architecture-layers--components)
7. [Step 5 — Data Flow (life of a request)](#7-step-5--data-flow-life-of-a-request)
8. [Step 6 — Edge Cases, Concurrency & Failure](#8-step-6--edge-cases-concurrency--failure)
9. [Core System-Design Concepts](#9-core-system-design-concepts)
10. [How This Scales (for the "what if millions of users" follow-up)](#10-how-this-scales)
11. [The Pen-and-Paper Deliverable](#11-the-pen-and-paper-deliverable)
12. [Design Decisions & Trade-offs Log](#12-design-decisions--trade-offs-log)
13. [System-Design Interview Q&A](#13-system-design-interview-qa)

---

## 1. What "System Design" Means Here

System design = deciding the **pieces of your application, what each one does, and
how they talk to each other** — *before* writing code. For a 3-hour build it is
**not** about Kafka and 10 microservices. It's about showing you can:

- turn a problem statement into **clear components with single responsibilities**,
- design a **clean API** and a **sane data model**,
- reason about **what can go wrong** (overdrafts, race conditions, partial failures),
- and **explain your trade-offs**.

There are two scales of "system design" and you should be ready for both:
- **Application design** (what you actually build): layers, modules, API, data model.
- **Large-scale / distributed design** (the follow-up "how would this handle
  millions of users?"): load balancers, caching, replicas, queues — covered in §10.

---

## 2. The 6-Step Design Method (use this live)

A repeatable recipe you can run on any "build X" prompt in the design hour:

```
1. Requirements   → list functional features + non-functional needs
2. Entities       → the nouns become your data objects/tables
3. API            → the verbs become your endpoints (the contract)
4. Architecture   → arrange components into layers, draw the boxes
5. Data flow      → trace one request end-to-end
6. Edge cases     → what fails? concurrency, validation, atomicity
```

Do them **in order**. Each step feeds the next: nouns → tables, verbs → endpoints,
endpoints → layers, layers → data flow. Spend your design hour producing the
artifacts in [§11](#11-the-pen-and-paper-deliverable).

---

## 3. Step 1 — Requirements

Split every problem into **functional** (what it does) and **non-functional** (how
well it does it). State both out loud in the presentation — it signals maturity.

### Functional requirements (from the problem statement)
1. Admin can **create a customer**.
2. Admin can **open an account** for a customer (by account number).
3. **Deposit** money into an account.
4. **Withdraw** money from an account.
5. **Transfer** money between two accounts.
6. View the **recent 10 transactions** of an account.

### Non-functional requirements (you infer these — say them anyway)
| Need | Why it matters for a bank | How this design addresses it |
|------|---------------------------|------------------------------|
| **Correctness / consistency** | Money can't be lost or duplicated | ACID transactions; atomic transfers |
| **Data integrity** | No orphan accounts/transactions | Foreign keys + DB constraints |
| **Validation** | Reject garbage/malicious input | Pydantic schemas at the boundary |
| **Auditability** | Every money move must be traceable | Immutable `transactions` ledger with `balance_after` |
| **Security** (future) | Only admins, over HTTPS | Auth layer (JWT) — noted as a production gap |
| **Maintainability** | Easy to extend/test under time pressure | Layered architecture, clear separation |
| **Scalability** (future) | Handle growth | Stateless API → horizontal scaling; swap SQLite→Postgres |

> **Concept — functional vs non-functional:** functional = *features* (a deposit
> increases balance). Non-functional = *qualities* (it must be consistent, secure,
> fast). Interviewers love when you volunteer the non-functional ones unprompted.

---

## 4. Step 2 — Identify Entities & Resources

**Technique:** underline the **nouns** in the problem statement. They become your
**entities** (data objects / database tables / REST resources).

> "admin can create new **customers**, open an **account**, deposit/withdraw/transfer
> **money**, and see recent **transactions**."

Nouns → entities:
- **Customer** — a person the bank serves.
- **Account** — a numbered money container owned by a customer.
- **Transaction** — a single record of money moving (the ledger).

(*Admin* is the actor/user of the API, not stored data here. *Money* is an attribute
— `balance`/`amount` — not its own table.)

Then ask **how they relate** (this drives the DB design — see DATABASE_DESIGN.md):
- A customer **has many** accounts (one-to-many).
- An account **has many** transactions (one-to-many).

> **Concept — entity / resource:** in REST, each entity is a **resource** with a URL.
> The same noun is your DB table, your ORM model, your Pydantic schema, and your URL
> path — they line up on purpose.

---

## 5. Step 3 — Design the API (the contract)

**Technique:** the **verbs** in the problem statement become **operations**; map each
to an **HTTP method + URL**. This table *is* your API design.

| Verb (feature) | HTTP method | URL | Request body | Success code |
|----------------|-------------|-----|--------------|--------------|
| Create customer | POST | `/customers` | name, email, phone | 201 |
| List customers | GET | `/customers` | — | 200 |
| Get one customer | GET | `/customers/{id}` | — | 200 |
| Open account | POST | `/accounts` | customer_id, account_number, initial_deposit | 201 |
| Get account | GET | `/accounts/{account_number}` | — | 200 |
| Deposit | POST | `/accounts/{account_number}/deposit` | amount | 200 |
| Withdraw | POST | `/accounts/{account_number}/withdraw` | amount | 200 |
| Transfer | POST | `/transfer` | from, to, amount | 200 |
| Recent transactions | GET | `/accounts/{account_number}/transactions` | — | 200 |

### API design principles you applied (be ready to name them)
- **Resource-oriented URLs** use **nouns, not verbs**: `/accounts`, not
  `/createAccount`. The HTTP method already supplies the verb.
- **Hierarchy expresses ownership:** `/accounts/{acc}/transactions` reads as "the
  transactions belonging to this account."
- **Right method for the job:** GET = read (safe, no side effects), POST = create or
  perform an action that changes state.
- **Actions that aren't pure CRUD** (deposit/withdraw/transfer) are modeled as POST
  **sub-resources/commands** (`/deposit`) because they're *operations*, not records
  you store-and-fetch. Transfer is top-level (`/transfer`) because it spans two
  accounts and belongs to neither.
- **Consistent status codes** (201 create, 200 ok, 400 rule broken, 404 missing, 422
  bad input) so clients can react programmatically.
- **A contract both sides trust:** the request/response JSON shapes are fixed by
  Pydantic schemas; the frontend codes against them.

> **Concept — why API-first?** The API is the boundary between frontend and backend.
> Pin it down early and both halves can be built in parallel against the same
> contract. FastAPI even publishes it as a machine-readable **OpenAPI** spec at
> `/openapi.json`.

---

## 6. Step 4 — Architecture: Layers & Components

**Decision: a layered (a.k.a. clean / n-tier) architecture.** Each layer talks only
to the one directly below it. This is the headline of your presentation.

```
            ┌──────────────────────────────────────────┐
   client → │  PRESENTATION / API LAYER  (routers/)     │  HTTP in/out, status codes
            │     - parse request, call service          │
            └───────────────────┬──────────────────────┘
                                │ calls
            ┌───────────────────▼──────────────────────┐
            │  VALIDATION LAYER  (schemas.py)            │  shape & type checks (Pydantic)
            └───────────────────┬──────────────────────┘
                                │ validated data
            ┌───────────────────▼──────────────────────┐
            │  BUSINESS / SERVICE LAYER  (crud.py)       │  banking rules:
            │     - no overdraft, atomic transfer        │  no HTTP, no raw SQL
            └───────────────────┬──────────────────────┘
                                │ object operations
            ┌───────────────────▼──────────────────────┐
            │  DATA-ACCESS LAYER  (models.py)            │  tables as classes (ORM)
            └───────────────────┬──────────────────────┘
                                │ SQL via SQLAlchemy
            ┌───────────────────▼──────────────────────┐
            │  DATABASE  (database.py → SQLite)          │  storage, transactions
            └──────────────────────────────────────────┘
```

### Each component's single responsibility
| Component | File | Responsibility | Does NOT |
|-----------|------|----------------|----------|
| Routers | `app/routers/*` | HTTP routing, status codes, error→HTTP mapping | contain banking rules |
| Schemas | `app/schemas.py` | Validate input, shape output | touch the DB |
| Service/CRUD | `app/crud.py` | Banking logic, transactions | know about HTTP |
| Models | `app/models.py` | Define tables & relationships | hold business rules |
| Database | `app/database.py` | Engine, sessions, connection config | — |
| App | `app/main.py` | Wire routers, create tables, expose `/docs` | — |

### Why layered architecture? (the explanation that wins points)
- **Separation of concerns** — one reason to change per layer. Swap SQLite→Postgres?
  Only `database.py` changes. Change the web framework? Business logic is untouched.
- **Testability** — test banking rules (`crud.py`) without spinning up HTTP, and test
  HTTP without a real DB (override the `get_db` dependency).
- **Reusability** — the same service layer can be driven by the API, a CLI, or a
  background job.
- **Readability under pressure** — a clear structure is faster to build *and* faster
  to explain in a presentation.

> **Concept — coupling & cohesion:** good design has **low coupling** (layers depend
> on each other minimally, through narrow interfaces) and **high cohesion** (each
> module's code is all about one thing). Layering gives you both.

---

## 7. Step 5 — Data Flow (life of a request)

Be able to **trace one request end-to-end** — it proves you understand your own
system. Example: `POST /accounts/ACC1001/deposit  {"amount": 500}`.

```
1. Uvicorn (ASGI server) receives the HTTP request.
2. FastAPI ROUTES it to deposit() in routers/accounts.py; pulls account_number from URL.
3. Depends(get_db) opens a DB SESSION for this request (closed automatically after).
4. Pydantic VALIDATES the body into DepositRequest.  amount<=0 ? → 422 here, code never runs.
5. Router calls crud.deposit(db, "ACC1001", request)  [BUSINESS LAYER]:
      - look up account (not found → ValueError → 404)
      - balance += amount
      - stage a Transaction ledger row
      - db.commit()   ← balance change + ledger row persist together (atomic)
6. Updated Account object → AccountResponse → SERIALIZED to JSON (only declared fields).
7. FastAPI returns 200 OK with the JSON. Session closes.
```

The **transfer** flow is the showcase — narrate it unprompted:

```
POST /transfer {from, to, amount}
  → validate the two accounts exist and differ
  → check source has enough funds        (else 400)
  → source.balance -= amount
  → dest.balance   += amount
  → write transfer_out row + transfer_in row
  → db.commit()  ← ONE commit for all four changes = ATOMIC (all or nothing)
```

> **Concept — stateless request handling:** each request carries everything needed
> and gets its own fresh DB session; the server keeps no per-client memory between
> requests. That's what lets you run many copies of the API behind a load balancer.

---

## 8. Step 6 — Edge Cases, Concurrency & Failure

Naming failure modes *before you're asked* is what separates a good candidate from a
great one.

| Risk | What goes wrong | Mitigation in this design |
|------|------------------|---------------------------|
| **Overdraft** | Withdraw/transfer more than balance | Explicit `balance < amount` check → 400 |
| **Self-transfer** | from == to corrupts logic | Rejected up front |
| **Bad input** | negative amount, bad email | Pydantic rejects → 422 |
| **Partial failure mid-transfer** | money debited but not credited | Single DB transaction → rollback on error, **atomic** |
| **Duplicate account number / email** | identity collisions | `unique` constraint + pre-check → 400 |
| **Missing account** | operate on nonexistent account | Lookup returns None → 404 |
| **Race condition** (two withdrawals at once) | both see old balance, double-spend | (gap) needs **row locking** / optimistic concurrency — see below |
| **Duplicate request** (network retry) | double deposit | (gap) needs **idempotency keys** |

### Concurrency — the classic banking question
Two withdrawals hit ACC1001 (balance 100) at the same time, each for 80:
```
T1 reads balance=100 ─┐
T2 reads balance=100 ─┤  both see 100, both think 80 is fine
T1 writes balance=20  │
T2 writes balance=20  ┘  → 160 withdrawn from a 100 account! (lost update)
```
**Fixes** (state these):
- **Pessimistic locking:** `SELECT ... FOR UPDATE` locks the row so T2 waits for T1.
- **Optimistic locking:** a version column or a conditional update
  `UPDATE accounts SET balance = balance - 80 WHERE id=? AND balance >= 80` — if 0
  rows change, you lost the race; retry.
- Either way, the **read-check-write must be inside one transaction**.

> SQLite + a single process largely serializes writes, so the demo is safe — but you
> must show you know the general problem and its fixes for Postgres/MySQL.

---

## 9. Core System-Design Concepts

A glossary you can deploy in answers.

- **Client–Server model** — the frontend (client) requests; the backend (server)
  holds the logic and data. They communicate over HTTP with JSON.
- **REST** — an architectural style: resources at URLs, HTTP methods as verbs,
  stateless, standard status codes. (Full detail in INTERVIEW_QA.md §5.)
- **Statelessness** — the server stores no client session between requests; every
  request is self-contained. Enables horizontal scaling and simplicity.
- **API contract** — the agreed request/response shapes. Pydantic + OpenAPI make it
  explicit and machine-readable.
- **Separation of concerns** — each part of the system has one job. The organizing
  principle of the whole design.
- **Single Responsibility Principle (SRP)** — a module/class should have one reason
  to change. Applied per layer here.
- **DRY (Don't Repeat Yourself)** — shared logic lives once (e.g. `get_account_by_number`,
  `_record_transaction` are reused).
- **Idempotency** — a repeated operation has the same effect as doing it once. GET is
  idempotent; POST isn't, which is why money POSTs need idempotency keys for safety.
- **ACID transaction** — Atomicity, Consistency, Isolation, Durability. The guarantee
  that makes a transfer safe (detail in DATABASE_DESIGN.md).
- **Dependency Injection** — the framework supplies a component's dependencies (e.g.
  the DB session via `Depends(get_db)`) instead of the code creating them. Improves
  testability and resource handling.
- **Horizontal vs vertical scaling** — horizontal = more machines; vertical = a
  bigger machine. Stateless APIs scale horizontally; databases usually scale
  vertically first, then via replicas/sharding.
- **Latency vs throughput** — latency = time for one request; throughput = requests
  per second. Different optimizations (caching helps latency; more workers help
  throughput).

---

## 10. How This Scales

When they ask *"what if this bank had 10 million customers?"*, walk **up** from the
current design. You don't need to have built it — you need to reason about it.

```
                       ┌─────────────┐
   many clients  ───►  │ Load Balancer│  spreads traffic across API copies
                       └──────┬───────┘
                  ┌───────────┼───────────┐
              ┌───▼──┐    ┌───▼──┐    ┌───▼──┐
              │ API 1│    │ API 2│    │ API 3│   stateless → just add more
              └───┬──┘    └───┬──┘    └───┬──┘
                  └───────────┼───────────┘
                       ┌──────▼───────┐     ┌──────────┐
                       │  Primary DB  │────►│ Read      │  read replicas for
                       │ (writes)     │     │ Replicas  │  GET-heavy traffic
                       └──────┬───────┘     └──────────┘
                              │
                       ┌──────▼───────┐
                       │    Cache      │  (Redis) hot reads, e.g. account lookups
                       └──────────────┘
```

Scaling levers, roughly in the order you'd reach for them:
1. **Stateless API + load balancer** → run N copies of the app; the API is already
   stateless, so this "just works."
2. **Stronger database** → move SQLite → **PostgreSQL** (real concurrency, locking,
   connection pooling). One connection-string change thanks to the ORM.
3. **Read replicas** → send `GET` traffic (account/transaction reads) to replicas,
   keep writes on the primary.
4. **Caching (Redis)** → cache hot, rarely-changing reads (customer profile) to cut
   DB load and latency. Be careful caching balances (consistency).
5. **Connection pooling** → reuse DB connections instead of opening one per request.
6. **Asynchronous processing (message queue)** → push non-critical work (email
   notifications, statements, fraud scoring) onto a queue (RabbitMQ/Kafka) so the
   request returns fast.
7. **Database partitioning / sharding** → if a single DB can't hold it all, split by
   customer id range or region.
8. **Idempotency + retries + monitoring** → reliability at scale.

> Be honest about consistency: money systems prefer **strong consistency** over
> raw availability. You scale reads aggressively but keep writes strictly
> transactional. (This is the CAP trade-off in plain language.)

---

## 11. The Pen-and-Paper Deliverable

In the design hour, produce these **four sketches** — that's what they grade:

1. **Requirements list** — functional bullets + a few non-functional ones.
2. **API table** — the verbs→endpoints table from §5.
3. **Architecture diagram** — the layered box diagram from §6 (client → router →
   schema → service → model → DB).
4. **ER diagram** — the three tables and their relationships (see DATABASE_DESIGN.md).

Plus a tiny **data-flow arrow** for one tricky operation (the transfer) showing the
single atomic commit. If you draw these four things clearly, you can *talk* for ten
minutes off them — which is exactly what the presentation round wants.

> Tip: write a one-line **"decisions" note** beside each sketch (e.g. "SQL chosen for
> ACID + relations"). It pre-empts half their questions.

---

## 12. Design Decisions & Trade-offs Log

Keeping an explicit decisions log is itself a senior signal. State the decision, the
reason, and the trade-off you accepted.

| Decision | Why | Trade-off accepted |
|----------|-----|--------------------|
| **Layered architecture** | Separation of concerns, testable, explainable | A little more boilerplate than one big file |
| **REST over HTTP/JSON** | Universal, simple, frontend-agnostic | Less efficient than gRPC for internal calls |
| **SQL (SQLite) over NoSQL** | Relational data + ACID + integrity | SQLite is single-writer; swap to Postgres to scale |
| **ORM (SQLAlchemy)** | Portability, safety, work in objects | Abstraction can hide costly queries (N+1) |
| **Pydantic validation at the edge** | Reject bad data before logic | Slight serialization overhead |
| **Service layer raises ValueError** | Keep HTTP out of business logic | Router must translate errors |
| **Synchronous transfer in one txn** | Simplicity + atomicity | Holds a lock briefly; fine at this scale |
| **`create_all()` not migrations** | Fast for a hackathon | Can't evolve schema; production needs Alembic |
| **`float` for money** | Quick to build | Rounding errors; production uses Decimal/integer paise |
| **No auth (yet)** | Time-boxed scope | Insecure; production needs JWT + roles |

---

## 13. System-Design Interview Q&A

**Q: Walk me through how you designed this system.**
> "I listed the functional and non-functional requirements, pulled the **entities**
> from the nouns (customer, account, transaction) and the **operations** from the
> verbs, mapped those operations to a **REST API**, arranged the code into **layers**
> — router, schema, service, model, database — and then traced a request end-to-end
> and handled the edge cases like overdrafts and atomic transfers."

**Q: Why a layered architecture? Why not put everything in one file?**
> "Separation of concerns. Each layer has one responsibility and one reason to
> change, which makes the system testable, replaceable, and — importantly for a
> presentation — explainable. I can swap the database or the web framework without
> touching the banking rules."

**Q: Why REST? What are its principles?**
> "REST models the app as **resources** at URLs, uses **HTTP methods** as verbs, is
> **stateless**, and uses **standard status codes**. It's universal — any client can
> consume JSON over HTTP — and it's simple to reason about and document."

**Q: What does stateless mean and why does it matter?**
> "The server keeps no per-client memory between requests; each request is
> self-contained and gets a fresh DB session. It matters because I can run many
> copies of the API behind a load balancer — any server can handle any request."

**Q: How do you keep a transfer safe?**
> "Both balance changes and both ledger rows happen inside a single database
> transaction with one commit. It's **atomic** — all of it persists or none of it
> does — so money can't be lost or duplicated even if something fails mid-way."

**Q: Two people withdraw at once — what happens?**
> "That's a race condition / lost update. The fix is to make the read-check-write
> atomic with **row locking** (`SELECT ... FOR UPDATE`) or a conditional
> `UPDATE ... WHERE balance >= amount` (optimistic concurrency), inside a
> transaction. SQLite serializes writes so the demo is safe, but I'd need this on
> Postgres."

**Q: How would this scale to millions of users?**
> "The API is stateless, so I scale it **horizontally** behind a load balancer. I'd
> move to PostgreSQL, add **read replicas** for the GET-heavy endpoints, put **Redis**
> in front for hot reads, use **connection pooling**, and push non-critical work like
> notifications onto a **message queue**. Money writes stay strictly transactional —
> I trade some availability for strong consistency."

**Q: How do frontend and backend stay in sync?**
> "Through the **API contract**. The request/response shapes are fixed by Pydantic
> and published as an **OpenAPI** schema, from which you can even generate a typed
> client, so the two sides can't silently drift apart."

**Q: What are the biggest risks/gaps in your design?**
> "No authentication, `float` for money, no concurrency control on balance updates,
> and `create_all()` instead of migrations. All are deliberate hackathon trade-offs
> — I can name the production fix for each."

**Q: How is this testable?**
> "Each layer in isolation: I can unit-test the service layer's banking rules with a
> plain DB session and no HTTP, and integration-test the API with FastAPI's
> `TestClient` against a throwaway database. The project ships 11 such tests."

---

### See also
- **DATABASE_DESIGN.md** — the data model, keys, normalization, ACID, and SQL behind this system.
- **INTERVIEW_QA.md** — the exact drive questions, tech-stack defense, and concept deep-dives.
- **DEVELOPMENT_GUIDE.md** — build it from scratch, command by command.
```
