---
name: tax-review
description: "계약서를 부가세/원천세 관점에서 자동 검토하는 AI Agent. 분류 → 부가세 Agent → 원천세 Agent → Vision 검증 → 보고서 생성 파이프라인. 사용자 피드백을 Few-shot으로 활용하여 판정 품질 개선. 계약서 세무 검토, 부가세 판정, 원천세 판정, 세금계산서 발행 검토, 조세조약 적용 검토 시 사용."
---

# Tax Contract Review Agent

## Overview

계약서를 세무 관점에서 자동 검토하는 멀티 에이전트 스킬.
OCR 결과 텍스트와 분류 정보를 바탕으로, 부가세/원천세 체크리스트 항목별 판정을 수행하고 구조화된 JSON 보고서를 반환한다.
사용자 피드백 이력을 Few-shot 예시로 주입하여 판정 품질을 점진적으로 개선한다.

## Workflow

```
1. 계약서 텍스트 + 메타데이터 수신
2. 거래 분류 (Classification) — PwC GenAI Gateway
3. 유사 사례 피드백 검색 (ChromaDB)
4. 분류 결과에 따른 Agent 라우팅
5. 각 Agent가 체크리스트 항목별 판정 (피드백 Few-shot 포함)
6. Vision 검증 (선택적)
7. 결과 종합 및 보고서 생성
8. 사용자 검토 → 피드백 수집 → Knowledge DB 축적
```

## Step 1: Classification (분류)

계약서 텍스트를 분석하여 3가지 축을 동시에 판정한다.
**GenAIClient.complete_json()** 사용.

### 분류 프롬프트 구조

```
<system>
당신은 삼일PwC의 세무 전문가입니다. 계약서를 읽고 아래 3가지를 분류하세요.
반드시 JSON으로만 응답하세요.
</system>

<context>
## 계약서 정보
- 제목: {contract_title}
- 당사자: {parties}
- 주요 조항 텍스트:
{key_clauses_text}
</context>

<task>
다음 3가지를 판정하세요:

1. transaction_type: 거래 유형
   - "국내_재화_공급" | "국내_용역_제공" | "해외_재화_수출" | "해외_용역_제공"
   - "해외_재화_수입" | "해외_용역_수입" | "혼합"

2. counterparty_type: 거래 상대방 유형
   - "국내_사업자" | "국내_비사업자" | "국내_법인"
   - "외국_법인" | "외국_개인" | "국제기구"

3. income_type: 소득 유형 (원천세 관점)
   - "사업소득" | "기타소득" | "근로소득" | "사용료"
   - "배당" | "이자" | "양도소득" | "해당없음"

응답 포맷:
{
  "transaction_type": "...",
  "domestic_or_foreign": "국내" | "해외",
  "counterparty_type": "...",
  "counterparty_country": "...",
  "income_type": "...",
  "classification_reasoning": "판단 근거를 2~3문장으로"
}
</task>
```

### 라우팅 규칙

| 조건 | 부가세 Agent 모드 | 원천세 Agent 모드 |
|------|-------------------|-------------------|
| 국내 + 사업자 | 과세/면세 판정 | 사업/기타소득 구분 |
| 국내 + 비사업자 | 과세/면세 판정 | 기타소득 원천징수 |
| 해외 + 용역 제공 | 영세율 판정 | 비활성 |
| 해외 + 용역 수입 | 대리납부 판정 | 조세조약 모드 |
| 해외 + 사용료 | 영세율/과세 판정 | 조세조약 모드 |

## Step 2: 유사 사례 피드백 검색

분류 결과를 기반으로 ChromaDB에서 유사한 과거 피드백을 검색한다.

```python
async def search_relevant_feedback(
    classification: ClassificationResult,
    checklist_item_id: str,
    limit: int = 3,
) -> list[UserFeedback]:
    """유사 사례의 사용자 피드백을 검색"""
    query = f"{classification.transaction_type} {classification.counterparty_type} {checklist_item_id}"
    results = chromadb_collection.query(
        query_texts=[query],
        n_results=limit,
        where={"checklist_item_id": checklist_item_id},
    )
    return [UserFeedback.from_chromadb(r) for r in results]
```

## Step 3: VAT Agent (부가세 검토)

### 프롬프트 내장 규정: 부가세 판정 Decision Tree

```
[부가가치세 판정 흐름]

Q1. 재화인가 용역인가?
├─ 재화 → Q2
└─ 용역 → Q3

Q2. 재화 공급 장소가 국내인가?
├─ 국내 → Q4
└─ 해외 (수출) → 영세율 (부가세법 §11①1)

Q3. 용역 제공 장소가 국내인가?
├─ 국내 → Q4
└─ 해외 → 영세율 (부가세법 §11①2)
   * 단, 국내 사업장이 제공하고 국내에서 사용/소비되면 과세

Q4. 면세 대상인가?
├─ 면세 (부가세법 §12) → 면세
└─ 과세 대상 → 10% 과세

[세금계산서 발행 판정]
- 과세 사업자 간 거래 → 발행 의무
- 면세 → 계산서 (부가세법 §32)
- 영세율 → 영세율 세금계산서
```

### 부가세 Agent 프롬프트 (피드백 주입 포함)

```
<system>
당신은 삼일PwC의 부가가치세 전문가입니다.
아래 판정 기준에 따라 각 체크리스트 항목을 검토하세요.

## 판정 기준
{vat_decision_tree}

## 판정 원칙
- 계약서에 명시된 사실에 기반하여 판단
- 명시되지 않은 사항은 REVIEW_NEEDED로 표시
- confidence 0.7 미만이면 자동 REVIEW_NEEDED
- 각 항목에 대해 반드시 법적 근거(조문 번호)를 명시
</system>

<context>
## 분류 결과
{classification_result}

## 관련 계약 조항
{relevant_clauses_with_page_numbers}
</context>

<feedback>
## 유사 사례 검토자 피드백 (참고)
{feedback_examples}
위 피드백은 과거 유사 계약서에서 검토자가 AI 판정을 수정한 사례입니다.
유사한 상황이라면 검토자의 판단을 참고하세요.
</feedback>

<task>
아래 6개 항목을 검토하고 JSON 배열로 응답하세요:

1. VAT-001: 과세/면세/영세 판정
2. VAT-002: 세금계산서 발행 대상 여부
3. VAT-003: 세금계산서 발행 금액 기준 (총액/수수료)
4. VAT-004: 세금계산서 발행 시기
5. VAT-005: 계약서 내 부가세 관련 문구 유무
6. VAT-006: 해외 용역의 영세율 적용 여부

각 항목의 응답 포맷:
{
  "id": "VAT-001",
  "category": "부가가치세",
  "item": "과세/면세/영세 판정",
  "result": "PASS" | "FAIL" | "REVIEW_NEEDED",
  "finding": "판정 내용 설명",
  "evidence": {
    "clause_ref": "관련 조항 번호",
    "clause_text": "관련 조항 원문 발췌",
    "page_numbers": [12, 13],
    "legal_basis": "부가가치세법 제X조 제Y항"
  },
  "confidence": 0.92,
  "vision_needed": false
}
</task>
```

## Step 4: Withholding Tax Agent (원천세 검토)

### 프롬프트 내장 규정: 원천징수 판정표

```
[국내 원천징수 세율표]
| 소득 유형 | 원천징수 세율 | 근거 |
|-----------|---------------|------|
| 사업소득 (일반) | 3% + 지방세 0.3% = 3.3% | 소득세법 §129①5 |
| 기타소득 (일반) | 20% + 지방세 2% = 22% | 소득세법 §129①6 |
| 기타소득 (필요경비 60%) | 8% + 지방세 0.8% = 8.8% | 소득세법 §129①6 |
| 이자소득 | 14% + 지방세 1.4% = 15.4% | 소득세법 §129①1 |
| 배당소득 | 14% + 지방세 1.4% = 15.4% | 소득세법 §129①1 |

[해외 원천징수 — 조세조약 적용]
- 조세조약 미체결국: 국내세법 세율 적용
- 조세조약 체결국: 조약 제한세율과 국내세법 중 낮은 세율
```

### 원천세 Agent 체크리스트 (9개 항목)

프롬프트 구조는 VAT Agent와 동일하며, 9개 항목(WHT-001~009)을 검토한다.
국내/해외 구분에 따라 해당되지 않는 항목은 "해당없음"으로 PASS 처리.

## Step 5: Vision Verification (선택적)

Agent 판정 후, confidence < 0.85 또는 REVIEW_NEEDED 항목의 근거 페이지를 Vision으로 재검증.

```python
def should_verify_with_vision(item: ChecklistItem) -> bool:
    return (
        item.confidence < 0.85
        or item.result == "REVIEW_NEEDED"
        or item.evidence.has_table
        or "금액" in item.item
        or "세율" in item.item
    )
```

## Step 6: Report Generation + 사용자 검토

1. 모든 Agent 결과를 종합하여 ReviewReport 생성
2. 사용자에게 체크리스트 뷰 제공
3. 사용자가 각 항목을 확인 (동의/수정/보류)
4. 수정 시 사유 메모 기록
5. 피드백이 feedback_items 테이블 + ChromaDB에 저장
6. 다음 유사 계약서 검토 시 Few-shot으로 활용

## Error Handling

- LLM 호출: GenAIClient의 3회 자동 재시도 활용
- JSON 파싱 실패: complete_json()의 내장 재시도 (3회)
- Vision API 실패: vision_verified=false, OCR 기반 결과 유지
- 분류 실패: 전체 REVIEW_NEEDED, 사람 검토 요청
