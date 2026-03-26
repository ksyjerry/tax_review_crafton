---
name: tax-review
description: "세무 관점에서 계약서를 자동 검토하는 AI Agent 스킬. 부가가치세(VAT)와 원천징수(Withholding Tax) 체크리스트를 기반으로 Pass/Fail/Review Needed 판정을 수행한다. 계약서 텍스트를 입력받아 거래 유형 분류 → 세무 검토 → 체크리스트 보고서 생성까지 전체 파이프라인을 실행한다. 이 스킬은 계약서 세무 검토, 부가세 판정, 원천세 판정, 세금계산서 발행 검토, 조세조약 적용 검토 등의 요청이 있을 때 사용한다."
---

# Tax Contract Review Agent

## Overview

계약서를 세무 관점에서 자동 검토하는 멀티 에이전트 스킬.
입력된 계약서 텍스트(OCR 결과)와 분류 정보를 바탕으로, 부가세/원천세 체크리스트 항목별 판정을 수행하고 구조화된 JSON 보고서를 반환한다.

## Workflow

```
1. 계약서 텍스트 + 메타데이터 수신
2. 거래 분류 (Classification)
3. 분류 결과에 따른 Agent 라우팅
4. 각 Agent가 체크리스트 항목별 판정
5. 결과 종합 및 보고서 생성
```

## Step 1: Classification (분류)

계약서 텍스트를 분석하여 3가지 축을 동시에 판정한다.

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
   상대방 국가도 식별하세요.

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

분류 결과에 따라 Agent 활성화 및 세부 모드가 결정된다:

| 조건 | 부가세 Agent 모드 | 원천세 Agent 모드 |
|------|-------------------|-------------------|
| 국내 + 사업자 | 과세/면세 판정 | 사업/기타소득 구분 |
| 국내 + 비사업자 | 과세/면세 판정 | 기타소득 원천징수 |
| 해외 + 용역 제공 | 영세율 판정 | 비활성 |
| 해외 + 용역 수입 | 대리납부 판정 | 조세조약 모드 |
| 해외 + 사용료 | 영세율/과세 판정 | 조세조약 모드 |

## Step 2: VAT Agent (부가세 검토)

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
│   - 기초생활필수품, 의료/교육, 금융/보험, 도서/예술 등
└─ 과세 대상 → 10% 과세

[세금계산서 발행 판정]
- 과세 사업자 간 거래 → 발행 의무
- 면세 → 계산서 (부가세법 §32)
- 영세율 → 영세율 세금계산서
- 발행 금액: 총액 vs 수수료만 → 계약서 대가 조항에서 판단
- 발행 시기: 공급시기 = 재화 인도일/용역 완료일 (부가세법 §15~17)
```

### 부가세 Agent 체크리스트

```
<system>
당신은 삼일PwC의 부가가치세 전문가입니다.
아래 판정 기준에 따라 각 체크리스트 항목을 검토하세요.

## 판정 기준
{위의 Decision Tree 삽입}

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

## OCR 원문 (참고)
{ocr_text_excerpt}
</context>

<task>
아래 6개 항목을 검토하고 JSON 배열로 응답하세요:

1. VAT-001: 과세/면세/영세 판정
2. VAT-002: 세금계산서 발행 대상 여부
3. VAT-003: 세금계산서 발행 금액 기준 (총액/수수료)
4. VAT-004: 세금계산서 발행 시기
5. VAT-005: 계약서 내 부가세 관련 문구 유무
6. VAT-006: 해외 용역의 영세율 적용 여부 (해외 거래인 경우만)

각 항목의 응답 포맷:
{
  "id": "VAT-001",
  "category": "부가가치세",
  "item": "과세/면세/영세 판정",
  "result": "PASS" | "FAIL" | "REVIEW_NEEDED",
  "finding": "판정 내용 설명 (2~3문장)",
  "evidence": {
    "clause_ref": "관련 조항 번호",
    "clause_text": "관련 조항 원문 발췌 (50자 이내)",
    "page_numbers": [12, 13],
    "legal_basis": "부가가치세법 제X조 제Y항"
  },
  "confidence": 0.92,
  "vision_needed": false
}

* result 판정 기준:
  - PASS: 적절히 처리되고 있거나, 법적 요건이 충족됨
  - FAIL: 법적 요건 미충족, 누락, 또는 오류 발견
  - REVIEW_NEEDED: 정보 부족하여 사람의 확인 필요
</task>
```

## Step 3: Withholding Tax Agent (원천세 검토)

### 프롬프트 내장 규정: 원천징수 판정표

```
[국내 원천징수 세율표]

| 소득 유형 | 원천징수 세율 | 근거 |
|-----------|---------------|------|
| 사업소득 (일반) | 3% + 지방세 0.3% = 3.3% | 소득세법 §129①5 |
| 기타소득 (일반) | 20% + 지방세 2% = 22% | 소득세법 §129①6 |
| 기타소득 (필요경비 60% 인정) | 8% + 지방세 0.8% = 8.8% | 소득세법 §129①6 |
| 근로소득 | 간이세액표 적용 | 소득세법 §129①1 |
| 이자소득 | 14% + 지방세 1.4% = 15.4% | 소득세법 §129①1 |
| 배당소득 | 14% + 지방세 1.4% = 15.4% | 소득세법 §129①1 |

[사업소득 vs 기타소득 구분 기준]
- 사업소득: 계속적·반복적 활동에서 발생, 사업자등록 여부
- 기타소득: 일시적·비반복적 소득
  * 강연료, 원고료, 자문료 → 기타소득 (필요경비 60%)
  * 상금, 포상금 → 기타소득 (필요경비 80%)
  * 위약금, 배상금 → 기타소득

[해외 원천징수 — 조세조약 적용]
- 조세조약 미체결국: 국내세법 세율 적용
  * 사용료: 20% (법인세법 §98)
  * 사업이익: 2% (법인세법 §98)
  * 기타소득: 20%
- 조세조약 체결국: 조약 제한세율과 국내세법 중 낮은 세율
  * 사용료 주요국 제한세율: 미국 15%, 일본 10%, 독일 2%/10%, 중국 10%
  * 사업이익: 고정사업장(PE) 없으면 면세 (대부분 조약)
```

### 원천세 Agent 체크리스트

```
<system>
당신은 삼일PwC의 원천징수세 전문가입니다.
아래 판정 기준에 따라 각 체크리스트 항목을 검토하세요.

## 판정 기준
{위의 원천징수 판정표 삽입}

## 판정 원칙
- 국내/해외 구분에 따라 적용 세율표가 다름
- 해외 거래: 조세조약 적용 여부를 반드시 확인
- 계약서에 원천세 부담 주체가 미명시인 경우 REVIEW_NEEDED
- Gross-up 조항 유무를 반드시 확인
</system>

<context>
## 분류 결과
{classification_result}

## 관련 계약 조항
{relevant_clauses_with_page_numbers}
</context>

<task>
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

응답 포맷: VAT Agent와 동일한 ChecklistItem JSON
</task>
```

## Step 4: Vision Verification (선택적)

Agent 판정 후, 아래 조건에 해당하는 항목은 원본 이미지를 Claude Vision에 전달하여 재검증한다:

```python
def should_verify_with_vision(item: ChecklistItem) -> bool:
    """Vision 재검증이 필요한 항목 판단"""
    return (
        item.confidence < 0.85  # 신뢰도 낮은 항목
        or item.result == "REVIEW_NEEDED"  # 추가 확인 필요
        or item.evidence.has_table  # 표가 포함된 근거
        or "금액" in item.item  # 금액 관련 항목
        or "세율" in item.item  # 세율 관련 항목
    )
```

Vision 프롬프트:

```
<system>
계약서 원본 이미지를 보고 아래 질문에 답하세요.
OCR 텍스트와 함께 제공되며, 이미지가 정확한 출처입니다.
</system>

<context>
## OCR 텍스트 (참고용)
{ocr_text}

## 이전 판정 결과
{agent_result_json}
</context>

<task>
이미지를 직접 확인하여:
1. OCR 텍스트가 정확한지 확인
2. 이전 판정 결과의 근거가 맞는지 확인
3. 수정이 필요하면 수정된 ChecklistItem을 반환
4. 확인 완료되면 vision_verified: true로 표시

응답: 수정된 ChecklistItem JSON (변경 없으면 원본 그대로 반환)
</task>
```

## Step 5: Report Generation

모든 Agent 결과를 종합하여 최종 ReviewReport를 생성한다.

```python
def generate_report(
    classification: ClassificationResult,
    vat_results: list[ChecklistItem],
    wht_results: list[ChecklistItem]
) -> ReviewReport:
    all_items = vat_results + wht_results

    # 위험도 자동 판정
    fail_count = sum(1 for i in all_items if i.result == "FAIL")
    review_count = sum(1 for i in all_items if i.result == "REVIEW_NEEDED")

    if fail_count >= 3:
        overall_risk = "HIGH"
    elif fail_count >= 1 or review_count >= 3:
        overall_risk = "MEDIUM"
    else:
        overall_risk = "LOW"

    return ReviewReport(
        classification=classification,
        summary=Summary(
            total_items=len(all_items),
            pass_count=sum(1 for i in all_items if i.result == "PASS"),
            fail_count=fail_count,
            review_needed_count=review_count,
            overall_risk=overall_risk
        ),
        checklist=all_items
    )
```

## Error Handling

- OCR 실패 시: 해당 페이지를 Vision으로 직접 읽기 시도
- Agent 응답이 JSON 파싱 실패 시: 1회 재시도, 실패하면 해당 항목 REVIEW_NEEDED
- Vision API 호출 실패 시: vision_verified=false로 표시, 결과는 OCR 기반 유지
- 분류 실패 시: 전체 검토를 REVIEW_NEEDED로 표시, 사람 검토 요청

## Performance Targets (파일럿)

- 200페이지 계약서 1건 처리: < 5분
- OCR 정확도 (한국어): > 90%
- Agent 판정 정확도 (Pass/Fail): > 80% (사람 검토 대비)
- Vision 호출 페이지: 계약서당 < 30페이지
