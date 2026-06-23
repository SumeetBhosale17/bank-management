"""
Application entry point.

Run it with:   uvicorn app.main:app --reload
Then open:     http://127.0.0.1:8000/docs   (interactive Swagger UI)
"""

from fastapi import FastAPI

from app import models  # noqa: F401  (imported so models register on Base)
from app.database import Base, engine
from app.routers import accounts, customers, transactions

# Create every table that doesn't exist yet. Fine for a hackathon / demo;
# real projects use a migration tool (Alembic) instead. See INTERVIEW_QA.md.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Bank Management System",
    description=(
        "Admin panel API for a bank. Create customers, open accounts, deposit, "
        "withdraw, transfer money, and view recent transactions."
    ),
    version="1.0.0",
)

# Mount the three feature areas.
app.include_router(customers.router)
app.include_router(accounts.router)
app.include_router(transactions.router)


@app.get("/", tags=["Health"], summary="Health check")
def root():
    return {
        "status": "ok",
        "service": "Bank Management System",
        "docs": "/docs",
    }
