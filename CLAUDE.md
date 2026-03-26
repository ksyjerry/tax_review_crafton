# Tax Contract Review Platform — 삼일 Tax AI

## Project Overview

삼일PwC Tax Function을 위한 계약서 세무 검토 자동화 플랫폼.
이미지 기반 계약서 PDF를 OCR + Vision 하이브리드로 읽고, 부가세/원천세 관점에서 체크리스트 기반 검토 보고서를 자동 생성한다.

**핵심 사용자 플로우:**
1. 사용자가 계약서 PDF 파일(들)을 업로드
2. AI Agent가 OCR → 분류 → 부가세/원천세 검토 자동 수행
3. 체크리스트 기반 검토 보고서를 대시보드에서 확인
4. 사용자가 각 항목을 점검하고 메모/사유를 기록
5. 사용자 피드백이 Knowledge DB에 축적되어 판정 품질 개선

---

## End Image (완성 화면)

### 화면 1: 대시보드 (메인)
```
┌──────────────────────────────────────────────────────────────────────┐
│ [PwC Logo] 삼일 Tax AI                              [사용자] [설정] │
├─────────┬────────────────────────────────────────────────────────────┤
│         │                                                            │
│ 📋 대시보드│  계약서 세무 검토                                        │
│         │  ─────────────────────────────────────────────             │
│ 📤 업로드 │                                                          │
│         │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐         │
│ 📊 검토결과│  │  12건   │ │   8건   │ │   2건   │ │   2건   │         │
│         │  │  전체    │ │  Pass   │ │  Fail   │ │ Review  │         │
│ 📚 지식관리│  └─────────┘ └─────────┘ └─────────┘ └─────────┘         │
│         │                                                            │
│ ⚙️ 설정  │  최근 검토 계약서                                          │
│         │  ┌──────────────────────────────────────────────────┐      │
│         │  │ 계약서명        │ 유형   │ 상태    │ 위험도 │ 날짜  │      │
│         │  ├──────────────────────────────────────────────────┤      │
│         │  │ A사 용역계약    │ 국내   │ ✅ 완료 │ 🟢 LOW │ 03/25│      │
│         │  │ B사 라이선스    │ 해외   │ ✅ 완료 │ 🔴 HIGH│ 03/24│      │
│         │  │ C사 컨설팅계약  │ 국내   │ ⏳ 진행 │  -     │ 03/26│      │
│         │  └──────────────────────────────────────────────────┘      │
└─────────┴────────────────────────────────────────────────────────────┘
```

### 화면 2: 계약서 업로드
```
┌──────────────────────────────────────────────────────────────────────┐
│ [PwC Logo] 삼일 Tax AI                                              │
├─────────┬────────────────────────────────────────────────────────────┤
│         │                                                            │
│ 사이드바  │  계약서 업로드                                            │
│         │  ─────────────────────────────────────────────             │
│         │                                                            │
│         │  ┌────────────────────────────────────────────┐            │
│         │  │                                            │            │
│         │  │    📄 PDF 파일을 드래그하거나 클릭하세요      │            │
│         │  │       (복수 파일 업로드 가능)                │            │
│         │  │                                            │            │
│         │  └────────────────────────────────────────────┘            │
│         │                                                            │
│         │  업로드된 파일:                                             │
│         │  ┌────────────────────────────────────────────┐            │
│         │  │ 📄 A사_용역계약서.pdf       45페이지  2.3MB │            │
│         │  │ 📄 B사_라이선스계약.pdf    120페이지  5.1MB  │            │
│         │  └────────────────────────────────────────────┘            │
│         │                                                            │
│         │  [ 🚀 세무 검토 시작 ]                                     │
│         │                                                            │
│         │  진행 상태:                                                │
│         │  ──────────────────────────── 65%                          │
│         │  ✅ PDF 변환 → ✅ OCR → ⏳ 분류 → ⬜ 부가세 → ⬜ 원천세    │
│         │                                                            │
└─────────┴────────────────────────────────────────────────────────────┘
```

### 화면 3: 검토 결과 (체크리스트 뷰) + 사용자 메모
```
┌──────────────────────────────────────────────────────────────────────┐
│ [PwC Logo] 삼일 Tax AI                                              │
├─────────┬────────────────────────────────────────────────────────────┤
│         │                                                            │
│ 사이드바  │  A사 용역계약서 — 세무 검토 결과                          │
│         │  ─────────────────────────────────────────────             │
│         │                                                            │
│         │  분류 결과                                                  │
│         │  ┌────────────────────────────────────────────┐            │
│         │  │ 거래유형: 국내 용역 제공                     │            │
│         │  │ 상대방:   국내 사업자 (A주식회사)            │            │
│         │  │ 소득유형: 사업소득                           │            │
│         │  └────────────────────────────────────────────┘            │
│         │                                                            │
│         │  종합: 전체 15 │ ✅ Pass 11 │ ❌ Fail 2 │ ⚠️ Review 2     │
│         │  위험도: 🟡 MEDIUM                                         │
│         │                                                            │
│         │  ┌─ 부가가치세 ──────────────────────────────────────┐     │
│         │  │ ID      │ 항목    │ 결과 │ 신뢰도│ 사용자확인│ 메모│     │
│         │  ├─────────────────────────────────────────────────┤      │
│         │  │ VAT-001 │ 과세판정│ ✅   │ 0.95 │ ✅ 확인  │ 📝 │      │
│         │  │ VAT-002 │ 세금계산│ ❌   │ 0.88 │ ⬜ 미확인│    │      │
│         │  │ VAT-003 │ 발행금액│ ⚠️   │ 0.62 │ ⬜ 미확인│    │      │
│         │  └─────────────────────────────────────────────────┘      │
│         │                                                            │
│         │  ┌─ 원천징수 ──────────────────────────────────────┐      │
│         │  │ (동일 구조)                                      │      │
│         │  └─────────────────────────────────────────────────┘      │
│         │                                                            │
│         │  사용자 확인 진행: 3/15 완료                                │
│         │  [ 📥 Excel 다운로드 ]  [ 📥 PDF 보고서 ]  [ ✅ 확정 제출 ]│
│         │                                                            │
└─────────┴────────────────────────────────────────────────────────────┘
```

### 화면 4: 항목 상세 + 메모 입력 (체크리스트 항목 클릭 시)
```
┌──────────────────────────────────────────────────────────────────────┐
│  VAT-002: 세금계산서 발행 대상 여부                    결과: ❌ FAIL  │
├───────────────────────────────┬──────────────────────────────────────┤
│                               │                                      │
│  AI 판정 내용                  │  근거 조항 원문                      │
│  ──────────                   │  ──────────                          │
│  본 계약은 국내 사업자 간      │  제5조 (대가 및 지급)                │
│  과세 용역 거래로, 세금계산서   │  ────────────────                    │
│  발행 의무가 있으나 계약서에    │  ① 본 계약에 따른 용역              │
│  세금계산서 발행에 관한 조항이  │     대가는 금 100,000,000원         │
│  누락되어 있습니다.            │     (부가가치세 별도)으로 한다.      │
│                               │                                      │
│  법적 근거                     │  [페이지 12 원본 이미지]             │
│  ──────                       │  ┌────────────────────────────┐      │
│  부가가치세법 제32조 제1항     │  │   (계약서 원본 이미지)      │      │
│  신뢰도: 0.88 │ Vision: ✅     │  └────────────────────────────┘      │
│                               │                                      │
├───────────────────────────────┴──────────────────────────────────────┤
│  사용자 검토                                                         │
│  ────────                                                            │
│  판정 동의 여부: (●) 동의  ( ) 수정  ( ) 보류                        │
│                                                                      │
│  [수정 시] 올바른 결과: [PASS ▼]                                     │
│  사유/메모:                                                          │
│  ┌──────────────────────────────────────────────────────────────┐    │
│  │ 제7조에 세금계산서 발행 시기 및 방법이 별도 명시되어 있음.     │    │
│  │ AI가 제7조를 누락한 것으로 보임. PASS로 수정.                 │    │
│  └──────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  유사 사례 참고 (Knowledge DB):                                      │
│  ┌──────────────────────────────────────────────────────────────┐    │
│  │ • [2024-11] D사 용역계약 — 세금계산서 조항 별도 약정서 형태   │    │
│  │ • [2024-09] E사 컨설팅 — 제3조에 세금계산서 조항 포함         │    │
│  └──────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  [ 💾 저장 ]  [ 취소 ]                                               │
└──────────────────────────────────────────────────────────────────────┘
```

### 화면 5: 지식 관리 (Knowledge DB)
```
┌──────────────────────────────────────────────────────────────────────┐
│ [PwC Logo] 삼일 Tax AI                                              │
├─────────┬────────────────────────────────────────────────────────────┤
│         │                                                            │
│ 사이드바  │  지식 관리                                                │
│         │  ─────────────────────────────────────────────             │
│         │                                                            │
│         │  ┌─ 탭 ──────────────────────────────────────────┐        │
│         │  │ [규정/법령]  [판례/사례]  [사용자 피드백]  [통계] │        │
│         │  └───────────────────────────────────────────────┘        │
│         │                                                            │
│         │  규정/법령 관리                                             │
│         │  ┌──────────────────────────────────────────────────┐     │
│         │  │ 제목               │ 유형    │ 상태   │ 등록일    │     │
│         │  ├──────────────────────────────────────────────────┤     │
│         │  │ 부가세법 §11~14    │ 법령    │ ✅ 활성│ 2024-01  │     │
│         │  │ 원천징수 세율표     │ 세율표  │ ✅ 활성│ 2024-01  │     │
│         │  │ 한-미 조세조약 요약 │ 조약    │ ✅ 활성│ 2024-03  │     │
│         │  │ 2024 세법개정안     │ 개정    │ 🔄 검토│ 2024-12  │     │
│         │  └──────────────────────────────────────────────────┘     │
│         │                                                            │
│         │  [ + 규정 추가 ]  [ 📄 파일 업로드 ]  [ ✏️ 직접 입력 ]     │
│         │                                                            │
│         │  사용자 피드백 (재학습 대상)                                │
│         │  ┌──────────────────────────────────────────────────┐     │
│         │  │ 계약서      │ 항목    │ AI판정│ 수정결과│ 사유    │     │
│         │  ├──────────────────────────────────────────────────┤     │
│         │  │ A사 용역    │ VAT-002│ FAIL │ → PASS │ 제7조..  │     │
│         │  │ B사 라이선스│ WHT-005│ PASS │ → FAIL │ 조약변.. │     │
│         │  └──────────────────────────────────────────────────┘     │
│         │  학습 상태: 45건 피드백 반영됨 │ 최근 동기화: 2026-03-25  │
│         │                                                            │
└─────────┴────────────────────────────────────────────────────────────┘
```

---

## Architecture

```
[계약서 PDF (이미지)]
    ↓
[Ingestion Layer]
    ├─ Surya OCR (오픈소스, 한국어 지원)
    ├─ 구조화 파서 (조항/별첨 분리, 메타데이터 추출)
    └─ 페이지 이미지 보존 (Vision 참조용)
    ↓
[Classification Layer] — PwC GenAI Gateway
    ├─ 거래 유형 분류 (국내/해외, 재화/용역)
    ├─ 당사자 분류 (사업자/비사업자/외국법인)
    └─ 소득 유형 분류 (사업/기타/사용료/배당)
    ↓
[Tax Review Agents] — PwC GenAI Gateway
    ├─ 부가세 Agent (과세/면세/영세, 세금계산서)
    ├─ 원천세 Agent (국내: 세율/업종코드, 해외: 조세조약)
    └─ Knowledge Context 주입 (규정 + 유사 사례 + 사용자 피드백)
    ↓
[Tax Knowledge Layer] — 하이브리드 + 피드백 루프
    ├─ 프롬프트 내장 규정 (판정 Decision Tree, 세율표)
    ├─ RAG (세법 조항 벡터 검색) — ChromaDB
    ├─ 사용자 등록 규정/사례 (Knowledge DB)
    └─ 사용자 피드백 (수정 이력 → Few-shot 예시로 활용)
    ↓
[Output Layer]
    ├─ 체크리스트 JSON (Pass/Fail/Review Needed + 근거)
    ├─ 검토 보고서 UI (Next.js 대시보드)
    ├─ 사용자 확인/메모 → Knowledge DB 축적
    └─ Excel/PDF 다운로드
```

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | Next.js 14 (App Router, TypeScript, Tailwind CSS 4, shadcn/ui) |
| Backend | FastAPI (Python 3.11+) |
| OCR | Surya (오픈소스, 한국어/영어 지원) |
| LLM (분류/판정) | **PwC GenAI Gateway** → `bedrock.anthropic.claude-sonnet-4-6` |
| LLM Client | GenAIClient (httpx 비동기, Responses API + Chat Completions 호환) |
| Vector DB | ChromaDB (파일럿 단계, 로컬) |
| Database | PostgreSQL 16 |
| Queue | Celery + Redis (배치 처리) |
| Storage | 로컬 파일시스템 (파일럿), Azure Blob (프로덕션) |

### LLM 연동: PwC GenAI Gateway

직접 Anthropic API가 아닌, PwC 내부 GenAI Gateway를 경유하여 LLM을 호출한다.

| 항목 | 값 |
|------|-----|
| Base URL | `https://genai-sharedservice-americas.pwcinternal.com` |
| API Path | `/v1/responses` |
| Auth | `Authorization: Bearer {PwC_LLM_API_KEY}` |
| 모델 | `bedrock.anthropic.claude-sonnet-4-6` |
| 응답 형식 | Responses API (`output[0].content[0].text`) + Chat Completions 호환 |

상세 사용법: `docs/pwc_llm_api.md` 참조

---

## Feedback Loop (사용자 피드백 재학습)

### 피드백 수집 → 축적 → 재활용 흐름

```
[AI 판정 결과]
    ↓
[사용자 검토]
    ├─ 동의 → 확인 표시 (confidence 강화 데이터)
    ├─ 수정 → 올바른 결과 + 사유 메모 기록
    └─ 보류 → 추후 검토 대기
    ↓
[피드백 DB 저장]
    ├─ feedback_items 테이블
    │   ├─ 원래 AI 판정 (result, finding, evidence)
    │   ├─ 사용자 수정 결과 (corrected_result, corrected_finding)
    │   ├─ 사유 메모 (user_note)
    │   ├─ 계약서 유형/분류 메타데이터
    │   └─ 작성자, 작성일
    └─ ChromaDB 벡터 저장 (사유 메모 임베딩)
    ↓
[재활용: 다음 검토 시]
    ├─ 유사 계약서 검토 시, 관련 피드백을 Few-shot 예시로 Agent 프롬프트에 주입
    ├─ "과거 유사 사례에서 검토자가 이렇게 수정했습니다" 형태로 제공
    └─ 판정 정확도 점진적 향상
```

### 피드백 활용 방식

```python
# Agent 프롬프트에 피드백을 Few-shot 예시로 삽입
def build_agent_prompt(classification, clauses, relevant_feedback):
    feedback_section = ""
    if relevant_feedback:
        feedback_section = "\n## 유사 사례 피드백 (과거 검토자 의견)\n"
        for fb in relevant_feedback[:3]:  # 최대 3건
            feedback_section += f"""
### 사례: {fb.contract_type} ({fb.created_at})
- AI 판정: {fb.original_result} → 검토자 수정: {fb.corrected_result}
- 검토자 사유: {fb.user_note}
- 관련 조항: {fb.clause_ref}
"""
    return f"""
<system>{system_rules}</system>
<context>
{classification}
{clauses}
{feedback_section}
</context>
<task>{checklist_task}</task>
"""
```

---

## Knowledge Management (지식 관리)

### 지식 소스 유형

| 유형 | 설명 | 저장 위치 | 활용 방식 |
|------|------|-----------|-----------|
| 내장 규정 | Decision Tree, 세율표 | `prompts/knowledge/*.md` | 프롬프트에 직접 삽입 |
| 사용자 등록 규정 | 세법 조항, 예규, 판례 | PostgreSQL + ChromaDB | RAG 벡터 검색 |
| 사용자 등록 사례 | 과거 유사 계약 검토 결과 | PostgreSQL + ChromaDB | RAG + Few-shot |
| 사용자 피드백 | AI 판정 수정 이력 + 메모 | PostgreSQL + ChromaDB | Few-shot 예시 주입 |

### 지식 관리 UI 기능

1. **규정/법령 관리**
   - 파일 업로드 (PDF, DOCX, TXT) → 텍스트 추출 → ChromaDB 저장
   - 직접 입력 (제목 + 본문 + 카테고리 태그)
   - 활성/비활성 토글 (개정 전 규정 비활성화)

2. **판례/사례 관리**
   - 과거 검토 완료된 계약서의 결과를 사례로 등록
   - 유형별 태그 (국내/해외, 부가세/원천세, 거래유형)

3. **사용자 피드백 뷰**
   - 전체 피드백 목록 (필터: 계약서, 항목, AI→수정)
   - 피드백 통계 (AI 정확도 추이, 자주 수정되는 항목)
   - 학습 반영 상태 (ChromaDB 동기화 여부)

---

## UI/UX Design System

PwC Cowork 프로젝트의 디자인 시스템을 기반으로 한다.

### 브랜딩

| 항목 | 값 |
|------|-----|
| 앱 이름 | **삼일 Tax AI** |
| 앱 부제 | 계약서 세무 검토 자동화 |
| 로고 | `public/_PwC_logo_2025.png` |
| Favicon | `public/favicon.ico` |

### 컬러 팔레트 (OKLCH)

PwC Cowork과 동일한 디자인 토큰 사용:

```css
:root {
  --primary: oklch(0.58 0.2 35);          /* PwC Orange #E8530E */
  --primary-foreground: oklch(1 0 0);
  --background: oklch(0.985 0 0);
  --foreground: oklch(0.145 0 0);
  --muted: oklch(0.97 0 0);
  --muted-foreground: oklch(0.556 0 0);
  --border: oklch(0.922 0 0);
  --destructive: oklch(0.577 0.245 27.325);  /* Red — FAIL */
  --ring: oklch(0.58 0.2 35);
}
```

**체크리스트 결과 컬러:**
| 상태 | 색상 | 용도 |
|------|------|------|
| PASS | `#16a34a` (green-600) | 통과 항목 |
| FAIL | `#dc2626` (red-600) | 실패 항목 |
| REVIEW_NEEDED | `#f59e0b` (amber-500) | 추가 확인 필요 |
| 위험도 LOW | `#16a34a` (green-600) | 전체 위험도 |
| 위험도 MEDIUM | `#f59e0b` (amber-500) | 전체 위험도 |
| 위험도 HIGH | `#dc2626` (red-600) | 전체 위험도 |

### 타이포그래피

| 항목 | 값 |
|------|-----|
| 기본 폰트 | Geist (Vercel) |
| 모노 폰트 | Geist Mono |

### 컴포넌트 라이브러리

- **shadcn/ui** (New York 스타일) — PwC Cowork과 동일
- **Lucide React** 아이콘
- **Recharts** 차트 (위험도 분포, 피드백 통계)
- **Sonner** 토스트 알림

### 레이아웃 패턴

1. **사이드바 네비게이션** — PwC Cowork의 `AppSidebar` 패턴 차용
   - 접기/펼치기 (260px ↔ 68px)
   - AnimatedOrb + "삼일 Tax AI" 브랜딩
   - 메뉴: 대시보드, 업로드, 검토결과, 지식관리, 설정
   - 활성 상태: `#E8530E` (PwC Orange)

2. **파일 업로드** — fs_recon의 `FileUploadZone` 패턴 차용
   - 드래그앤드롭 + 클릭 업로드
   - 파일 목록 (이름, 페이지 수, 크기)
   - 멀티 스텝 진행바 (PDF변환 → OCR → 분류 → 부가세 → 원천세)

3. **체크리스트 테이블** — 카드 기반 그룹핑 + 사용자 확인 컬럼
   - 부가세 / 원천세 섹션 분리
   - 각 항목: ID, 항목명, 결과 뱃지, 신뢰도, **사용자확인**, **메모**
   - 항목 클릭 → 슬라이드 패널로 상세 뷰 + 메모 입력

4. **조항 뷰어** — 좌우 분할 레이아웃
   - 좌: AI 판정 내용 + 법적 근거 + 사용자 메모 입력
   - 우: 조항 원문 텍스트 + 원본 이미지 + 유사 사례 피드백

### 애니메이션

PwC Cowork의 애니메이션 패턴 활용:
- `slide-up-bounce` — 카드/메시지 등장
- `blur-reveal` — 스트리밍 텍스트 표시
- `gradient-text-animated` — AI 처리 중 텍스트
- AnimatedOrb — 사이드바 브랜드 아이콘 + 로딩 인디케이터

---

## Directory Structure

```
tax-contract-reviewer/
├── CLAUDE.md                              # 이 파일
├── .claude/
│   └── skills/
│       ├── tax-review/
│       │   └── SKILL.md                   # Tax Review Agent 워크플로우
│       ├── ocr-vision/
│       │   └── SKILL.md                   # OCR + Vision 하이브리드 파이프라인
│       └── pwc-llm/
│           └── SKILL.md                   # PwC GenAI Gateway 클라이언트 사용법
│
├── frontend/                              # Next.js 14 (PwC Cowork 디자인 기반)
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.mjs
│   ├── components.json                    # shadcn/ui 설정
│   ├── app/
│   │   ├── layout.tsx                     # 루트 레이아웃 (Geist 폰트, PwC 메타)
│   │   ├── page.tsx                       # → /dashboard 리다이렉트
│   │   ├── globals.css                    # PwC 디자인 토큰 + 애니메이션
│   │   ├── dashboard/
│   │   │   ├── layout.tsx                 # 사이드바 레이아웃
│   │   │   └── page.tsx                   # 대시보드 (통계 카드, 계약서 목록)
│   │   ├── upload/
│   │   │   └── page.tsx                   # 계약서 업로드 (드래그앤드롭)
│   │   ├── review/
│   │   │   ├── page.tsx                   # 검토 결과 목록
│   │   │   └── [contractId]/
│   │   │       └── page.tsx               # 개별 검토 결과 (체크리스트 + 메모)
│   │   ├── knowledge/
│   │   │   ├── page.tsx                   # 지식 관리 메인 (탭: 규정/사례/피드백/통계)
│   │   │   ├── regulations/
│   │   │   │   └── page.tsx               # 규정/법령 관리
│   │   │   ├── cases/
│   │   │   │   └── page.tsx               # 판례/사례 관리
│   │   │   └── feedback/
│   │   │       └── page.tsx               # 사용자 피드백 목록 + 통계
│   │   ├── settings/
│   │   │   └── page.tsx                   # 설정 (검토 항목 커스터마이즈, 모델 설정)
│   │   └── api/
│   │       ├── contracts/
│   │       │   └── route.ts               # 계약서 CRUD proxy
│   │       ├── review/
│   │       │   └── route.ts               # 검토 결과 proxy
│   │       ├── knowledge/
│   │       │   └── route.ts               # 지식 관리 proxy
│   │       └── feedback/
│   │           └── route.ts               # 피드백 CRUD proxy
│   ├── components/
│   │   ├── app-sidebar.tsx                # 사이드바 (PwC Cowork 패턴)
│   │   ├── animated-orb.tsx               # 브랜드 애니메이션 아이콘
│   │   ├── contract-uploader.tsx          # 파일 업로드 (드래그앤드롭)
│   │   ├── progress-tracker.tsx           # 멀티스텝 진행바
│   │   ├── checklist-table.tsx            # 체크리스트 결과 테이블
│   │   ├── checklist-detail-panel.tsx     # 항목 상세 + 메모 입력 슬라이드 패널
│   │   ├── review-status-badge.tsx        # Pass/Fail/Review 뱃지
│   │   ├── risk-level-badge.tsx           # LOW/MEDIUM/HIGH 뱃지
│   │   ├── user-confirm-checkbox.tsx      # 사용자 확인 체크박스
│   │   ├── feedback-form.tsx              # 피드백 (동의/수정/보류) + 메모 폼
│   │   ├── clause-viewer.tsx              # 조항 원문 + 이미지 뷰어
│   │   ├── classification-card.tsx        # 분류 결과 카드
│   │   ├── summary-cards.tsx              # 통계 요약 카드들
│   │   ├── contract-list.tsx              # 계약서 목록 테이블
│   │   ├── knowledge-upload.tsx           # 규정/사례 업로드 폼
│   │   ├── feedback-stats-chart.tsx       # 피드백 통계 차트
│   │   ├── similar-feedback-list.tsx      # 유사 사례 피드백 목록
│   │   └── ui/                            # shadcn/ui 컴포넌트 (60+)
│   ├── hooks/
│   │   ├── use-review.ts                  # 검토 상태 폴링 + 관리
│   │   ├── use-feedback.ts                # 피드백 CRUD
│   │   ├── use-mobile.ts                  # 모바일 감지
│   │   └── use-toast.ts                   # 토스트 알림
│   ├── lib/
│   │   ├── api.ts                         # Backend API client
│   │   ├── types.ts                       # TypeScript 타입 정의
│   │   └── utils.ts                       # cn() 유틸리티
│   └── public/
│       ├── _PwC_logo_2025.png             # PwC 2025 로고
│       └── favicon.ico                    # PwC 파비콘
│
├── backend/                               # FastAPI
│   ├── main.py                            # FastAPI app entry + lifespan
│   ├── config.py                          # 환경 설정 (pydantic-settings)
│   ├── models/
│   │   ├── contract.py                    # Contract DB model
│   │   ├── review_result.py               # ReviewResult DB model
│   │   ├── checklist_item.py              # ChecklistItem DB model
│   │   ├── feedback.py                    # UserFeedback DB model (사용자 피드백)
│   │   └── knowledge.py                   # KnowledgeEntry DB model (규정/사례)
│   ├── schemas/
│   │   ├── contract.py                    # Pydantic schemas
│   │   ├── review.py                      # Review result schemas
│   │   ├── feedback.py                    # Feedback schemas
│   │   └── knowledge.py                   # Knowledge entry schemas
│   ├── api/
│   │   ├── contracts.py                   # /api/contracts endpoints
│   │   ├── reviews.py                     # /api/reviews endpoints
│   │   ├── upload.py                      # /api/upload endpoints
│   │   ├── feedback.py                    # /api/feedback endpoints (CRUD + 통계)
│   │   └── knowledge.py                   # /api/knowledge endpoints (규정/사례 CRUD)
│   ├── services/
│   │   ├── ocr_service.py                 # Surya OCR wrapper
│   │   ├── vision_service.py              # Vision 검증 (PwC Gateway)
│   │   ├── structure_parser.py            # 계약서 구조 파서
│   │   ├── classifier.py                  # 거래/당사자/소득 분류
│   │   ├── vat_agent.py                   # 부가세 검토 Agent
│   │   ├── withholding_agent.py           # 원천세 검토 Agent
│   │   ├── knowledge_service.py           # Knowledge Layer (규정 + RAG + 피드백 검색)
│   │   ├── feedback_service.py            # 피드백 저장/검색/통계
│   │   └── report_generator.py            # 체크리스트 보고서 + Excel/PDF 생성
│   ├── prompts/
│   │   ├── classifier_prompt.py           # 분류 프롬프트
│   │   ├── vat_agent_prompt.py            # 부가세 Agent 프롬프트
│   │   ├── withholding_agent_prompt.py    # 원천세 Agent 프롬프트
│   │   └── knowledge/
│   │       ├── vat_decision_tree.md       # 부가세 판정 Decision Tree
│   │       ├── vat_tax_invoice.md         # 세금계산서 발행 기준
│   │       ├── withholding_rates.md       # 원천징수 세율표
│   │       └── treaty_summary.md          # 주요국 조세조약 요약
│   ├── utils/
│   │   ├── genai_client.py                # PwC GenAI Gateway 비동기 클라이언트
│   │   ├── amount_utils.py                # 금액 파싱/정규화
│   │   └── job_store.py                   # 비동기 작업 상태 관리
│   ├── tasks/
│   │   ├── celery_app.py                  # Celery 설정
│   │   └── review_task.py                 # 비동기 검토 태스크
│   └── db/
│       ├── database.py                    # DB 연결 설정
│       └── migrations/                    # Alembic migrations
│
├── docs/
│   ├── pwc_llm_api.md                     # PwC GenAI Gateway 사용 가이드
│   ├── vat_decision_tree.md               # 부가세 판정 Decision Tree (원본)
│   └── withholding_rates.md               # 원천징수 세율표 (원본)
│
├── docker-compose.yml                     # PostgreSQL + Redis
├── .env.example                           # 환경 변수 템플릿
└── README.md
```

---

## Core Design Decisions

### 1. LLM 연동: PwC GenAI Gateway (직접 Anthropic API 사용 안 함)

모든 LLM 호출은 PwC 내부 GenAI Gateway를 경유한다.

```python
# backend/utils/genai_client.py
from utils.genai_client import GenAIClient

client = GenAIClient(
    base_url=settings.GENAI_BASE_URL,
    api_key=settings.GENAI_API_KEY,
    model=settings.GENAI_MODEL,  # "bedrock.anthropic.claude-sonnet-4-6"
)

# 텍스트 응답
result = await client.complete(
    system_prompt="당신은 삼일PwC의 세무 전문가입니다.",
    user_prompt=f"다음 계약서를 분석하세요:\n{contract_text}",
    temperature=0.1,
    max_tokens=4096,
)

# JSON 응답 (자동 파싱 + 재시도)
data = await client.complete_json(
    system_prompt="...",
    user_prompt="...",
)
```

**GenAIClient 주요 기능:**
- Responses API + Chat Completions API 양쪽 응답 형식 호환
- 3회 자동 재시도 + exponential backoff
- `complete_json()`: JSON 응답 자동 파싱, 코드 펜스 제거, 3회 재시도
- `_extract_json()`: LLM 응답에서 JSON 객체 안전 추출

### 2. OCR + Vision 하이브리드 전략

**1단계 (전체 페이지): Surya OCR**
- 전체 페이지를 오픈소스 Surya로 OCR 처리
- 한국어 + 영어 혼합 문서 지원
- 출력: 페이지별 텍스트 + 좌표(bounding box)

**2단계 (핵심 조항): Claude Vision via PwC Gateway**
- Agent가 "핵심"으로 판단한 조항의 원본 이미지를 전달
- 대상: 금액/세율 표, OCR 신뢰도 낮은 페이지
- Vision 호출은 계약서당 10~30페이지로 제한

```python
VISION_TRIGGERS = {
    "has_table": True,
    "has_amount": True,
    "ocr_confidence_below": 0.85,
    "clause_types": [
        "대가", "지급", "세금", "원천", "부가가치세",
        "payment", "tax", "withholding", "VAT",
    ]
}
```

### 3. Agent 프롬프트 설계 원칙

각 Agent 프롬프트는 4개 블록으로 구성 (피드백 블록 추가):

```
[System] 역할 정의 + 판정 기준표 (프롬프트 내장, 고정)
[Context] 분류 결과 + 관련 조항 텍스트 (동적)
[Feedback] 유사 사례 피드백 (Few-shot, 최대 3건) ← NEW
[Task] 체크리스트 항목별 판정 요청 + 출력 포맷
```

**핵심 원칙:**
- 각 Agent에게 전체 계약서가 아닌, 관련 조항만 선별 전달
- 프롬프트 내장 규정은 확정적 지식 (세율표, 판정 기준)
- RAG는 보충적 참조 (세법 조문 원문, 사용자 등록 규정)
- **사용자 피드백은 Few-shot 예시로 주입** (유사 사례 검토자 의견)
- 출력은 반드시 structured JSON (체크리스트 스키마 준수)
- `complete_json()` 사용하여 안정적 JSON 파싱

### 4. 체크리스트 출력 스키마

```typescript
interface ChecklistItem {
  id: string;                          // "VAT-001"
  category: "부가가치세" | "원천징수";
  item: string;                        // 검토 항목명
  result: "PASS" | "FAIL" | "REVIEW_NEEDED";
  finding: string;                     // 판정 근거 설명
  evidence: {
    clause_ref: string;                // "제5조 제2항"
    clause_text: string;               // 관련 조항 원문
    page_numbers: number[];            // 페이지 번호
    legal_basis: string;               // "부가가치세법 제11조 제1항 제2호"
  };
  confidence: number;                  // 0.0 ~ 1.0
  vision_verified: boolean;            // Vision으로 검증했는지
  // 사용자 피드백 필드
  user_confirmed: boolean;             // 사용자가 확인했는지
  user_corrected_result?: "PASS" | "FAIL" | "REVIEW_NEEDED";  // 수정된 결과
  user_note?: string;                  // 사용자 메모
  user_confirmed_at?: string;          // 확인 일시
  user_confirmed_by?: string;          // 확인자
}

interface ReviewReport {
  contract_id: string;
  contract_title: string;
  review_date: string;
  classification: {
    transaction_type: string;
    domestic_or_foreign: "국내" | "해외";
    counterparty_type: string;
    income_type: string;
  };
  summary: {
    total_items: number;
    pass_count: number;
    fail_count: number;
    review_needed_count: number;
    overall_risk: "LOW" | "MEDIUM" | "HIGH";
    user_confirmed_count: number;      // 사용자 확인 완료 수
    user_corrected_count: number;      // 사용자 수정 수
  };
  checklist: ChecklistItem[];
}

// 사용자 피드백 모델
interface UserFeedback {
  id: string;
  contract_id: string;
  checklist_item_id: string;           // "VAT-002"
  original_result: "PASS" | "FAIL" | "REVIEW_NEEDED";
  corrected_result: "PASS" | "FAIL" | "REVIEW_NEEDED";
  user_note: string;                   // 수정 사유
  classification_context: {            // 검토 맥락 (유사 사례 검색용)
    transaction_type: string;
    counterparty_type: string;
    income_type: string;
  };
  clause_ref: string;
  created_by: string;
  created_at: string;
}

// 지식 항목 모델
interface KnowledgeEntry {
  id: string;
  title: string;
  content: string;
  category: "법령" | "세율표" | "조약" | "예규" | "판례" | "사례" | "개정";
  tax_type: "부가세" | "원천세" | "공통";
  tags: string[];
  is_active: boolean;
  created_by: string;
  created_at: string;
  updated_at: string;
}
```

### 5. 부가세 Agent 체크리스트 항목

| ID | 검토 항목 | 판정 기준 |
|----|-----------|-----------|
| VAT-001 | 과세/면세/영세 판정 | 거래 유형 × 부가세법 §11~14 |
| VAT-002 | 세금계산서 발행 대상 여부 | 사업자 여부, 거래 유형 |
| VAT-003 | 세금계산서 발행 금액 기준 | 총액/수수료만/기타 구분 |
| VAT-004 | 세금계산서 발행 시기 | 공급시기 기준 (부가세법 §15~17) |
| VAT-005 | 계약서 내 부가세 관련 문구 | 부가세 포함/별도 명시 여부 |
| VAT-006 | 해외 용역의 영세율 적용 | 국외 제공 용역 해당 여부 |

### 6. 원천세 Agent 체크리스트 항목

| ID | 검토 항목 | 판정 기준 |
|----|-----------|-----------|
| WHT-001 | 원천징수 의무 발생 여부 | 소득 유형 × 지급자/수령자 구분 |
| WHT-002 | (국내) 소득 구분 | 사업소득 vs 기타소득 판정 |
| WHT-003 | (국내) 원천징수 세율 | 소득 유형별 세율 (3.3%, 8.8% 등) |
| WHT-004 | (국내) 업종코드 확인 | 사업소득인 경우 업종코드 매핑 |
| WHT-005 | (해외) 조세조약 적용 여부 | 상대국 조세조약 존재 여부 |
| WHT-006 | (해외) 소득 구분 (조약) | 사업이익/사용료/기타소득 구분 |
| WHT-007 | (해외) 제한세율 판정 | 조약 제한세율 vs 국내세법 세율 |
| WHT-008 | 계약서 내 원천세 문구 | 원천세 부담 주체 명시 여부 |
| WHT-009 | Gross-up 조항 확인 | 세후 금액 보장 조항 유무 |

---

## Implementation Order (파일럿)

### Phase 1: Foundation (Week 1)
1. 프로젝트 초기 설정
   - Next.js 14 + Tailwind CSS 4 + shadcn/ui 스캐폴딩
   - FastAPI 프로젝트 구조 + Docker Compose (PostgreSQL, Redis)
   - PwC 로고/파비콘 적용, globals.css 디자인 토큰 설정
2. GenAIClient 구현 (`backend/utils/genai_client.py`)
   - `pwc_llm_api.md` 기반 비동기 클라이언트
3. DB 스키마 및 마이그레이션 (Contract, ReviewResult, ChecklistItem, **Feedback, Knowledge**)
4. 사이드바 + 레이아웃 (PwC Cowork 패턴)
5. 계약서 업로드 API + UI (드래그앤드롭)

### Phase 2: Ingestion (Week 2)
6. Surya OCR 통합 (`ocr_service.py`)
7. 구조화 파서 (`structure_parser.py`)
8. Vision 검증 서비스 (`vision_service.py`) — PwC Gateway 경유
9. 멀티스텝 진행바 UI (`progress-tracker.tsx`)

### Phase 3: Classification + Agents (Week 3)
10. 분류 프롬프트 및 서비스 (`classifier.py`)
11. 부가세 Agent 프롬프트 + 서비스 (`vat_agent.py`)
12. 원천세 Agent 프롬프트 + 서비스 (`withholding_agent.py`)
13. Knowledge Layer 연동 (`knowledge_service.py`)
14. 피드백 검색 + Agent 프롬프트 주입 (`feedback_service.py`)

### Phase 4: Output + Feedback (Week 4)
15. 체크리스트 보고서 생성 (`report_generator.py`)
16. 검토 결과 UI (ChecklistTable, ClauseViewer, StatusBadge)
17. **사용자 확인/메모 UI** (`checklist-detail-panel.tsx`, `feedback-form.tsx`)
18. **피드백 저장 API + ChromaDB 동기화**
19. **지식 관리 UI** (규정/사례/피드백 탭)
20. Excel/PDF 다운로드 기능
21. Celery 배치 처리 설정
22. 대시보드 완성 (통계 카드, 계약서 목록, 피드백 통계)

---

## Coding Conventions

### Python (Backend)
- Python 3.11+, type hints 필수
- Pydantic v2 for schemas
- async/await 사용 (FastAPI)
- docstring은 한국어로 작성
- 변수/함수명은 영어 snake_case
- 프롬프트 텍스트는 별도 파일로 분리 (`prompts/`)
- LLM 호출은 반드시 `GenAIClient` 사용 (직접 API 호출 금지)

### TypeScript (Frontend)
- TypeScript strict mode
- Next.js 14 App Router (server components 우선)
- Tailwind CSS 4 + shadcn/ui (New York 스타일)
- 한국어 UI 텍스트는 상수로 분리
- API 호출은 `lib/api.ts`에 집중
- PwC Cowork의 컴포넌트 패턴 활용 (AppSidebar, AnimatedOrb 등)

### Git
- Conventional Commits (feat:, fix:, docs:, refactor:)
- 브랜치: feature/xxx, fix/xxx
- PR은 한국어 설명 포함

---

## Environment Variables

```env
# PwC GenAI Gateway
GENAI_BASE_URL=https://genai-sharedservice-americas.pwcinternal.com
PwC_LLM_API_KEY=your-api-key-here
PwC_LLM_MODEL=bedrock.anthropic.claude-sonnet-4-6

# Backend
DATABASE_URL=postgresql://user:pass@localhost:5432/tax_review
REDIS_URL=redis://localhost:6379/0
MAX_VISION_PAGES_PER_CONTRACT=30
OCR_CONFIDENCE_THRESHOLD=0.85

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## Key Commands

```bash
# Development
docker-compose up -d postgres redis        # DB + Redis 시작
cd backend && uvicorn main:app --reload    # FastAPI 시작 (port 8000)
cd frontend && npm run dev                 # Next.js 시작 (port 3000)
celery -A tasks.celery_app worker -l info  # Celery worker 시작

# Testing
cd backend && pytest tests/ -v             # Backend 테스트
cd frontend && npm test                    # Frontend 테스트

# Database
cd backend && alembic upgrade head         # 마이그레이션 적용
cd backend && alembic revision --autogenerate -m "description"  # 마이그레이션 생성
```

---

## Important Notes

- **LLM은 반드시 PwC GenAI Gateway** (`genai_client.py`)를 통해 호출. 직접 Anthropic SDK 사용 금지
- Surya OCR은 GPU가 있으면 빠르지만, CPU에서도 동작함 (느림)
- Vision API 호출은 비용이 크므로, 반드시 필요한 페이지만 선별
- 파일럿 단계에서는 ChromaDB 로컬 사용, 프로덕션에서 Azure AI Search 전환
- 모든 Agent 프롬프트는 `prompts/` 디렉토리에서 관리하며, 코드에 하드코딩하지 않음
- confidence < 0.7인 항목은 자동으로 REVIEW_NEEDED로 설정
- **사용자 피드백은 ChromaDB에 벡터 임베딩하여 유사 사례 검색에 활용**
- **피드백이 3건 이상 축적된 항목은 Agent 프롬프트에 Few-shot으로 자동 주입**
- 프론트엔드 디자인은 PwC Cowork (`PwC Cowork/`) 폴더를 참고
- 로고: `_PwC_logo_2025.png`, 파비콘: `favicon.ico` 사용
