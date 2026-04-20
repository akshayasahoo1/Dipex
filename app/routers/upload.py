import uuid
import asyncio
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app import models, schemas
from app.deps import get_current_user
from app.ocr.pipeline import run_pipeline
from app.ml.classifier import predict

router     = APIRouter(tags=["upload"])
_jobs: dict = {}
_jobs_lock  = asyncio.Lock()


@router.post("/upload", response_model=schemas.UploadResponse)
async def upload_screenshot(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, or WebP images accepted")

    image_bytes = await file.read()
    job_id      = str(uuid.uuid4())

    async with _jobs_lock:
        _jobs[job_id] = {"status": "processing", "transaction": None}

    asyncio.create_task(_process_job(job_id, image_bytes, current_user.id, db))

    return schemas.UploadResponse(job_id=job_id, status="processing")


async def _process_job(job_id: str, image_bytes: bytes, user_id: int, db: AsyncSession):
    try:
        loop   = asyncio.get_event_loop()
        fields = await loop.run_in_executor(None, run_pipeline, image_bytes)

        amount     = fields.get("amount") or 0.0
        merchant   = fields.get("merchant") or "Unknown"
        confidence = fields.get("confidence_score", 0.0)

        if confidence < 0.70:
            async with _jobs_lock:
                _jobs[job_id] = {
                    "status":      "low_confidence",
                    "transaction": fields,
                    "message":     "OCR confidence is low — please verify the details manually",
                }
            return

        category, ml_conf = await loop.run_in_executor(None, predict, merchant, amount)

        txn = models.Transaction(
            user_id=user_id,
            amount=amount,
            merchant=merchant,
            category=category,
            upi_id=fields.get("upi_id"),
            transaction_date=fields.get("date"),
            raw_ocr_text=fields.get("raw_text"),
            confidence_score=confidence,
        )
        db.add(txn)
        await db.commit()
        await db.refresh(txn)

        async with _jobs_lock:
            _jobs[job_id] = {
                "status": "done",
                "transaction": {
                    "id":         txn.id,
                    "amount":     float(txn.amount),
                    "merchant":   txn.merchant,
                    "category":   txn.category,
                    "upi_id":     txn.upi_id,
                    "date":       str(txn.transaction_date),
                    "confidence": confidence,
                },
            }

    except Exception as e:
        async with _jobs_lock:
            _jobs[job_id] = {"status": "error", "message": str(e)}


@router.get("/result/{job_id}", response_model=schemas.JobResultResponse)
async def get_result(
    job_id: str,
    current_user: models.User = Depends(get_current_user),
):
    async with _jobs_lock:
        job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return schemas.JobResultResponse(**job)
