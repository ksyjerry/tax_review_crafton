"""프롬프트 설정 API — 세법 규정, 판단 사례, 시스템 프롬프트 CRUD."""

import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update

from backend.db.database import async_session
from backend.db.models import PromptConfig

logger = logging.getLogger(__name__)
router = APIRouter()


class PromptUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    is_active: bool | None = None


class PromptCreate(BaseModel):
    category: str
    sub_category: str
    title: str
    content: str
    sort_order: int = 0


@router.get("/prompts")
async def list_prompts(category: str = "", sub_category: str = ""):
    """프롬프트 목록 조회."""
    async with async_session() as session:
        stmt = select(PromptConfig).order_by(
            PromptConfig.category, PromptConfig.sub_category, PromptConfig.sort_order
        )
        if category:
            stmt = stmt.where(PromptConfig.category == category)
        if sub_category:
            stmt = stmt.where(PromptConfig.sub_category == sub_category)

        result = await session.execute(stmt)
        configs = result.scalars().all()

    return {
        "prompts": [
            {
                "id": str(c.id),
                "category": c.category,
                "sub_category": c.sub_category,
                "title": c.title,
                "content": c.content,
                "is_active": c.is_active,
                "sort_order": c.sort_order,
                "updated_at": c.updated_at.strftime("%Y-%m-%d %H:%M") if c.updated_at else "",
            }
            for c in configs
        ]
    }


@router.get("/prompts/{prompt_id}")
async def get_prompt(prompt_id: str):
    """프롬프트 상세 조회."""
    async with async_session() as session:
        result = await session.execute(
            select(PromptConfig).where(PromptConfig.id == prompt_id)
        )
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="프롬프트를 찾을 수 없습니다.")

    return {
        "id": str(config.id),
        "category": config.category,
        "sub_category": config.sub_category,
        "title": config.title,
        "content": config.content,
        "is_active": config.is_active,
        "sort_order": config.sort_order,
    }


@router.put("/prompts/{prompt_id}")
async def update_prompt(prompt_id: str, body: PromptUpdate):
    """프롬프트 수정."""
    async with async_session() as session:
        updates = {k: v for k, v in body.model_dump().items() if v is not None}
        if not updates:
            raise HTTPException(status_code=400, detail="수정할 내용이 없습니다.")

        await session.execute(
            update(PromptConfig)
            .where(PromptConfig.id == prompt_id)
            .values(**updates)
        )
        await session.commit()

    return {"message": "수정되었습니다."}


@router.post("/prompts")
async def create_prompt(body: PromptCreate):
    """프롬프트 추가."""
    async with async_session() as session:
        config = PromptConfig(
            category=body.category,
            sub_category=body.sub_category,
            title=body.title,
            content=body.content,
            sort_order=body.sort_order,
        )
        session.add(config)
        await session.commit()

    return {"message": "추가되었습니다.", "id": str(config.id)}


@router.delete("/prompts/{prompt_id}")
async def delete_prompt(prompt_id: str):
    """프롬프트 삭제."""
    async with async_session() as session:
        result = await session.execute(
            select(PromptConfig).where(PromptConfig.id == prompt_id)
        )
        config = result.scalar_one_or_none()
        if not config:
            raise HTTPException(status_code=404)
        await session.delete(config)
        await session.commit()

    return {"message": "삭제되었습니다."}


async def seed_default_prompts():
    """초기 프롬프트 데이터 시딩 (비어있을 때만)."""
    async with async_session() as session:
        result = await session.execute(select(PromptConfig).limit(1))
        if result.scalar_one_or_none():
            return  # 이미 데이터 있음

    knowledge_dir = Path(__file__).parent.parent / "prompts" / "knowledge"

    defaults = [
        # 시스템 프롬프트
        ("system", "classifier", "분류 시스템 프롬프트",
         "당신은 삼일PwC의 세무 전문가입니다. 계약서 첫 페이지를 읽고 거래를 분류하세요.", 1),
        ("system", "vat", "부가세 시스템 프롬프트",
         "당신은 삼일PwC의 부가가치세 전문가입니다.\n이미 체결된 계약서를 세무 관점에서 검토하여, 세무 처리 시 유의할 사항을 파악합니다.\n판정 기준: 국내 재화/용역→10%과세(§11~14), 수출/해외→영세율(§11①), 면세(§12), 세금계산서(§32).\n계약서에 명시 안 된 사항은 REVIEW_NEEDED.", 2),
        ("system", "wht", "원천세 시스템 프롬프트",
         "당신은 삼일PwC의 원천징수세 전문가입니다.\n이미 체결된 계약서를 세무 관점에서 검토하여, 원천징수 관련 세무 처리 시 유의할 사항을 파악합니다.\n판정 기준: 사업소득 3.3%(§129①5), 기타소득 8.8%/22%(§129①6), 해외→조세조약 제한세율.\n국내 거래→WHT-005~007은 \"해당없음\" PASS. 해외 거래→WHT-002~004는 \"해당없음\" PASS.\nGross-up 조항, 원천세 부담 주체 명시 여부 반드시 확인.", 3),

        # 세법 규정
        ("regulation", "vat", "부가세 판정 Decision Tree",
         _read_file(knowledge_dir / "vat_decision_tree.md"), 1),
        ("regulation", "wht", "원천징수 세율표",
         _read_file(knowledge_dir / "withholding_rates.md"), 2),

        # 판단 사례
        ("case", "vat", "부가세 판단 사례",
         "## 사례 1: 국내 물품공급 계약\n- 계약: 국내 법인 간 마스크 제품 공급\n- 판정: 과세 (10%), 세금계산서 발행 대상\n- 근거: 부가세법 §11, §32\n\n## 사례 2: 소프트웨어 라이선스\n- 계약: 해외 법인으로부터 소프트웨어 라이선스 수입\n- 판정: 대리납부 대상\n- 근거: 부가세법 §52", 1),
        ("case", "wht", "원천세 판단 사례",
         "## 사례 1: 국내 용역 계약\n- 계약: 국내 개인 컨설턴트 용역\n- 판정: 사업소득 3.3% 원천징수\n- 근거: 소득세법 §129①5\n\n## 사례 2: 해외 사용료\n- 계약: 미국 법인에 특허 사용료 지급\n- 판정: 한미 조세조약 제한세율 15% 적용\n- 근거: 한미 조세조약 제12조", 2),
    ]

    async with async_session() as session:
        for cat, sub, title, content, order in defaults:
            session.add(PromptConfig(
                category=cat,
                sub_category=sub,
                title=title,
                content=content,
                sort_order=order,
            ))
        await session.commit()

    logger.info("기본 프롬프트 %d건 시딩 완료", len(defaults))


def _read_file(path: Path) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "(파일 없음)"
