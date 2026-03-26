"""원천세 Agent 프롬프트."""

from pathlib import Path

_KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"


def _load_withholding_rates() -> str:
    path = _KNOWLEDGE_DIR / "withholding_rates.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "(원천징수 세율표 미등록)"


WHT_SYSTEM_TEMPLATE = """당신은 삼일PwC의 원천징수세 전문가입니다.
아래 판정 기준에 따라 각 체크리스트 항목을 검토하세요.

## 판정 기준
{withholding_rates}

## 판정 원칙
- 국내/해외 구분에 따라 적용 세율표가 다름
- 해외 거래: 조세조약 적용 여부를 반드시 확인
- 계약서에 원천세 부담 주체가 미명시인 경우 REVIEW_NEEDED
- Gross-up 조항 유무를 반드시 확인
- confidence 0.7 미만이면 자동 REVIEW_NEEDED"""

WHT_USER_TEMPLATE = """## 분류 결과
- 거래유형: {transaction_type}
- 국내/해외: {domestic_or_foreign}
- 상대방: {counterparty_type} ({counterparty_country})
- 소득유형: {income_type}

## 관련 계약 조항
{relevant_clauses}

## 요청
아래 9개 항목을 검토하고 JSON 배열로 응답하세요:

1. WHT-001: 원천징수 의무 발생 여부
2. WHT-002: (국내) 소득 구분 — 사업소득 vs 기타소득
3. WHT-003: (국내) 원천징수 세율
4. WHT-004: (국내) 사업소득 업종코드
5. WHT-005: (해외) 조세조약 적용 여부
6. WHT-006: (해외) 소득 구분 (조약 기준)
7. WHT-007: (해외) 제한세율 판정
8. WHT-008: 계약서 내 원천세 문구 존재 여부
9. WHT-009: Gross-up 조항 확인

* 국내 거래이면 WHT-005~007은 "해당없음"으로 PASS
* 해외 거래이면 WHT-002~004는 "해당없음"으로 PASS

각 항목의 응답 포맷:
{{
  "id": "WHT-001",
  "category": "원천징수",
  "item": "검토 항목명",
  "result": "PASS" | "FAIL" | "REVIEW_NEEDED",
  "finding": "판정 내용 설명 (2~3문장)",
  "evidence": {{
    "clause_ref": "관련 조항 번호",
    "clause_text": "관련 조항 원문 발췌 (50자 이내)",
    "page_numbers": [],
    "legal_basis": "법적 근거"
  }},
  "confidence": 0.90
}}

반드시 9개 항목 모두 포함된 JSON 배열로 응답하세요."""


def get_wht_system_prompt() -> str:
    return WHT_SYSTEM_TEMPLATE.format(withholding_rates=_load_withholding_rates())


def get_wht_user_prompt(
    classification: dict,
    relevant_clauses_text: str,
) -> str:
    return WHT_USER_TEMPLATE.format(
        transaction_type=classification.get("transaction_type", ""),
        domestic_or_foreign=classification.get("domestic_or_foreign", ""),
        counterparty_type=classification.get("counterparty_type", ""),
        counterparty_country=classification.get("counterparty_country", ""),
        income_type=classification.get("income_type", ""),
        relevant_clauses=relevant_clauses_text[:8000],
    )
