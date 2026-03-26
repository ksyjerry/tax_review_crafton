"""SQLAlchemy DB 모델 — 계약서, 검토 결과, 체크리스트, 피드백."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.database import Base


class Contract(Base):
    """계약서."""

    __tablename__ = "contracts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String(500))
    title: Mapped[str] = mapped_column(String(500), default="")
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="processing")  # processing / completed / failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # 분류 결과
    classification: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # 관계
    review: Mapped["ReviewResult | None"] = relationship(back_populates="contract", uselist=False, cascade="all, delete-orphan")
    checklist_items: Mapped[list["ChecklistItemDB"]] = relationship(back_populates="contract", cascade="all, delete-orphan")


class ReviewResult(Base):
    """검토 결과 요약."""

    __tablename__ = "review_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), unique=True)

    total_items: Mapped[int] = mapped_column(Integer, default=0)
    pass_count: Mapped[int] = mapped_column(Integer, default=0)
    fail_count: Mapped[int] = mapped_column(Integer, default=0)
    review_needed_count: Mapped[int] = mapped_column(Integer, default=0)
    overall_risk: Mapped[str] = mapped_column(String(10), default="LOW")  # LOW / MEDIUM / HIGH
    processing_time_sec: Mapped[float] = mapped_column(Float, default=0.0)

    contract: Mapped["Contract"] = relationship(back_populates="review")


class ChecklistItemDB(Base):
    """체크리스트 항목."""

    __tablename__ = "checklist_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"))

    item_id: Mapped[str] = mapped_column(String(20))  # VAT-001, WHT-001
    category: Mapped[str] = mapped_column(String(20))  # 부가가치세, 원천징수
    item_name: Mapped[str] = mapped_column(String(200))
    answer: Mapped[str] = mapped_column(String(200), default="")  # 판정 답변
    result: Mapped[str] = mapped_column(String(20))  # PASS / FAIL / REVIEW_NEEDED
    finding: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    vision_verified: Mapped[bool] = mapped_column(Boolean, default=False)

    # 근거
    clause_ref: Mapped[str] = mapped_column(String(100), default="")
    clause_text: Mapped[str] = mapped_column(Text, default="")
    page_numbers: Mapped[list | None] = mapped_column(JSON, nullable=True)
    legal_basis: Mapped[str] = mapped_column(Text, default="")

    # 사용자 피드백
    user_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    user_corrected_result: Mapped[str | None] = mapped_column(String(20), nullable=True)
    user_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    contract: Mapped["Contract"] = relationship(back_populates="checklist_items")


class PromptConfig(Base):
    """프롬프트 설정 — 세법 규정, 판단 사례, 시스템 프롬프트."""

    __tablename__ = "prompt_configs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category: Mapped[str] = mapped_column(String(30))  # regulation / case / system
    sub_category: Mapped[str] = mapped_column(String(30))  # classifier / vat / wht
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
