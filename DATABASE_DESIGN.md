# Database Design — Bank Management System

> **Goal of this file:** teach you to **design this database yourself from a blank
> page**, draw the ER diagram, write the schema, and answer **any database question**
> in the round — keys, relationships, normalization, ACID, indexes, SQL vs NoSQL, and
> the infamous *"what is a foreign key and how is it implemented?"*
>
> The original candidate was grilled exactly here. By choosing **SQL**, this is your
> strongest ground — own it.

---

## Table of Contents

1. [How to Design a Database (the method)](#1-how-to-design-a-database-the-method)
2. [Step 1 — Find the Entities & Attributes](#2-step-1--find-the-entities--attributes)
3. [Step 2 — Find the Relationships](#3-step-2--find-the-relationships)
4. [Keys — Primary, Foreign, Unique, Candidate, Composite](#4-keys)
5. [Relationship Types & How to Implement Them](#5-relationship-types--how-to-implement-them)
6. [The ER Diagram (and how to draw it)](#6-the-er-diagram)
7. [The Schema as SQL (DDL)](#7-the-schema-as-sql-ddl)
8. [Normalization (1NF → 2NF → 3NF)](#8-normalization)
9. [Denormalization — and why we store `balance_after`](#9-denormalization)
10. [Constraints & Data Integrity](#10-constraints--data-integrity)
11. [Indexes](#11-indexes)
12. [Transactions & ACID (the banking core)](#12-transactions--acid-the-banking-core)
13. [Data Types & the Money/Float Problem](#13-data-types--the-moneyfloat-problem)
14. [SQL vs NoSQL & Foreign Keys in MongoDB](#14-sql-vs-nosql--foreign-keys-in-mongodb)
15. [The Actual Queries Behind Each Feature](#15-the-actual-queries-behind-each-feature)
16. [Database Interview Q&A](#16-database-interview-qa)

---

## 1. How to Design a Database (the method)

A repeatable recipe for the design hour:

```
1. Entities    → the "things" you store          (nouns → tables)
2. Attributes  → what you know about each thing   (→ columns)
3. Relationships → how entities connect           (→ foreign keys)
4. Keys        → how to identify & link rows      (PK, FK, unique)
5. Normalize   → remove redundancy (aim for 3NF)
6. Constraints & indexes → integrity + speed
```

This is **ER (Entity–Relationship) modeling**: you describe the data as **entities**,
their **attributes**, and the **relationships** between them, then translate that into
tables.

---

## 2. Step 1 — Find the Entities & Attributes

**Technique:** underline the nouns in the problem statement (same as system design).

| Entity | What it is | Attributes |
|--------|------------|------------|
| **Customer** | a person the bank serves | id, name, email, phone, created_at |
| **Account** | a numbered money container | id, account_number, account_type, balance, customer_id, created_at |
| **Transaction** | one record of money moving | id, account_id, type, amount, balance_after, description, related_account_id, timestamp |

> **Concept — entity vs attribute:** an **entity** becomes a table (Customer); an
> **attribute** becomes a column (email). If an attribute is itself a "thing with its
> own attributes and many instances" (a transaction has a type, amount, time…), it's
> really an entity → its own table. That's how `Transaction` separated from
> `Account`.

---

## 3. Step 2 — Find the Relationships

Ask, for each pair: *"how many of B can one A have, and vice versa?"*

- One **Customer** can own **many Accounts**; each account has **one** owner
  → **Customer 1 : many Account**.
- One **Account** has **many Transactions**; each transaction belongs to **one**
  account → **Account 1 : many Transaction**.

```
CUSTOMER ──1───< ACCOUNT ──1───< TRANSACTION
         owns           has-history
```

The `<` (crow's foot) points to the "many" side. These relationships are implemented
with **foreign keys** (next section).

> **Concept — cardinality:** the "how many" of a relationship — one-to-one (1:1),
> one-to-many (1:N), or many-to-many (M:N). Getting cardinality right is the heart of
> DB design.

---

## 4. Keys

Keys are how you **identify** a row and **link** rows across tables. Know all of these
cold — they're guaranteed questions.

| Key | Definition | In this project |
|-----|------------|-----------------|
| **Primary Key (PK)** | Uniquely identifies each row. Exactly one per table. Not null, unique. | `customers.id`, `accounts.id`, `transactions.id` |
| **Foreign Key (FK)** | A column referencing another table's PK; enforces referential integrity. | `accounts.customer_id` → `customers.id`; `transactions.account_id` → `accounts.id` |
| **Unique Key** | Guarantees no duplicate values in a column. Can have several per table; can be null (unlike PK). | `customers.email`, `accounts.account_number` |
| **Candidate Key** | Any column(s) that *could* serve as the PK (unique + not null). | `accounts.id` and `accounts.account_number` are both candidates |
| **Surrogate vs Natural Key** | Surrogate = system-generated id with no business meaning; Natural = a real-world unique attribute. | Surrogate: `id`. Natural: `account_number`, `email` |
| **Composite Key** | A key made of two or more columns together. | Not used here, but e.g. `(account_id, statement_month)` in a statements table |

### Why a surrogate `id` *and* a natural `account_number`?
> "I use an auto-increment **surrogate `id`** as the primary key because it's small,
> stable, and never changes — perfect for foreign keys to point at. The
> **`account_number`** is the human-facing **natural key**; I keep it `UNIQUE` and
> index it because users look accounts up by it, but I don't use it as the PK because
> business identifiers can change or be reformatted, and you don't want every FK to
> change with them."

### Foreign key — the deep answer (this is THE question)
> "A **foreign key** is a column in one table whose values must match a **primary
> key** in another table. It does two things: it **links** rows across tables (this
> account belongs to that customer), and it **enforces referential integrity** — the
> database will **reject** an account whose `customer_id` doesn't point at a real
> customer, and can **cascade** clean-ups when a parent is deleted. It's what turns
> separate tables into a relational model instead of disconnected spreadsheets."

How it's declared here (SQLAlchemy + the SQLite gotcha):
```python
customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
```
```python
# SQLite ignores FKs unless this pragma is ON for each connection:
cursor.execute("PRAGMA foreign_keys=ON")
```

---

## 5. Relationship Types & How to Implement Them

You should be able to implement all three.

### One-to-Many (1:N) — *the one we use*
"One customer, many accounts." **Implementation: put the FK on the *many* side.**
```sql
-- the FK lives in accounts (the many side), pointing at customers (the one side)
accounts.customer_id  →  customers.id
```
ORM convenience: `customer.accounts` (list) and `account.customer` (single).

### One-to-One (1:1)
"One customer, one login profile." Implementation: FK on either side **plus a UNIQUE
constraint** on that FK (so it can't repeat).
```sql
profiles.customer_id  →  customers.id   -- with UNIQUE(customer_id)
```

### Many-to-Many (M:N)
"A customer can hold joint accounts; an account can have many owners." A table can't
store a list, so you introduce a **junction (associative/bridge) table** holding two
FKs.
```sql
CREATE TABLE account_owners (
    account_id  INTEGER REFERENCES accounts(id),
    customer_id INTEGER REFERENCES customers(id),
    PRIMARY KEY (account_id, customer_id)   -- composite PK
);
```
> **Concept — junction table:** every M:N relationship is implemented as **two 1:N
> relationships** through a middle table. The middle table's PK is usually the
> **composite** of the two FKs.

*(Our app models accounts as single-owner — a clean 1:N — but be ready to extend it
to joint accounts on the whiteboard.)*

---

## 6. The ER Diagram

This is one of the **four sketches** you must produce on paper. Draw it like this:

```
┌─────────────────────────┐
│        CUSTOMER         │
├─────────────────────────┤
│ PK  id                  │
│     name                │
│ UQ  email               │
│     phone               │
│     created_at          │
└───────────┬─────────────┘
            │ 1
            │  owns
            │ N
┌───────────▼─────────────┐
│        ACCOUNT          │
├─────────────────────────┤
│ PK  id                  │
│ UQ  account_number      │
│     account_type        │
│     balance             │
│ FK  customer_id ────────┼──► CUSTOMER.id
│     created_at          │
└───────────┬─────────────┘
            │ 1
            │  has history
            │ N
┌───────────▼─────────────┐
│      TRANSACTION        │
├─────────────────────────┤
│ PK  id                  │
│ FK  account_id ─────────┼──► ACCOUNT.id   (owner of this entry)
│     type                │   deposit│withdraw│transfer_in│transfer_out
│     amount              │
│     balance_after       │   (audit snapshot)
│     description         │
│ FK  related_account_id ─┼──► ACCOUNT.id   (counterparty, transfers only; nullable)
│     timestamp           │
└─────────────────────────┘
```

**How to draw it fast on paper:**
1. One box per entity; write the table name on top.
2. List columns; mark `PK`, `FK`, `UQ` (unique) in the margin.
3. Draw a line per relationship; put **1** near the "one" end and **N** (or a crow's
   foot) near the "many" end.
4. Label the line with the relationship verb ("owns", "has").

> **Two FKs to the same table:** `transactions` has *both* `account_id` and
> `related_account_id` pointing at `accounts`. That's legal and useful — it lets one
> transfer row reference both sides. (In the ORM you must say which FK a relationship
> uses: `foreign_keys=[account_id]`.)

---

## 7. The Schema as SQL (DDL)

The same design expressed as raw SQL — useful to show you understand what the ORM
generates underneath. (Be ready to write `CREATE TABLE` by hand on the board.)

```sql
CREATE TABLE customers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT      NOT NULL,
    email       TEXT      NOT NULL UNIQUE,
    phone       TEXT      NOT NULL,
    created_at  DATETIME  DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE accounts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    account_number  TEXT     NOT NULL UNIQUE,
    account_type    TEXT     NOT NULL DEFAULT 'savings',
    balance         REAL     NOT NULL DEFAULT 0.0,
    customer_id     INTEGER  NOT NULL,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE transactions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id          INTEGER  NOT NULL,
    type                TEXT     NOT NULL,          -- deposit/withdraw/transfer_in/out
    amount              REAL     NOT NULL,
    balance_after       REAL     NOT NULL,
    description         TEXT,
    related_account_id  INTEGER,                    -- nullable: only for transfers
    timestamp           DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (account_id)         REFERENCES accounts(id),
    FOREIGN KEY (related_account_id) REFERENCES accounts(id)
);

-- Indexes for the columns we filter / look up on:
CREATE UNIQUE INDEX ix_customers_email          ON customers(email);
CREATE UNIQUE INDEX ix_accounts_account_number   ON accounts(account_number);
CREATE INDEX        ix_transactions_account_id   ON transactions(account_id);
CREATE INDEX        ix_transactions_timestamp    ON transactions(timestamp);
```

> **DDL vs DML:** `CREATE/ALTER/DROP` are **DDL** (Data Definition Language — define
> structure). `SELECT/INSERT/UPDATE/DELETE` are **DML** (Data Manipulation Language —
> work with rows). Worth naming if asked.

---

## 8. Normalization

**Normalization** = organizing tables to **eliminate redundancy** and **avoid update
anomalies**, by splitting data so each fact is stored **once**. You aim for **Third
Normal Form (3NF)** in most apps.

### The three forms you must know

**1NF — atomic values, no repeating groups.**
Every cell holds a single value; no "list" columns.
- ❌ Bad: a `customer` row with `accounts = "ACC1001, ACC1002"`.
- ✅ Ours: each account is its own row in `accounts`. **Pass.**

**2NF — 1NF + no partial dependency.**
(Only relevant when you have a *composite* PK.) Every non-key column must depend on
the **whole** key, not part of it.
- Our tables use single-column surrogate PKs, so partial dependency can't occur.
  **Pass.**

**3NF — 2NF + no transitive dependency.**
No non-key column depends on another non-key column; every column depends on **the
key, the whole key, and nothing but the key**.
- ❌ Bad: storing `customer_name` and `customer_email` *inside* the `accounts` table.
  Then changing a customer's email means updating every one of their account rows (an
  **update anomaly**), and the data can disagree.
- ✅ Ours: accounts store only `customer_id`; the name/email live once in `customers`.
  **Pass.**

> **One-line answer:** "The schema is in 3NF — customer details live once in
> `customers`, accounts reference the customer by id, so there's no duplication and
> no update anomalies."

### Why normalize? (the anomalies it prevents)
- **Update anomaly** — change a fact in many places, risk inconsistency.
- **Insertion anomaly** — can't add a customer without inventing a fake account.
- **Deletion anomaly** — deleting an account accidentally erases the only copy of the
  customer's details.

---

## 9. Denormalization

**Denormalization** = deliberately storing redundant/derived data to make reads
faster or to preserve history — the conscious opposite of normalization.

**Where we did it on purpose: `transactions.balance_after`.**
> "The balance after each transaction is *derivable* by summing the ledger, so
> storing it is technically redundant. I store it anyway because the transactions
> table is an **immutable audit trail** — each row captures the exact balance at that
> moment, so you can read history without recomputing, and it stays correct even if
> business rules change later. In banking, the ledger is the source of truth."

> **Concept — the trade-off:** normalization optimizes for **write consistency and no
> redundancy**; denormalization optimizes for **read speed and historical accuracy**,
> at the cost of storing duplicate/derived data. Real systems mix both deliberately.

---

## 10. Constraints & Data Integrity

Constraints are rules the **database itself** enforces — your last line of defense
even if the app has a bug.

| Constraint | Meaning | In this schema |
|------------|---------|----------------|
| **PRIMARY KEY** | unique + not null identity | every `id` |
| **FOREIGN KEY** | must reference an existing row | `customer_id`, `account_id`, `related_account_id` |
| **UNIQUE** | no duplicate values | `email`, `account_number` |
| **NOT NULL** | value is required | name, email, balance, amount, etc. |
| **DEFAULT** | value used when none given | `balance=0`, `account_type='savings'`, timestamps |
| **CHECK** | a boolean rule on the data | *(could add `CHECK(balance >= 0)`, `CHECK(amount > 0)`)* |
| **CASCADE** | propagate deletes to children | delete customer → delete their accounts → their transactions |

### Three layers of integrity (mention this — it shows depth)
1. **Application validation** (Pydantic) — reject bad input early with a clear 422.
2. **Business rules** (service layer) — no overdraft, unique pre-checks.
3. **Database constraints** — the DB refuses to persist anything that breaks the
   rules, regardless of where the request came from.

> "I validate in the app for good error messages, but I also rely on **database
> constraints** so integrity holds even if a bug slips past the app layer.
> Defense in depth."

### Referential integrity — define it
> "The guarantee that every foreign-key value points to an existing primary-key row —
> no 'dangling' references. The database enforces it: you can't create an account for
> customer 999 if no customer 999 exists, and (without cascade) you can't delete a
> customer who still has accounts."

---

## 11. Indexes

An **index** is a separate sorted data structure (typically a **B-tree**) that lets
the database find rows by a column's value **without scanning the whole table** —
like the index at the back of a book.

| Indexed column | Why |
|----------------|-----|
| `customers.email` (unique) | enforce uniqueness + fast duplicate check on signup |
| `accounts.account_number` (unique) | **every** money operation looks an account up by number |
| `transactions.account_id` | fetch one account's transactions quickly |
| `transactions.timestamp` | order/filter the ledger by time (the "recent 10") |

> **Concept — the trade-off:** indexes make **reads faster** but make **writes
> slightly slower** (every insert/update must also update the index) and use extra
> storage. So you index columns you **filter, join, or sort on** — not every column.
> Primary keys and unique columns are indexed automatically.

Without an index, finding `account_number='ACC1001'` is an **O(n) full table scan**;
with a B-tree index it's roughly **O(log n)**.

---

## 12. Transactions & ACID (the banking core)

A **database transaction** is a group of operations treated as a **single
all-or-nothing unit**. This is the most important DB concept for a bank.

### ACID — know each letter with a banking example
| Property | Meaning | Banking example |
|----------|---------|-----------------|
| **A — Atomicity** | all steps succeed or all roll back | A transfer debits *and* credits, or does neither — never just one |
| **C — Consistency** | the DB moves between valid states; constraints stay true | Total money is conserved; no FK left dangling |
| **I — Isolation** | concurrent transactions don't see each other's half-done work | Two transfers at once don't interleave into a wrong balance |
| **D — Durability** | once committed, it survives crashes/power loss | A confirmed deposit is still there after a reboot |

### How the transfer uses a transaction
```python
# crud.transfer (simplified) — ONE commit wraps all four changes
source.balance -= amount          # debit
dest.balance   += amount          # credit
db.add(transfer_out_row)          # ledger for source
db.add(transfer_in_row)           # ledger for dest
db.commit()    # ← atomic boundary: all of it persists, or none of it does
```
> "If anything between the start and `commit()` raised an exception, the commit never
> runs and SQLAlchemy rolls back — balances revert and no ledger rows are written. So
> a half-completed transfer is impossible. That atomicity is exactly why money can't
> be lost or duplicated."

### Isolation levels (if pushed)
> "Databases offer isolation levels — Read Uncommitted, Read Committed, Repeatable
> Read, Serializable — trading strictness for concurrency. Higher levels prevent
> anomalies like dirty reads, non-repeatable reads, and phantom reads, but reduce
> parallelism. Banking leans toward the stricter end for correctness."

### `COMMIT` vs `ROLLBACK`
- **COMMIT** — make all the transaction's changes permanent.
- **ROLLBACK** — undo everything since the transaction began (on error or by choice).

---

## 13. Data Types & the Money/Float Problem

Choosing column types is part of design. The one they may probe:

> **Q: `balance` is a float — is that safe for money?**
> "No. Floating-point can't represent some decimals exactly, so `0.1 + 0.2 != 0.3`
> and errors accumulate over many transactions. I used `float`/`REAL` for speed in
> the hackathon. In production I'd store money as **integer paise/cents** (e.g. ₹10.50
> as `1050`) or use a fixed-precision **`DECIMAL/NUMERIC(precision, scale)`** column
> with Python's `Decimal`, so every amount is exact."

Other type choices here:
- `id` → `INTEGER` autoincrement (compact, fast PK/FK).
- `account_number`, `email` → `TEXT` (they're identifiers, may have leading zeros).
- timestamps → `DATETIME` stored in **UTC** (convert to local time in the UI).
- `type` → `TEXT` with a fixed set of values (could be a DB `ENUM` / `CHECK`).

---

## 14. SQL vs NoSQL & Foreign Keys in MongoDB

The exact fork the original candidate was tested on. Be fluent **both directions.**

### Why SQL for *this* data
| Banking needs… | SQL gives you… |
|----------------|----------------|
| Strong relationships (customer→account→txn) | foreign keys + joins |
| All-or-nothing transfers | ACID transactions |
| "No orphan / no dangling" guarantees | referential integrity, enforced by the DB |
| A fixed, well-known schema | a rigid schema (a feature here, not a limitation) |

### When NoSQL (e.g. MongoDB) shines
- Schema-flexible / rapidly changing documents.
- Denormalized, read-heavy data (catalogs, user feeds, logs).
- Horizontal scale across many nodes with flexible consistency.

> **Honest balanced take:** "MongoDB now supports multi-document transactions, so it
> *can* do this. But banking data is naturally relational and integrity-critical, so
> with SQL I get foreign keys and ACID **for free from the database**, instead of
> re-implementing them in application code."

### Foreign keys in MongoDB (the trap question)
> "MongoDB has **no real foreign keys**. You either **embed** the related data inside
> the parent document, or store a **manual reference** (the `_id` of another document)
> and resolve it in app code or with a `$lookup` aggregation. Critically, Mongo does
> **not enforce** that the reference points to a real document — there's no
> referential integrity at the DB level; that responsibility moves into your
> application. That's a key reason I chose a relational DB for banking data."

| | SQL (this project) | MongoDB |
|--|--------------------|---------|
| Structure | tables, rows, columns | collections, documents (JSON/BSON) |
| Schema | fixed, enforced | flexible, per-document |
| Relationships | foreign keys + joins | embedding or manual refs (`$lookup`) |
| Referential integrity | enforced by DB | **not enforced** (app's job) |
| Transactions | ACID, mature | supported (multi-doc, newer) |
| Best for | relational, integrity-critical (banking!) | flexible, denormalized, scale-out |

---

## 15. The Actual Queries Behind Each Feature

What the ORM runs underneath — being able to write these in raw SQL impresses.

```sql
-- Create a customer
INSERT INTO customers (name, email, phone) VALUES ('Ravi', 'ravi@x.com', '98765');

-- Open an account (after checking the customer exists)
INSERT INTO accounts (account_number, account_type, balance, customer_id)
VALUES ('ACC1001', 'savings', 1000, 1);

-- Look an account up by number (used by every money operation)
SELECT * FROM accounts WHERE account_number = 'ACC1001';

-- Deposit  (inside a transaction)
UPDATE accounts SET balance = balance + 500 WHERE account_number = 'ACC1001';
INSERT INTO transactions (account_id, type, amount, balance_after)
VALUES (1, 'deposit', 500, 1500);

-- Withdraw (only if funds suffice — guarded in app; could also be a conditional UPDATE)
UPDATE accounts SET balance = balance - 200
WHERE account_number = 'ACC1001' AND balance >= 200;   -- 0 rows ⇒ insufficient

-- Transfer (ONE transaction = atomic)
BEGIN;
  UPDATE accounts SET balance = balance - 300 WHERE account_number = 'ACC1001';
  UPDATE accounts SET balance = balance + 300 WHERE account_number = 'ACC1002';
  INSERT INTO transactions (account_id, type, amount, balance_after, related_account_id)
    VALUES (1, 'transfer_out', 300, 700, 2);
  INSERT INTO transactions (account_id, type, amount, balance_after, related_account_id)
    VALUES (2, 'transfer_in', 300, 300, 1);
COMMIT;

-- Recent 10 transactions, newest first
SELECT * FROM transactions
WHERE account_id = (SELECT id FROM accounts WHERE account_number = 'ACC1001')
ORDER BY timestamp DESC, id DESC
LIMIT 10;

-- A JOIN: show each account with its owner's name
SELECT a.account_number, a.balance, c.name
FROM accounts a
JOIN customers c ON a.customer_id = c.id;
```

> **Concept — JOIN:** combines rows from two tables using a matching column (here the
> FK `accounts.customer_id = customers.id`). An **INNER JOIN** keeps only matches; a
> **LEFT JOIN** keeps all rows of the left table even without a match.

---

## 16. Database Interview Q&A

**Q: What is a primary key vs a foreign key vs a unique key?**
> "A **primary key** uniquely identifies each row — one per table, not null. A
> **foreign key** references another table's primary key to link rows and enforce
> integrity. A **unique key** just forbids duplicate values in a column — you can have
> several, and they can be null. Here: PK = `id`, FK = `customer_id`/`account_id`,
> unique = `email`/`account_number`."

**Q: What is a foreign key and how did you implement it?**
> "A column whose value must match a PK in another table; it links rows and enforces
> referential integrity. I declared it with `ForeignKey('customers.id')` in
> SQLAlchemy, and I had to switch on `PRAGMA foreign_keys=ON` because SQLite doesn't
> enforce FKs by default."

**Q: Explain the relationships in your schema.**
> "Customer-to-Account is one-to-many — the FK `customer_id` lives on the account.
> Account-to-Transaction is also one-to-many — the FK `account_id` lives on the
> transaction. A transfer writes two transaction rows that reference each other's
> account through a second FK, `related_account_id`."

**Q: Is your schema normalized? To what form?**
> "Yes, to 3NF. Customer details are stored once in `customers`; accounts and
> transactions reference customers/accounts by id, so there's no duplication and no
> update anomalies."

**Q: You store `balance_after` — isn't that redundant?**
> "Deliberately. It's a controlled denormalization so the transactions table is an
> immutable audit trail — you can read the balance at any point in history without
> recomputing it from the whole ledger."

**Q: What is ACID? Why does it matter here?**
> "Atomicity, Consistency, Isolation, Durability — the guarantees a transaction
> gives. They matter because a transfer must be atomic: debit and credit both happen
> or neither does, so money is never lost or duplicated."

**Q: How would you handle two simultaneous withdrawals?**
> "That's a lost-update race condition. I'd make the check-and-update atomic with row
> locking (`SELECT ... FOR UPDATE`) or a conditional `UPDATE ... WHERE balance >=
> amount` inside a transaction, so the second one can't overdraw."

**Q: What is an index and what's the downside?**
> "A sorted structure (usually a B-tree) that speeds up lookups on a column from a
> full scan to roughly O(log n). The downside is slower writes and extra storage,
> since every insert must update the index too — so you only index columns you
> filter, join, or sort on."

**Q: SQL or NoSQL for a bank, and why?**
> "SQL — the data is relational and integrity-critical. I want foreign keys and ACID
> transactions enforced by the database. NoSQL is better for flexible, denormalized,
> scale-out data, but for money I'd be re-implementing integrity in app code."

**Q: How do foreign keys work in MongoDB?**
> "They don't, natively. You embed the data or store a manual ObjectId reference and
> resolve it with `$lookup`, but Mongo won't enforce that the reference is valid —
> integrity becomes the application's responsibility."

**Q: How would you evolve the schema later (add a column)?**
> "Not with `create_all()` — that only creates missing tables. I'd use a migration
> tool like **Alembic** to version schema changes and roll them back safely."

---

### See also
- **SYSTEM_DESIGN.md** — how this database fits into the layered system and request flow.
- **INTERVIEW_QA.md** — the exact drive questions, including the MongoDB/foreign-key grilling.
- **DEVELOPMENT_GUIDE.md** — building `models.py` and `database.py` step by step.
```
