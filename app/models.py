from sqlalchemy import (
    Column, Integer, String, Numeric, Float,
    Date, DateTime, ForeignKey, Text, func
)
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id            = Column(Integer, primary_key=True, index=True)
    email         = Column(String(255), unique=True, nullable=False, index=True)
    name          = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at    = Column(DateTime(timezone=True), server_default=func.now())

    transactions = relationship("Transaction", back_populates="user", cascade="all, delete")
    budgets      = relationship("Budget",      back_populates="user", cascade="all, delete")


class Transaction(Base):
    __tablename__ = "transactions"

    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    amount           = Column(Numeric(12, 2), nullable=False)
    merchant         = Column(Text, nullable=True)
    category         = Column(String(100), nullable=True)
    upi_id           = Column(String(255), nullable=True)
    transaction_date = Column(Date, nullable=True)
    raw_ocr_text     = Column(Text, nullable=True)
    confidence_score = Column(Float, nullable=True)
    created_at       = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="transactions")


class Budget(Base):
    __tablename__ = "budgets"

    id            = Column(Integer, primary_key=True, index=True)
    user_id       = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category      = Column(String(100), nullable=False)
    monthly_limit = Column(Numeric(12, 2), nullable=False)
    month         = Column(Date, nullable=False)

    user = relationship("User", back_populates="budgets")
