---
name: ocr-vision
description: "이미지 기반 계약서 PDF를 Surya OCR + Claude Vision 하이브리드로 구조화된 텍스트로 변환하는 파이프라인. PDF→이미지→OCR→구조파싱→Vision검증 5단계. 계약서 이미지 처리, 한국어 OCR, PDF 텍스트 추출, 계약서 구조 파싱, 조항 분리 시 사용."
---

# OCR + Vision Hybrid Pipeline

## Overview

이미지 기반 계약서를 처리하기 위한 2단계 하이브리드 파이프라인.
전체 페이지는 오픈소스 Surya OCR로 텍스트를 추출하고,
세무적으로 중요한 페이지는 PwC GenAI Gateway를 통해 Vision으로 정밀 판독한다.

## Why Hybrid?

| 방식 | 장점 | 단점 |
|------|------|------|
| OCR만 | 빠름, 저렴 | 표/수식/도장 인식 약함 |
| Vision만 | 정확 | 200페이지 = ~300K 토큰, 비용 큼 |
| **하이브리드** | **전체 구조 + 핵심 정확도** | 구현 복잡도 증가 |

## Pipeline Steps

### Step 1: PDF → Page Images

```python
import fitz  # PyMuPDF

def pdf_to_images(pdf_path: str, dpi: int = 300) -> list[PageImage]:
    """PDF의 각 페이지를 이미지로 변환"""
    doc = fitz.open(pdf_path)
    pages = []
    for page_num in range(len(doc)):
        page = doc[page_num]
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

### Step 2: Surya OCR (전체 페이지)

```python
from surya.ocr import run_ocr
from surya.model.detection.model import load_model as load_det_model
from surya.model.recognition.model import load_model as load_rec_model

# 모델 로드 (앱 시작 시 1회)
det_model = load_det_model()
rec_model = load_rec_model()

def ocr_pages(page_images: list[PageImage]) -> list[OCRResult]:
    images = [Image.open(io.BytesIO(p.image_bytes)) for p in page_images]
    ocr_results = run_ocr(
        images,
        det_model=det_model,
        rec_model=rec_model,
        langs=["ko", "en"]
    )
    # ... OCRResult 생성
```

### Step 3: Structure Parser (구조화)

OCR 텍스트를 계약서 조항 구조로 파싱한다.

```python
CLAUSE_PATTERNS = [
    re.compile(r'^제\s*(\d+)\s*조[\s.:：]?\s*[\(（]?\s*(.+?)[\)）]?\s*$'),
    re.compile(r'^Article\s+(\d+)[\s.:]\s*(.+)$', re.IGNORECASE),
    re.compile(r'^(\d+)\.\s+(.+)$'),
    re.compile(r'^[①②③④⑤⑥⑦⑧⑨⑩]\s*(.+)$'),
]
```

### Step 4: 세무 관련 조항 선별

```python
TAX_RELEVANT_KEYWORDS = {
    "vat": ["부가가치세", "부가세", "VAT", "세금계산서", "면세", "영세율", ...],
    "withholding": ["원천징수", "원천세", "withholding", "gross-up", ...],
    "payment": ["대가", "지급", "수수료", "보수", "대금", "payment", ...],
}
```

### Step 5: Vision Verification (핵심 페이지)

```python
def select_vision_pages(
    contract: StructuredContract,
    agent_results: list[ChecklistItem],
    max_pages: int = 30
) -> list[int]:
    """Vision으로 검증할 페이지 번호 목록"""
    pages_to_verify = set()
    # OCR 신뢰도 낮은 페이지
    # 테이블 포함 페이지
    # REVIEW_NEEDED / 낮은 confidence 항목의 근거 페이지
    # 금액/세율 포함 페이지
    return sorted(pages_to_verify)[:max_pages]
```

Vision 호출은 **PwC GenAI Gateway** (`genai_client.py`)를 통해 수행.
직접 Anthropic SDK 사용 금지.

## Data Models

```python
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

## Token Budget

| 단계 | 토큰 소모 | 설명 |
|------|-----------|------|
| 관련 조항 선별 후 | ~8K~15K | Agent에 전달 |
| Vision 페이지 (30p) | ~45K | 필요한 페이지만 |
| 분류 프롬프트 | ~3K | 1회 |
| Agent 프롬프트 (각) | ~5K | 규정표 포함 |

**총 추정**: 계약서 1건당 ~80K 토큰

## Dependencies

```
surya-ocr>=0.6.0
PyMuPDF>=1.24.0
Pillow>=10.0.0
pydantic>=2.0.0
```
