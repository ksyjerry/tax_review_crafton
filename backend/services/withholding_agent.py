"""원천세 검토 Agent — 9개 체크리스트 항목 판정."""

import logging

from backend.models.schemas import (
    ChecklistItem,
    ClassificationResult,
    Evidence,
    ReviewResult,
    StructuredContract,
)
from backend.prompts.withholding_agent_prompt import (
    get_wht_system_prompt,
    get_wht_user_prompt,
)
from backend.services.structure_parser import select_relevant_clauses
from backend.services.vat_agent import _default_item, _parse_checklist_items, _parse_result
from backend.utils.genai_client import GenAIClient

logger = logging.getLogger(__name__)

WHT_ITEMS = [
    ("WHT-001", "원천징수 의무 발생 여부"),
    ("WHT-002", "(국내) 소득 구분"),
    ("WHT-003", "(국내) 원천징수 세율"),
    ("WHT-004", "(국내) 사업소득 업종코드"),
    ("WHT-005", "(해외) 조세조약 적용 여부"),
    ("WHT-006", "(해외) 소득 구분 (조약)"),
    ("WHT-007", "(해외) 제한세율 판정"),
    ("WHT-008", "계약서 내 원천세 문구"),
    ("WHT-009", "Gross-up 조항 확인"),
]


async def run_wht_review(
    client: GenAIClient,
    classification: ClassificationResult,
    contract: StructuredContract,
) -> list[ChecklistItem]:
    """원천세 체크리스트 9항목 검토."""
    relevant = select_relevant_clauses(contract, "withholding")
    clauses_text = "\n\n".join(
        f"[제{c.clause_id}조 {c.title}] (p.{c.start_page})\n{c.text}"
        for c in relevant
    )

    if not clauses_text.strip():
        clauses_text = contract.full_text[:5000]

    classification_dict = classification.model_dump()

    try:
        data = await client.complete_json(
            system_prompt=get_wht_system_prompt(),
            user_prompt=get_wht_user_prompt(classification_dict, clauses_text),
            temperature=0.1,
            max_tokens=4096,
        )

        items_data = data if isinstance(data, list) else data.get("checklist", data.get("items", []))
        items = _parse_checklist_items(items_data, "원천징수")

        # 누락 항목 보충
        existing_ids = {item.id for item in items}
        for item_id, item_name in WHT_ITEMS:
            if item_id not in existing_ids:
                items.append(_default_item(item_id, item_name, "원천징수"))

        # confidence 임계값 적용
        for item in items:
            if item.confidence < 0.7:
                item.result = ReviewResult.REVIEW_NEEDED

        items.sort(key=lambda x: x.id)
        logger.info("원천세 검토 완료: %d항목", len(items))
        return items

    except Exception as e:
        logger.error("원천세 Agent 실패: %s", e)
        return [_default_item(item_id, item_name, "원천징수") for item_id, item_name in WHT_ITEMS]
