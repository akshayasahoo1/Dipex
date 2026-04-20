from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, extract
from typing import List
from datetime import date
from app.database import get_db
from app import models, schemas
from app.deps import get_current_user

router = APIRouter(prefix="/budgets", tags=["budgets"])


@router.post("", response_model=schemas.BudgetOut, status_code=201)
async def create_budget(
    body: schemas.BudgetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    budget = models.Budget(
        user_id=current_user.id,
        category=body.category,
        monthly_limit=body.monthly_limit,
        month=body.month,
    )
    db.add(budget)
    await db.commit()
    await db.refresh(budget)
    return budget


@router.get("/alerts", response_model=List[schemas.BudgetAlert])
async def budget_alerts(
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    today = date.today()

    result  = await db.execute(
        select(models.Budget).where(
            models.Budget.user_id == current_user.id,
            extract("year",  models.Budget.month) == today.year,
            extract("month", models.Budget.month) == today.month,
        )
    )
    budgets = result.scalars().all()

    alerts = []
    for budget in budgets:
        txn_result = await db.execute(
            select(func.sum(models.Transaction.amount)).where(
                models.Transaction.user_id == current_user.id,
                models.Transaction.category == budget.category,
                extract("year",  models.Transaction.transaction_date) == today.year,
                extract("month", models.Transaction.transaction_date) == today.month,
            )
        )
        spent = float(txn_result.scalar() or 0.0)
        limit = float(budget.monthly_limit)
        pct   = (spent / limit * 100) if limit > 0 else 0.0

        if pct >= 80:
            alerts.append(schemas.BudgetAlert(
                category=budget.category,
                monthly_limit=limit,
                spent=round(spent, 2),
                percent=round(pct, 1),
            ))

    return alerts
