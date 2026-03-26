"""검토 결과 API — DB 기반."""

import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.config import settings
from backend.db.database import async_session
from backend.db.models import ChecklistItemDB, Contract, ReviewResult

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/reviews")
async def list_reviews():
    """모든 계약서 목록 (진행 중 + 완료 + 실패 포함)."""
    async with async_session() as session:
        stmt = (
            select(Contract)
            .options(selectinload(Contract.review))
            .order_by(Contract.created_at.desc())
        )
        result = await session.execute(stmt)
        contracts = result.scalars().all()

    reviews = []
    for c in contracts:
        review = c.review
        reviews.append({
            "contract_id": str(c.id),
            "contract_title": c.title or c.filename,
            "status": c.status,
            "error": c.error,
            "review_date": c.completed_at.strftime("%Y-%m-%d %H:%M") if c.completed_at else "",
            "created_at": c.created_at.strftime("%Y-%m-%d %H:%M") if c.created_at else "",
            "classification": c.classification or {},
            "summary": {
                "total_items": review.total_items if review else 0,
                "pass_count": review.pass_count if review else 0,
                "fail_count": review.fail_count if review else 0,
                "review_needed_count": review.review_needed_count if review else 0,
                "overall_risk": review.overall_risk if review else "LOW",
            },
        })

    return {"reviews": reviews}


@router.get("/reviews/{contract_id}")
async def get_review(contract_id: str):
    """특정 계약서의 전체 검토 결과."""
    async with async_session() as session:
        stmt = (
            select(Contract)
            .where(Contract.id == contract_id)
            .options(
                selectinload(Contract.review),
                selectinload(Contract.checklist_items),
            )
        )
        result = await session.execute(stmt)
        contract = result.scalar_one_or_none()

    if not contract:
        raise HTTPException(status_code=404, detail="검토 결과를 찾을 수 없습니다.")

    if contract.status != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"검토가 아직 완료되지 않았습니다. 현재 상태: {contract.status}",
        )

    review = contract.review
    checklist = []
    for item in sorted(contract.checklist_items, key=lambda x: x.item_id):
        checklist.append({
            "id": item.item_id,
            "category": item.category,
            "item": item.item_name,
            "answer": item.answer,
            "result": item.result,
            "finding": item.finding,
            "evidence": {
                "clause_ref": item.clause_ref,
                "clause_text": item.clause_text,
                "page_numbers": item.page_numbers or [],
                "legal_basis": item.legal_basis,
            },
            "confidence": item.confidence,
            "vision_verified": item.vision_verified,
            "user_confirmed": item.user_confirmed,
            "user_corrected_result": item.user_corrected_result,
            "user_note": item.user_note,
        })

    return {
        "contract_id": str(contract.id),
        "contract_title": contract.title or contract.filename,
        "review_date": contract.completed_at.strftime("%Y-%m-%d %H:%M") if contract.completed_at else "",
        "classification": contract.classification or {},
        "summary": {
            "total_items": review.total_items if review else 0,
            "pass_count": review.pass_count if review else 0,
            "fail_count": review.fail_count if review else 0,
            "review_needed_count": review.review_needed_count if review else 0,
            "overall_risk": review.overall_risk if review else "LOW",
        },
        "checklist": checklist,
    }


@router.delete("/reviews/{contract_id}")
async def delete_review(contract_id: str):
    """계약서 및 관련 검토 결과 삭제."""
    async with async_session() as session:
        from sqlalchemy import delete as sql_delete

        stmt = select(Contract).where(Contract.id == contract_id)
        result = await session.execute(stmt)
        contract = result.scalar_one_or_none()

        if not contract:
            raise HTTPException(status_code=404, detail="계약서를 찾을 수 없습니다.")

        await session.delete(contract)
        await session.commit()

    return {"message": "삭제되었습니다."}


class ChecklistCorrection(BaseModel):
    answer: str
    finding: str
    add_to_learning: bool = True


@router.put("/reviews/{contract_id}/checklist/{item_id}")
async def correct_checklist_item(
    contract_id: str,
    item_id: str,
    body: ChecklistCorrection,
):
    """체크리스트 항목 사용자 수정 + 판단 사례 학습 반영."""
    from datetime import datetime, timezone

    import uuid as _uuid

    try:
        contract_uuid = _uuid.UUID(contract_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="잘못된 계약서 ID")

    async with async_session() as session:
        # 체크리스트 항목 업데이트
        stmt = select(ChecklistItemDB).where(
            ChecklistItemDB.contract_id == contract_uuid,
            ChecklistItemDB.item_id == item_id,
        )
        result = await session.execute(stmt)
        db_item = result.scalar_one_or_none()

        if not db_item:
            raise HTTPException(status_code=404, detail="항목을 찾을 수 없습니다.")

        # 원래 답변 보존
        original_answer = db_item.answer
        original_finding = db_item.finding

        db_item.user_confirmed = True
        db_item.user_corrected_result = "PASS"
        db_item.user_note = body.finding
        db_item.user_confirmed_at = datetime.now(timezone.utc)
        db_item.answer = body.answer

        # 계약서 정보 조회
        contract = await session.get(Contract, contract_uuid)
        contract_title = contract.title if contract else ""

        await session.commit()

    # 판단 사례에 추가 — LLM이 사유를 구조화된 사례로 변환
    if body.add_to_learning:
        from fastapi import Request as _Req

        try:
            case_content = await _generate_structured_case(
                request_app=None,
                item_name=db_item.item_name,
                item_id=item_id,
                contract_title=contract_title,
                original_answer=original_answer,
                corrected_answer=body.answer,
                user_reason=body.finding,
            )
        except Exception as e:
            logger.warning("LLM 사례 변환 실패, 원문 저장: %s", e)
            case_content = (
                f"\n\n## 사용자 수정 사례: {contract_title} — {item_id}\n"
                f"- 항목: {db_item.item_name}\n"
                f"- AI 판정: {original_answer}\n"
                f"- 사용자 수정: {body.answer}\n"
                f"- 수정 사유: {body.finding}\n"
                f"- 수정일: {datetime.now().strftime('%Y-%m-%d')}"
            )

        async with async_session() as session:
            from backend.db.models import PromptConfig

            sub_cat = "vat" if item_id.startswith("VAT") else "wht"
            cat_label = "부가세" if sub_cat == "vat" else "원천세"

            # 항상 새 항목으로 추가 (UI에서 바로 보임)
            session.add(PromptConfig(
                category="case",
                sub_category=sub_cat,
                title=f"[수정사례] {cat_label} {item_id} — {contract_title}",
                content=case_content,
                sort_order=100,
            ))

            await session.commit()

    return {
        "message": "수정되었습니다.",
        "added_to_learning": body.add_to_learning,
    }


async def _generate_structured_case(
    request_app,
    item_name: str,
    item_id: str,
    contract_title: str,
    original_answer: str,
    corrected_answer: str,
    user_reason: str,
) -> str:
    """사용자 수정 사유를 LLM으로 구조화된 판단 사례로 변환."""
    from backend.config import settings
    from backend.utils.genai_client import GenAIClient

    client = GenAIClient(
        base_url=settings.GENAI_BASE_URL,
        api_key=settings.GENAI_API_KEY,
        model=settings.GENAI_MODEL,
    )

    try:
        result = await client.complete(
            system_prompt=(
                "당신은 삼일PwC의 세무 전문가입니다. "
                "사용자가 AI 판단을 수정한 내용을 바탕으로, "
                "향후 유사 계약서 검토 시 참고할 수 있는 구조화된 판단 사례를 작성하세요. "
                "마크다운 형식으로, 간결하고 실무적으로 작성하세요."
            ),
            user_prompt=(
                f"아래 사용자 수정 내용을 구조화된 판단 사례로 변환해주세요.\n\n"
                f"계약서: {contract_title}\n"
                f"검토 항목: {item_id} — {item_name}\n"
                f"AI 판정: {original_answer}\n"
                f"사용자 수정 결과: {corrected_answer}\n"
                f"사용자 수정 사유: {user_reason}\n\n"
                f"아래 형식으로 작성:\n"
                f"## 사례: [한줄 제목]\n"
                f"- 상황: [어떤 계약/거래인지]\n"
                f"- 판정: [올바른 결론]\n"
                f"- 근거: [왜 이렇게 판단해야 하는지]\n"
                f"- 관련 법령: [해당 세법 조항]\n"
                f"- 주의사항: [유사 사례에서 주의할 점]"
            ),
            temperature=0.2,
            max_tokens=1024,
        )
        return result.strip()
    finally:
        await client.close()


@router.get("/reviews/{contract_id}/pdf")
async def get_contract_pdf(contract_id: str):
    """원본 계약서 PDF 파일 서빙."""
    output_dir = settings.outputs_dir / contract_id
    if not output_dir.exists():
        raise HTTPException(status_code=404, detail="PDF 파일을 찾을 수 없습니다.")

    pdf_files = list(output_dir.glob("*.pdf"))
    if not pdf_files:
        raise HTTPException(status_code=404, detail="PDF 파일을 찾을 수 없습니다.")

    return FileResponse(
        path=str(pdf_files[0]),
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )
