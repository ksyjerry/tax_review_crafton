"""Pydantic 데이터 모델 — 계약서 검토 파이프라인 전체 스키마."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ── Enums ──


class ReviewResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    REVIEW_NEEDED = "REVIEW_NEEDED"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class TaxCategory(str, Enum):
    VAT = "부가가치세"
    WITHHOLDING = "원천징수"


# ── OCR Models ──


class OCRLine(BaseModel):
    """OCR 인식 라인."""

    text: str
    confidence: float
    bbox: list[float] = Field(default_factory=list)  # [x1, y1, x2, y2]


class OCRResult(BaseModel):
    """페이지별 OCR 결과."""

    page_number: int
    lines: list[OCRLine]
    full_text: str
    avg_confidence: float
    has_table: bool = False
    has_amount: bool = False


# ── Structure Models ──


class Clause(BaseModel):
    """계약서 조항."""

    clause_id: str
    title: str
    text: str
    start_page: int
    end_page: int
    has_table: bool = False
    has_amount: bool = False
    ocr_confidence: float = 0.0


class StructuredContract(BaseModel):
    """구조화된 계약서."""

    title: str = ""
    parties: list[str] = Field(default_factory=list)
    clauses: list[Clause] = Field(default_factory=list)
    total_pages: int = 0
    overall_confidence: float = 0.0
    full_text: str = ""


# ── Classification Models ──


class ClassificationResult(BaseModel):
    """거래 분류 결과."""

    transaction_type: str = ""
    domestic_or_foreign: str = ""  # "국내" | "해외"
    counterparty_type: str = ""
    counterparty_country: str = ""
    income_type: str = ""
    classification_reasoning: str = ""


# ── Checklist Models ──


class Evidence(BaseModel):
    """판정 근거."""

    clause_ref: str = ""
    clause_text: str = ""
    page_numbers: list[int] = Field(default_factory=list)
    legal_basis: str = ""


class ChecklistItem(BaseModel):
    """체크리스트 항목."""

    id: str
    category: str  # "부가가치세" | "원천징수"
    item: str
    answer: str = ""  # 판정 답변 (예: "과세", "대상", "3.3%", "해당없음")
    result: ReviewResult
    finding: str = ""
    evidence: Evidence = Field(default_factory=Evidence)
    confidence: float = 0.0
    vision_verified: bool = False
    # 사용자 피드백
    user_confirmed: bool = False
    user_corrected_result: Optional[ReviewResult] = None
    user_note: Optional[str] = None
    user_confirmed_at: Optional[str] = None
    user_confirmed_by: Optional[str] = None


# ── Report Models ──


class ReviewSummary(BaseModel):
    """검토 요약."""

    total_items: int = 0
    pass_count: int = 0
    fail_count: int = 0
    review_needed_count: int = 0
    overall_risk: RiskLevel = RiskLevel.LOW
    user_confirmed_count: int = 0
    user_corrected_count: int = 0


class ReviewReport(BaseModel):
    """최종 검토 보고서."""

    model_config = ConfigDict(ser_json_timedelta="iso8601")

    contract_id: str
    contract_title: str
    review_date: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M"))
    classification: ClassificationResult = Field(default_factory=ClassificationResult)
    summary: ReviewSummary = Field(default_factory=ReviewSummary)
    checklist: list[ChecklistItem] = Field(default_factory=list)
