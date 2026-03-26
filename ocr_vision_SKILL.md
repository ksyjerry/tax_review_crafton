---
name: ocr-vision
description: "이미지 기반 계약서 PDF를 오픈소스 OCR(Surya)과 Claude Vision의 하이브리드 방식으로 읽어 구조화된 텍스트로 변환하는 스킬. 200페이지 이미지 PDF의 컨텍스트 윈도우 초과 문제를 해결한다. 계약서 이미지 처리, 한국어 OCR, PDF 텍스트 추출, 계약서 구조 파싱, 조항 분리 등의 요청이 있을 때 사용한다."
---

# OCR + Vision Hybrid Pipeline

## Overview

200페이지 이미지 기반 계약서를 처리하기 위한 2단계 하이브리드 파이프라인.
전체 페이지는 오픈소스 Surya OCR로 빠르게 텍스트를 추출하고,
세무적으로 중요한 페이지는 Claude Vision으로 정밀 판독한다.

## Why Hybrid?

| 방식 | 장점 | 단점 |
|------|------|------|
| OCR만 | 빠름, 저렴 | 표/수식/도장 인식 약함 |
| Vision만 | 정확 | 200페이지 = ~300K 토큰 (초과), 비용 큼 |
| **하이브리드** | **전체 구조 + 핵심 정확도** | 구현 복잡도 증가 |

→ OCR로 전체 뼈대를 잡고, Vision으로 핵심만 정밀 확인

## Step 1: PDF → Page Images

```python
import fitz  # PyMuPDF

def pdf_to_images(pdf_path: str, dpi: int = 300) -> list[PageImage]:
    """PDF의 각 페이지를 이미지로 변환"""
    doc = fitz.open(pdf_path)
    pages = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        # 300 DPI로 렌더링 (OCR 정확도를 위해)
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        img_bytes = pix.tobytes("png")

        pages.append(PageImage(
            page_number=page_num + 1,
            image_bytes=img_bytes,
            width=pix.width,
            height=pix.height
        ))
    return pages
```

## Step 2: Surya OCR (전체 페이지)

### Surya 설치 및 설정

```bash
pip install surya-ocr
```

Surya는 한국어를 네이티브 지원하며, GPU 없이도 동작한다 (CPU는 느림).

### OCR 실행

```python
from surya.ocr import run_ocr
from surya.model.detection.model import load_model as load_det_model
from surya.model.recognition.model import load_model as load_rec_model

# 모델 로드 (앱 시작 시 1회)
det_model = load_det_model()
rec_model = load_rec_model()

def ocr_pages(page_images: list[PageImage]) -> list[OCRResult]:
    """전체 페이지 OCR 실행"""
    results = []
    # Surya는 배치 처리를 지원하므로 한 번에 여러 페이지 처리 가능
    images = [Image.open(io.BytesIO(p.image_bytes)) for p in page_images]

    ocr_results = run_ocr(
        images,
        det_model=det_model,
        rec_model=rec_model,
        langs=["ko", "en"]  # 한국어 + 영어
    )

    for page_img, ocr_result in zip(page_images, ocr_results):
        lines = []
        for text_line in ocr_result.text_lines:
            lines.append(OCRLine(
                text=text_line.text,
                confidence=text_line.confidence,
                bbox=text_line.bbox,  # [x1, y1, x2, y2]
            ))

        results.append(OCRResult(
            page_number=page_img.page_number,
            lines=lines,
            full_text="\n".join(l.text for l in lines),
            avg_confidence=sum(l.confidence for l in lines) / len(lines) if lines else 0,
            has_table=detect_table_layout(lines),
            has_amount=detect_amounts(lines),
        ))
    return results
```

### 테이블/금액 감지 (휴리스틱)

```python
import re

def detect_table_layout(lines: list[OCRLine]) -> bool:
    """OCR 라인의 x좌표 분포로 테이블 여부 감지"""
    if len(lines) < 3:
        return False
    # 여러 라인이 비슷한 x좌표에 정렬되어 있으면 테이블
    x_starts = [l.bbox[0] for l in lines]
    x_clusters = cluster_positions(x_starts, threshold=20)
    return len(x_clusters) >= 3  # 3개 이상 열이 감지되면 테이블

def detect_amounts(lines: list[OCRLine]) -> bool:
    """금액/세율 패턴 감지"""
    amount_pattern = re.compile(
        r'(\d{1,3}(,\d{3})*(\.\d+)?)\s*(원|달러|USD|KRW|EUR|%)|'
        r'(₩|$|€)\s*\d+'
    )
    for line in lines:
        if amount_pattern.search(line.text):
            return True
    return False
```

## Step 3: Structure Parser (구조화)

OCR 텍스트를 계약서 조항 구조로 파싱한다.

### 조항 패턴 인식

```python
CLAUSE_PATTERNS = [
    # 한국어 계약서 일반 패턴
    re.compile(r'^제\s*(\d+)\s*조[\s.:：]?\s*[\(（]?\s*(.+?)[\)）]?\s*$'),
    # "제1조 (계약의 목적)" 형태
    re.compile(r'^제\s*(\d+)\s*조\s*[\(（]\s*(.+?)\s*[\)）]'),
    # 영문 계약서 패턴
    re.compile(r'^Article\s+(\d+)[\s.:]\s*(.+)$', re.IGNORECASE),
    re.compile(r'^Section\s+(\d+)[\s.:]\s*(.+)$', re.IGNORECASE),
    re.compile(r'^(\d+)\.\s+(.+)$'),  # "1. General Terms"
    # 항 번호
    re.compile(r'^[①②③④⑤⑥⑦⑧⑨⑩]\s*(.+)$'),
    re.compile(r'^(\d+)\)\s*(.+)$'),
]

def parse_structure(ocr_results: list[OCRResult]) -> StructuredContract:
    """OCR 결과를 계약서 구조로 파싱"""
    clauses = []
    current_clause = None

    for page_result in ocr_results:
        for line in page_result.lines:
            # 조항 시작 감지
            clause_match = match_clause_pattern(line.text)
            if clause_match:
                if current_clause:
                    clauses.append(current_clause)
                current_clause = Clause(
                    clause_id=clause_match.group(1),
                    title=clause_match.group(2).strip(),
                    text="",
                    start_page=page_result.page_number,
                    end_page=page_result.page_number,
                    has_table=False,
                    has_amount=False,
                    ocr_confidence=0.0,
                    lines=[]
                )
            if current_clause:
                current_clause.text += line.text + "\n"
                current_clause.end_page = page_result.page_number
                current_clause.lines.append(line)

    # 각 조항의 메타데이터 계산
    for clause in clauses:
        clause.ocr_confidence = (
            sum(l.confidence for l in clause.lines) / len(clause.lines)
            if clause.lines else 0
        )
        clause.has_table = any(
            detect_table_layout(
                [l for l in clause.lines if l.bbox]
            ) for _ in [1]
        )
        clause.has_amount = detect_amounts(clause.lines)

    return StructuredContract(
        clauses=clauses,
        total_pages=len(ocr_results),
        overall_confidence=sum(r.avg_confidence for r in ocr_results) / len(ocr_results)
    )
```

### 세무 관련 조항 선별

```python
TAX_RELEVANT_KEYWORDS = {
    "vat": [
        "부가가치세", "부가세", "VAT", "세금계산서", "면세", "영세율",
        "과세", "공급가액", "공급대가", "세액", "매입세액",
    ],
    "withholding": [
        "원천징수", "원천세", "withholding", "소득세", "법인세",
        "세율", "사업소득", "기타소득", "사용료", "royalt",
        "gross-up", "그로스업", "세후", "세전", "net of tax",
    ],
    "general_tax": [
        "세금", "tax", "조세", "납세", "부담", "정산",
        "인지세", "stamp", "증권거래세",
    ],
    "payment": [
        "대가", "지급", "수수료", "보수", "대금", "payment",
        "compensation", "fee", "consideration", "금액",
    ],
}

def select_relevant_clauses(
    contract: StructuredContract,
    agent_type: str  # "vat" | "withholding"
) -> list[Clause]:
    """Agent 유형에 따라 관련 조항만 선별"""
    keywords = (
        TAX_RELEVANT_KEYWORDS[agent_type]
        + TAX_RELEVANT_KEYWORDS["general_tax"]
        + TAX_RELEVANT_KEYWORDS["payment"]
    )

    relevant = []
    for clause in contract.clauses:
        text_lower = clause.text.lower()
        if any(kw.lower() in text_lower for kw in keywords):
            relevant.append(clause)

    # 최소한 계약 목적, 대가, 기간 조항은 항상 포함
    essential_titles = ["목적", "대가", "지급", "기간", "계약금액"]
    for clause in contract.clauses:
        if any(t in clause.title for t in essential_titles):
            if clause not in relevant:
                relevant.append(clause)

    return sorted(relevant, key=lambda c: int(c.clause_id) if c.clause_id.isdigit() else 0)
```

## Step 4: Vision Verification (핵심 페이지)

### Vision 대상 페이지 선정

```python
def select_vision_pages(
    contract: StructuredContract,
    agent_results: list[ChecklistItem],
    max_pages: int = 30
) -> list[int]:
    """Vision으로 검증할 페이지 번호 목록"""
    pages_to_verify = set()

    # 1. OCR 신뢰도 낮은 페이지
    for clause in contract.clauses:
        if clause.ocr_confidence < 0.85:
            for p in range(clause.start_page, clause.end_page + 1):
                pages_to_verify.add(p)

    # 2. 테이블이 포함된 조항의 페이지
    for clause in contract.clauses:
        if clause.has_table:
            for p in range(clause.start_page, clause.end_page + 1):
                pages_to_verify.add(p)

    # 3. Agent 판정에서 REVIEW_NEEDED / 낮은 confidence 항목의 근거 페이지
    for item in agent_results:
        if item.result == "REVIEW_NEEDED" or item.confidence < 0.85:
            pages_to_verify.update(item.evidence.page_numbers)

    # 4. 금액/세율이 포함된 페이지
    for clause in contract.clauses:
        if clause.has_amount:
            pages_to_verify.add(clause.start_page)

    # max_pages 제한 (우선순위: 낮은 신뢰도 > 테이블 > REVIEW_NEEDED > 금액)
    page_list = sorted(pages_to_verify)
    return page_list[:max_pages]
```

### Vision API 호출

```python
import anthropic
import base64

async def verify_with_vision(
    page_images: list[PageImage],
    page_numbers: list[int],
    ocr_text: str,
    question: str
) -> str:
    """Claude Vision으로 특정 페이지 검증"""
    client = anthropic.AsyncAnthropic()

    # 이미지 준비 (최대 20페이지씩 배치)
    content = []
    for pn in page_numbers:
        page = next(p for p in page_images if p.page_number == pn)
        img_b64 = base64.standard_b64encode(page.image_bytes).decode()
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": img_b64
            }
        })

    content.append({
        "type": "text",
        "text": f"""## OCR 텍스트 (참고용 — 이미지가 정확한 출처)
{ocr_text}

## 확인 요청
{question}

이미지를 직접 확인하여 답변하세요. OCR 텍스트와 다른 부분이 있으면 이미지 기준으로 답하세요."""
    })

    response = await client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2000,
        messages=[{
            "role": "user",
            "content": content
        }]
    )

    return response.content[0].text
```

## Data Models

```python
from pydantic import BaseModel
from typing import Optional

class PageImage(BaseModel):
    page_number: int
    image_bytes: bytes
    width: int
    height: int

class OCRLine(BaseModel):
    text: str
    confidence: float
    bbox: list[float]  # [x1, y1, x2, y2]

class OCRResult(BaseModel):
    page_number: int
    lines: list[OCRLine]
    full_text: str
    avg_confidence: float
    has_table: bool
    has_amount: bool

class Clause(BaseModel):
    clause_id: str
    title: str
    text: str
    start_page: int
    end_page: int
    has_table: bool
    has_amount: bool
    ocr_confidence: float
    lines: list[OCRLine]

class StructuredContract(BaseModel):
    clauses: list[Clause]
    total_pages: int
    overall_confidence: float
```

## Performance Optimization

### 배치 처리 최적화

```python
# Surya는 배치 처리를 지원 — 한 번에 여러 페이지 OCR
# GPU가 있으면 batch_size를 크게 설정
BATCH_SIZE = 32 if torch.cuda.is_available() else 8

# 페이지를 배치로 나누어 처리
for i in range(0, len(page_images), BATCH_SIZE):
    batch = page_images[i:i+BATCH_SIZE]
    batch_results = ocr_batch(batch)
```

### 토큰 절약 전략

| 단계 | 토큰 소모 | 설명 |
|------|-----------|------|
| 전체 OCR 텍스트 (200p) | ~60K 토큰 | 직접 LLM에 안 넣음 |
| 관련 조항 선별 후 | ~8K~15K 토큰 | Agent에 전달 |
| Vision 페이지 (30p) | ~45K 토큰 | 필요한 페이지만 |
| 분류 프롬프트 | ~3K 토큰 | 1회 |
| Agent 프롬프트 (각) | ~5K 토큰 | 규정표 포함 |

**총 추정**: 계약서 1건당 ~80K 토큰 (분류 + 부가세 + 원천세 + Vision)

## Fallback Strategy

```
Surya OCR 실패
    ↓
EasyOCR 시도 (대체 오픈소스)
    ↓
실패 시 → 해당 페이지 전체를 Vision으로 직접 처리
    ↓
Vision도 실패 → 해당 페이지 SKIP, 보고서에 "페이지 X 처리 실패" 기록
```

## Dependencies

```
# Python
surya-ocr>=0.6.0
PyMuPDF>=1.24.0
anthropic>=0.40.0
Pillow>=10.0.0
pydantic>=2.0.0

# 대체 OCR (fallback)
easyocr>=1.7.0  # optional
```
