"""업로드 및 작업 상태 API."""

import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Request, UploadFile

from backend.config import settings
from backend.db.database import async_session
from backend.db.models import ChecklistItemDB, Contract, ReviewResult
from backend.services.vision_pipeline import run_vision_pipeline
from backend.utils.job_store import (
    cleanup_expired_jobs,
    complete_job,
    create_job,
    fail_job,
    get_job,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/upload")
async def upload_contract(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="계약서 PDF 파일"),
):
    """계약서 PDF 업로드 → 백그라운드 세무 검토 시작."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="PDF 파일만 업로드 가능합니다.")

    cleanup_expired_jobs()

    content = await file.read()
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"파일 크기는 {settings.MAX_FILE_SIZE_MB}MB 이하여야 합니다.",
        )

    job_id = str(uuid.uuid4())
    create_job(job_id, contract_filename=file.filename)

    # DB에 계약서 레코드 생성
    async with async_session() as session:
        contract = Contract(
            id=uuid.UUID(job_id),
            filename=file.filename,
            status="processing",
        )
        session.add(contract)
        await session.commit()

    # 파일 저장
    upload_dir = settings.uploads_dir / job_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = upload_dir / file.filename
    pdf_path.write_bytes(content)

    genai_client = request.app.state.genai_client
    background_tasks.add_task(
        _run_review_task,
        job_id,
        str(pdf_path),
        genai_client,
    )

    return {
        "job_id": job_id,
        "status": "processing",
        "message": f"세무 검토가 시작되었습니다: {file.filename}",
    }


@router.get("/status/{job_id}")
async def get_status(job_id: str):
    """작업 상태 조회 (폴링용). 인메모리에 없으면 DB fallback."""
    job = get_job(job_id)
    if job is not None:
        return {
            "job_id": job["job_id"],
            "status": job["status"],
            "progress": job["progress"],
            "step": job["step"],
            "error": job["error"],
            "contract_filename": job.get("contract_filename", ""),
            "page_count": job.get("page_count", 0),
            "logs": job.get("logs", []),
        }

    # 인메모리에 없으면 DB에서 조회 (서버 재시작 후에도 동작)
    from sqlalchemy import select
    async with async_session() as session:
        stmt = select(Contract).where(Contract.id == job_id)
        result = await session.execute(stmt)
        contract = result.scalar_one_or_none()

    if contract is None:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")

    return {
        "job_id": str(contract.id),
        "status": contract.status,
        "progress": 100 if contract.status == "completed" else 0,
        "step": "완료" if contract.status == "completed" else (contract.error or ""),
        "error": contract.error,
        "contract_filename": contract.filename,
        "page_count": contract.page_count,
        "logs": [],
    }


async def _run_review_task(
    job_id: str,
    pdf_path: str,
    genai_client,
) -> None:
    """백그라운드에서 실행되는 검토 태스크."""
    try:
        report = await run_vision_pipeline(job_id, pdf_path, genai_client)

        # 결과 저장 디렉토리
        output_dir = settings.outputs_dir / job_id
        output_dir.mkdir(parents=True, exist_ok=True)

        # 원본 PDF를 outputs에 보존
        import shutil
        pdf_src = Path(pdf_path)
        pdf_dest = output_dir / pdf_src.name
        if pdf_src.exists():
            shutil.copy2(str(pdf_src), str(pdf_dest))

        # JSON 파일 저장
        output_path = output_dir / "review_report.json"
        output_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

        # DB에 결과 저장
        async with async_session() as session:
            contract_uuid = uuid.UUID(job_id)

            # Contract 업데이트
            from sqlalchemy import select, update
            from datetime import datetime, timezone

            await session.execute(
                update(Contract)
                .where(Contract.id == contract_uuid)
                .values(
                    title=report.contract_title,
                    page_count=len(report.checklist),
                    status="completed",
                    classification=report.classification.model_dump(),
                    completed_at=datetime.now(timezone.utc),
                )
            )

            # ReviewResult 저장
            review = ReviewResult(
                contract_id=contract_uuid,
                total_items=report.summary.total_items,
                pass_count=report.summary.pass_count,
                fail_count=report.summary.fail_count,
                review_needed_count=report.summary.review_needed_count,
                overall_risk=report.summary.overall_risk.value,
            )
            session.add(review)

            # ChecklistItems 저장
            for item in report.checklist:
                db_item = ChecklistItemDB(
                    contract_id=contract_uuid,
                    item_id=item.id,
                    category=item.category,
                    item_name=item.item,
                    answer=item.answer,
                    result=item.result.value,
                    finding=item.finding,
                    confidence=item.confidence,
                    vision_verified=item.vision_verified,
                    clause_ref=item.evidence.clause_ref,
                    clause_text=item.evidence.clause_text,
                    page_numbers=item.evidence.page_numbers,
                    legal_basis=item.evidence.legal_basis,
                )
                session.add(db_item)

            await session.commit()

        complete_job(job_id, str(output_path), review_report=report.model_dump())

    except Exception as exc:
        logger.exception("[%s] 검토 실패", job_id)
        fail_job(job_id, str(exc))

        # DB 상태 업데이트
        try:
            async with async_session() as session:
                from sqlalchemy import update
                await session.execute(
                    update(Contract)
                    .where(Contract.id == uuid.UUID(job_id))
                    .values(status="failed", error=str(exc))
                )
                await session.commit()
        except Exception:
            pass
    finally:
        try:
            import shutil
            upload_dir = settings.uploads_dir / job_id
            if upload_dir.exists():
                shutil.rmtree(upload_dir, ignore_errors=True)
        except Exception:
            pass
