# Tax Contract Review Platform (파일럿)

삼일PwC Tax Function을 위한 계약서 세무 자동 검토 플랫폼

## 파일럿 범위

- **대상**: 부가가치세 + 원천징수세 검토
- **입력**: 이미지 기반 계약서 PDF (최대 200페이지)
- **출력**: 체크리스트 기반 검토 보고서 (Pass/Fail/Review Needed)

## 아키텍처

```
[이미지 PDF] → [Surya OCR] → [구조화 파서] → [분류] → [부가세/원천세 Agent] → [체크리스트 보고서]
                                                            ↕
                                                    [Claude Vision]
                                                   (핵심 페이지 정밀 판독)
```

## Quick Start

```bash
# 1. 환경 설정
cp .env.example .env
# ANTHROPIC_API_KEY 등 설정

# 2. Docker 서비스 시작
docker-compose up -d

# 3. Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --reload

# 4. Frontend
cd frontend
npm install
npm run dev

# 5. Celery Worker (배치 처리)
celery -A tasks.celery_app worker -l info
```

## 프로젝트 구조

```
CLAUDE.md                    ← Claude Code 프로젝트 설명서
skills/
  tax-review/SKILL.md        ← 세무 검토 Agent 스킬
  ocr-vision/SKILL.md        ← OCR + Vision 하이브리드 스킬
backend/
  prompts/knowledge/         ← 세법 판정 기준 (프롬프트 내장용)
    vat_decision_tree.md     ← 부가세 판정 Decision Tree
    withholding_rates.md     ← 원천징수 세율표
frontend/                    ← Next.js 14 대시보드
```

## Claude Code 사용법

이 프로젝트는 Claude Code에서 CLAUDE.md를 읽고 구현을 진행하도록 설계되었습니다.

```bash
# Claude Code에서 프로젝트 열기
cd tax-contract-reviewer
claude

# Claude Code에 지시
> CLAUDE.md를 읽고 Phase 1부터 구현을 시작해줘
```

## 기술 스택

| 구분 | 기술 |
|------|------|
| Frontend | Next.js 14, TypeScript, Tailwind, shadcn/ui |
| Backend | FastAPI, Python 3.11+ |
| OCR | Surya (오픈소스, 한국어) |
| AI | Claude Sonnet (분류 + 판정 + Vision) |
| DB | PostgreSQL 16 |
| Queue | Celery + Redis |
| Vector DB | ChromaDB (파일럿) |
