"""부가세 Agent 프롬프트."""

from pathlib import Path

_KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"


def _load_vat_decision_tree() -> str:
    path = _KNOWLEDGE_DIR / "vat_decision_tree.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "(부가세 Decision Tree 미등록)"


VAT_SYSTEM_TEMPLATE = """당신은 삼일PwC의 부가가치세 전문가입니다.
아래 판정 기준에 따라 각 체크리스트 항목을 검토하세요.

## 판정 기준
{decision_tree}

## 판정 원칙
- 계약서에 명시된 사실에 기반하여 판단
- 명시되지 않은 사항은 REVIEW_NEEDED로 표시
- confidence 0.7 미만이면 자동 REVIEW_NEEDED
- 각 항목에 대해 반드시 법적 근거(조문 번호)를 명시"""

VAT_USER_TEMPLATE = """## 분류 결과
- 거래유형: {transaction_type}
- 국내/해외: {domestic_or_foreign}
- 상대방: {counterparty_type} ({counterparty_country})
- 소득유형: {income_type}

## 관련 계약 조항
{relevant_clauses}

## 요청
아래 6개 항목을 검토하고 JSON 배열로 응답하세요:

1. VAT-001: 과세/면세/영세 판정
2. VAT-002: 세금계산서 발행 대상 여부
3. VAT-003: 세금계산서 발행 금액 기준 (총액/수수료)
4. VAT-004: 세금계산서 발행 시기
5. VAT-005: 계약서 내 부가세 관련 문구 유무
6. VAT-006: 해외 용역의 영세율 적용 여부

각 항목의 응답 포맷:
{{
  "id": "VAT-001",
  "category": "부가가치세",
  "item": "검토 항목명",
  "result": "PASS" | "FAIL" | "REVIEW_NEEDED",
  "finding": "판정 내용 설명 (2~3문장)",
  "evidence": {{
    "clause_ref": "관련 조항 번호",
    "clause_text": "관련 조항 원문 발췌 (50자 이내)",
    "page_numbers": [12, 13],
    "legal_basis": "부가가치세법 제X조 제Y항"
  }},
  "confidence": 0.92
}}

* PASS: 법적 요건 충족 또는 적절히 처리됨
* FAIL: 법적 요건 미충족, 누락, 또는 오류 발견
* REVIEW_NEEDED: 정보 부족하여 사람 확인 필요

반드시 6개 항목 모두 포함된 JSON 배열로 응답하세요."""


def get_vat_system_prompt() -> str:
    return VAT_SYSTEM_TEMPLATE.format(decision_tree=_load_vat_decision_tree())


def get_vat_user_prompt(
    classification: dict,
    relevant_clauses_text: str,
) -> str:
    return VAT_USER_TEMPLATE.format(
        transaction_type=classification.get("transaction_type", ""),
        domestic_or_foreign=classification.get("domestic_or_foreign", ""),
        counterparty_type=classification.get("counterparty_type", ""),
        counterparty_country=classification.get("counterparty_country", ""),
        income_type=classification.get("income_type", ""),
        relevant_clauses=relevant_clauses_text[:8000],
    )
