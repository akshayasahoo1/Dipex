from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, extract
from typing import List, Optional
from app.database import get_db
from app import models, schemas
from app.deps import get_current_user

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=List[schemas.TransactionOut])
async def list_transactions(
    category: Optional[str] = Query(None),
    month: Optional[str]    = Query(None, description="YYYY-MM"),
    skip: int               = Query(0, ge=0),
    limit: int              = Query(20, le=100),
    db: AsyncSession        = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = select(models.Transaction).where(
        models.Transaction.user_id == current_user.id
    )
    if category:
        query = query.where(models.Transaction.category == category)
    if month:
        year, mon = month.split("-")
        query = query.where(
            extract("year",  models.Transaction.transaction_date) == int(year),
            extract("month", models.Transaction.transaction_date) == int(mon),
        )
    query  = query.order_by(models.Transaction.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.put("/{txn_id}", response_model=schemas.TransactionOut)
async def update_category(
    txn_id: int,
    body: schemas.TransactionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.Transaction).where(
            models.Transaction.id == txn_id,
            models.Transaction.user_id == current_user.id,
        )
    )
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")
    txn.category = body.category
    await db.commit()
    await db.refresh(txn)
    return txn


@router.delete("/{txn_id}", status_code=204)
async def delete_transaction(
    txn_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.Transaction).where(
            models.Transaction.id == txn_id,
            models.Transaction.user_id == current_user.id,
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Transaction not found")
    await db.execute(
        delete(models.Transaction).where(
            models.Transaction.id == txn_id,
            models.Transaction.user_id == current_user.id,
        )
    )
    await db.commit()
