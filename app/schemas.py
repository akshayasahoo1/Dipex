from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import date, datetime
from decimal import Decimal


# ── Auth ──────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    name: str
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ── Upload ────────────────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    job_id: str
    status: str


class JobResultResponse(BaseModel):
    status: str
    transaction: Optional[dict] = None
    message: Optional[str] = None


# ── Transaction ───────────────────────────────────────────────────────────────

class TransactionOut(BaseModel):
    id: int
    amount: Decimal
    merchant: Optional[str]
    category: Optional[str]
    upi_id: Optional[str]
    transaction_date: Optional[date]
    confidence_score: Optional[float]
    created_at: datetime

    class Config:
        from_attributes = True


class TransactionUpdate(BaseModel):
    category: str


# ── Dashboard ─────────────────────────────────────────────────────────────────

class DashboardSummary(BaseModel):
    total_spent: float
    by_category: dict
    this_month: float
    vs_last_month: float


# ── Budget ────────────────────────────────────────────────────────────────────

class BudgetCreate(BaseModel):
    category: str
    monthly_limit: Decimal
    month: date


class BudgetOut(BaseModel):
    id: int
    category: str
    monthly_limit: Decimal
    month: date

    class Config:
        from_attributes = True


class BudgetAlert(BaseModel):
    category: str
    monthly_limit: float
    spent: float
    percent: float
