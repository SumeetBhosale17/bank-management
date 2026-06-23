"""
End-to-end API tests using FastAPI's TestClient.

We point DATABASE_URL at a throwaway file BEFORE importing the app, so these
tests never touch the real bank.db. The fixture wipes and recreates the
schema for a clean slate.

Run with:   pytest -v
"""

import os

# Must be set before `app` is imported, because app.database reads it at import.
os.environ["DATABASE_URL"] = "sqlite:///./test_bank.db"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_db():
    """Give every test a brand-new, empty database."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _make_customer(email="ravi@example.com"):
    return client.post(
        "/customers",
        json={"name": "Ravi Kumar", "email": email, "phone": "9876543210"},
    )


def _open_account(customer_id, number, initial=0.0):
    return client.post(
        "/accounts",
        json={
            "customer_id": customer_id,
            "account_number": number,
            "account_type": "savings",
            "initial_deposit": initial,
        },
    )


def test_health_check():
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_create_customer():
    resp = _make_customer()
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "ravi@example.com"
    assert "id" in body


def test_duplicate_email_rejected():
    _make_customer()
    resp = _make_customer()  # same email again
    assert resp.status_code == 400


def test_invalid_email_rejected():
    resp = client.post(
        "/customers",
        json={"name": "X", "email": "not-an-email", "phone": "12345678"},
    )
    assert resp.status_code == 422  # Pydantic validation error


def test_open_account_with_initial_deposit():
    cust = _make_customer().json()
    resp = _open_account(cust["id"], "ACC1001", initial=1000.0)
    assert resp.status_code == 201
    assert resp.json()["balance"] == 1000.0


def test_deposit_and_withdraw():
    cust = _make_customer().json()
    _open_account(cust["id"], "ACC1001", initial=100.0)

    dep = client.post("/accounts/ACC1001/deposit", json={"amount": 500})
    assert dep.status_code == 200
    assert dep.json()["balance"] == 600.0

    wd = client.post("/accounts/ACC1001/withdraw", json={"amount": 200})
    assert wd.status_code == 200
    assert wd.json()["balance"] == 400.0


def test_overdraw_rejected():
    cust = _make_customer().json()
    _open_account(cust["id"], "ACC1001", initial=50.0)
    resp = client.post("/accounts/ACC1001/withdraw", json={"amount": 100})
    assert resp.status_code == 400
    assert "Insufficient" in resp.json()["detail"]


def test_negative_deposit_rejected():
    cust = _make_customer().json()
    _open_account(cust["id"], "ACC1001")
    resp = client.post("/accounts/ACC1001/deposit", json={"amount": -10})
    assert resp.status_code == 422  # gt=0 constraint


def test_transfer_moves_money_atomically():
    cust = _make_customer().json()
    _open_account(cust["id"], "ACC1001", initial=1000.0)
    _open_account(cust["id"], "ACC1002", initial=0.0)

    resp = client.post(
        "/transfer",
        json={"from_account": "ACC1001", "to_account": "ACC1002", "amount": 300},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["from_account"]["balance"] == 700.0
    assert body["to_account"]["balance"] == 300.0


def test_transfer_insufficient_funds():
    cust = _make_customer().json()
    _open_account(cust["id"], "ACC1001", initial=100.0)
    _open_account(cust["id"], "ACC1002")
    resp = client.post(
        "/transfer",
        json={"from_account": "ACC1001", "to_account": "ACC1002", "amount": 500},
    )
    assert resp.status_code == 400


def test_recent_transactions_returns_at_most_10_newest_first():
    cust = _make_customer().json()
    _open_account(cust["id"], "ACC1001", initial=0.0)

    # 12 deposits => only the latest 10 should come back.
    for i in range(1, 13):
        client.post("/accounts/ACC1001/deposit", json={"amount": i})

    resp = client.get("/accounts/ACC1001/transactions")
    assert resp.status_code == 200
    txns = resp.json()
    assert len(txns) == 10
    # newest first => the last deposit (amount 12) is on top
    assert txns[0]["amount"] == 12.0
