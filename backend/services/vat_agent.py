"""부가세 검토 Agent — 6개 체크리스트 항목 판정."""

import logging

from backend.models.schemas import (
    ChecklistItem,
    ClassificationResult,
    Evidence,
    ReviewResult,
    StructuredContract,
)
from backend.prompts.vat_agent_prompt import get_vat_system_prompt, get_vat_user_prompt
from backend.services.structure_parser import select_relevant_clauses
from backend.utils.genai_client import GenAIClient

logger = logging.getLogger(__name__)

VAT_ITEMS = [
    ("VAT-001", "과세/면세/영세 판정"),
    ("VAT-002", "세금계산서 발행 대상 여부"),
    ("VAT-003", "세금계산서 발행 금액 기준"),
    ("VAT-004", "세금계산서 발행 시기"),
    ("VAT-005", "계약서 내 부가세 관련 문구"),
    ("VAT-006", "해외 용역의 영세율 적용"),
]


async def run_vat_review(
    client: GenAIClient,
    classification: ClassificationResult,
    contract: StructuredContract,
) -> list[ChecklistItem]:
    """부가세 체크리스트 6항목 검토."""
    # 관련 조항 선별
    relevant = select_relevant_clauses(contract, "vat")
    clauses_text = "\n\n".join(
        f"[제{c.clause_id}조 {c.title}] (p.{c.start_page})\n{c.text}"
        for c in relevant
    )

    if not clauses_text.strip():
        clauses_text = contract.full_text[:5000]

    classification_dict = classification.model_dump()

    try:
        data = await client.complete_json(
            system_prompt=get_vat_system_prompt(),
            user_prompt=get_vat_user_prompt(classification_dict, clauses_text),
            temperature=0.1,
            max_tokens=4096,
        )

        # JSON 배열 파싱
        items_data = data if isinstance(data, list) else data.get("checklist", data.get("items", []))
        items = _parse_checklist_items(items_data, "부가가치세")

        # 누락 항목 보충
        existing_ids = {item.id for item in items}
        for item_id, item_name in VAT_ITEMS:
            if item_id not in existing_ids:
                items.append(_default_item(item_id, item_name, "부가가치세"))

        # confidence 임계값 적용
        for item in items:
            if item.confidence < 0.7:
                item.result = ReviewResult.REVIEW_NEEDED

        items.sort(key=lambda x: x.id)
        logger.info("부가세 검토 완료: %d항목", len(items))
        return items

    except Exception as e:
        logger.error("부가세 Agent 실패: %s", e)
        return [_default_item(item_id, item_name, "부가가치세") for item_id, item_name in VAT_ITEMS]


def _parse_checklist_items(items_data: list, category: str) -> list[ChecklistItem]:
    """JSON 데이터를 ChecklistItem 리스트로 변환."""
    items = []
    for raw in items_data:
        if not isinstance(raw, dict):
            continue
        evidence_raw = raw.get("evidence", {})
        items.append(ChecklistItem(
            id=raw.get("id", ""),
            category=category,
            item=raw.get("item", ""),
            result=_parse_result(raw.get("result", "REVIEW_NEEDED")),
            finding=raw.get("finding", ""),
            evidence=Evidence(
                clause_ref=evidence_raw.get("clause_ref", ""),
                clause_text=evidence_raw.get("clause_text", ""),
                page_numbers=evidence_raw.get("page_numbers", []),
                legal_basis=evidence_raw.get("legal_basis", ""),
            ),
            confidence=float(raw.get("confidence", 0.5)),
            vision_verified=False,
        ))
    return items


def _parse_result(value: str) -> ReviewResult:
    """문자열 → ReviewResult 변환."""
    value = value.upper().strip()
    if value == "PASS":
        return ReviewResult.PASS
    elif value == "FAIL":
        return ReviewResult.FAIL
    return ReviewResult.REVIEW_NEEDED


def _default_item(item_id: str, item_name: str, category: str) -> ChecklistItem:
    """기본 REVIEW_NEEDED 항목 생성."""
    return ChecklistItem(
        id=item_id,
        category=category,
        item=item_name,
        result=ReviewResult.REVIEW_NEEDED,
        finding="AI 분석 실패 — 사람 확인 필요",
        confidence=0.0,
    )
