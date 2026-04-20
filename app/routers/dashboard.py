from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import date
from collections import defaultdict
from app.database import get_db
from app import models, schemas
from app.deps import get_current_user

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=schemas.DashboardSummary)
async def dashboard_summary(
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    today      = date.today()
    this_month = today.month
    this_year  = today.year
    last_month = 12 if this_month == 1 else this_month - 1
    last_year  = this_year - 1 if this_month == 1 else this_year

    result   = await db.execute(
        select(models.Transaction).where(models.Transaction.user_id == current_user.id)
    )
    all_txns = result.scalars().all()

    total_spent    = sum(float(t.amount) for t in all_txns)
    by_category    = defaultdict(float)
    this_month_sum = 0.0
    last_month_sum = 0.0

    for txn in all_txns:
        cat = txn.category or "Other"
        by_category[cat] += float(txn.amount)

        if txn.transaction_date:
            if txn.transaction_date.year == this_year and txn.transaction_date.month == this_month:
                this_month_sum += float(txn.amount)
            if txn.transaction_date.year == last_year and txn.transaction_date.month == last_month:
                last_month_sum += float(txn.amount)

    return schemas.DashboardSummary(
        total_spent=round(total_spent, 2),
        by_category=dict(by_category),
        this_month=round(this_month_sum, 2),
        vs_last_month=round(this_month_sum - last_month_sum, 2),
    )
