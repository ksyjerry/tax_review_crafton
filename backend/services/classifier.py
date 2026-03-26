"""거래 분류 서비스 — 계약서를 거래유형/상대방/소득유형으로 분류."""

import logging

from backend.models.schemas import ClassificationResult, StructuredContract
from backend.prompts.classifier_prompt import (
    get_classifier_system_prompt,
    get_classifier_user_prompt,
)
from backend.utils.genai_client import GenAIClient

logger = logging.getLogger(__name__)


async def classify_contract(
    client: GenAIClient,
    contract: StructuredContract,
) -> ClassificationResult:
    """계약서를 분류하여 거래유형/상대방/소득유형 판정.

    분류 실패 시 기본값(REVIEW_NEEDED) 반환.
    """
    # 관련 텍스트 준비
    key_clauses = []
    for clause in contract.clauses[:10]:  # 최대 10개 조항
        key_clauses.append(f"[제{clause.clause_id}조 {clause.title}]\n{clause.text}")

    # 조항이 없으면 전체 텍스트 사용
    if not key_clauses:
        key_clauses_text = contract.full_text[:5000]
    else:
        key_clauses_text = "\n\n".join(key_clauses)

    parties_text = " / ".join(contract.parties) if contract.parties else "(미확인)"

    try:
        data = await client.complete_json(
            system_prompt=get_classifier_system_prompt(),
            user_prompt=get_classifier_user_prompt(
                contract_title=contract.title or "(제목 미확인)",
                parties=parties_text,
                key_clauses_text=key_clauses_text,
            ),
            temperature=0.1,
            max_tokens=2048,
        )

        result = ClassificationResult(
            transaction_type=data.get("transaction_type", ""),
            domestic_or_foreign=data.get("domestic_or_foreign", ""),
            counterparty_type=data.get("counterparty_type", ""),
            counterparty_country=data.get("counterparty_country", ""),
            income_type=data.get("income_type", ""),
            classification_reasoning=data.get("classification_reasoning", ""),
        )
        logger.info(
            "분류 완료: %s, %s, %s",
            result.transaction_type,
            result.counterparty_type,
            result.income_type,
        )
        return result

    except Exception as e:
        logger.error("분류 실패: %s", e)
        return ClassificationResult(
            transaction_type="혼합",
            domestic_or_foreign="국내",
            counterparty_type="국내_사업자",
            counterparty_country="한국",
            income_type="사업소득",
            classification_reasoning=f"AI 분류 실패 — 사람 확인 필요. 오류: {e}",
        )
