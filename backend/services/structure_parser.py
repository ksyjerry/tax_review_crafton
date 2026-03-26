"""계약서 구조 파서 — OCR 결과를 조항 구조로 파싱."""

import re
import logging

from backend.models.schemas import Clause, OCRLine, OCRResult, StructuredContract

logger = logging.getLogger(__name__)

# 한국어 계약서 조항 패턴
CLAUSE_PATTERNS = [
    re.compile(r"^제\s*(\d+)\s*조\s*[\(（]\s*(.+?)\s*[\)）]"),
    re.compile(r"^제\s*(\d+)\s*조[\s.:：]+\s*(.+)$"),
    re.compile(r"^제\s*(\d+)\s*조\s*$"),
    re.compile(r"^Article\s+(\d+)[\s.:]\s*(.+)$", re.IGNORECASE),
    re.compile(r"^(\d+)\.\s+(.{2,})$"),
]

# 세무 관련 키워드
TAX_RELEVANT_KEYWORDS: dict[str, list[str]] = {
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
    ],
    "payment": [
        "대가", "지급", "수수료", "보수", "대금", "payment",
        "compensation", "fee", "consideration", "금액",
        "계약금", "착수금", "잔금", "용역비",
    ],
}

ESSENTIAL_TITLES = ["목적", "대가", "지급", "기간", "계약금액", "보수", "용역", "범위"]


def _match_clause_pattern(text: str) -> re.Match | None:
    """텍스트가 조항 시작 패턴에 해당하는지 확인."""
    text = text.strip()
    for pattern in CLAUSE_PATTERNS:
        m = pattern.match(text)
        if m:
            return m
    return None


def parse_structure(ocr_results: list[OCRResult]) -> StructuredContract:
    """OCR 결과를 계약서 구조로 파싱."""
    clauses: list[Clause] = []
    current_clause: dict | None = None
    all_text_parts: list[str] = []
    title = ""
    parties: list[str] = []

    for page_result in ocr_results:
        all_text_parts.append(page_result.full_text)

        for line in page_result.lines:
            text = line.text.strip()
            if not text:
                continue

            # 계약서 제목 감지 (첫 페이지, "계약서" 포함)
            if not title and page_result.page_number == 1 and "계약" in text:
                title = text

            # 당사자 감지
            if page_result.page_number <= 2:
                if any(kw in text for kw in ["이하", "갑", "을", "甲", "乙"]):
                    parties.append(text)

            # 조항 시작 감지
            clause_match = _match_clause_pattern(text)
            if clause_match:
                # 이전 조항 저장
                if current_clause:
                    clauses.append(_build_clause(current_clause))

                clause_id = clause_match.group(1)
                clause_title = clause_match.group(2).strip() if clause_match.lastindex and clause_match.lastindex >= 2 else ""

                current_clause = {
                    "clause_id": clause_id,
                    "title": clause_title,
                    "text_parts": [text],
                    "start_page": page_result.page_number,
                    "end_page": page_result.page_number,
                    "lines": [line],
                }
            elif current_clause:
                current_clause["text_parts"].append(text)
                current_clause["end_page"] = page_result.page_number
                current_clause["lines"].append(line)

    # 마지막 조항 저장
    if current_clause:
        clauses.append(_build_clause(current_clause))

    full_text = "\n\n".join(all_text_parts)
    overall_conf = (
        sum(r.avg_confidence for r in ocr_results) / len(ocr_results)
        if ocr_results
        else 0.0
    )

    logger.info(
        "구조 파싱 완료: %d개 조항, 제목='%s', 당사자=%d",
        len(clauses), title, len(parties),
    )

    return StructuredContract(
        title=title,
        parties=parties,
        clauses=clauses,
        total_pages=len(ocr_results),
        overall_confidence=overall_conf,
        full_text=full_text,
    )


def _build_clause(data: dict) -> Clause:
    """dict → Clause 모델 변환."""
    lines: list[OCRLine] = data["lines"]
    text = "\n".join(data["text_parts"])
    conf = sum(l.confidence for l in lines) / len(lines) if lines else 0.0

    return Clause(
        clause_id=data["clause_id"],
        title=data["title"],
        text=text,
        start_page=data["start_page"],
        end_page=data["end_page"],
        has_table=_detect_table_in_lines(lines),
        has_amount=_detect_amount_in_lines(lines),
        ocr_confidence=conf,
    )


def _detect_table_in_lines(lines: list[OCRLine]) -> bool:
    """라인들에서 테이블 존재 여부 감지."""
    if len(lines) < 3:
        return False
    x_starts = [l.bbox[0] for l in lines if len(l.bbox) >= 4]
    if len(x_starts) < 3:
        return False
    x_starts.sort()
    clusters = 1
    for i in range(1, len(x_starts)):
        if x_starts[i] - x_starts[i - 1] > 50:
            clusters += 1
    return clusters >= 3


def _detect_amount_in_lines(lines: list[OCRLine]) -> bool:
    """라인들에서 금액 패턴 감지."""
    amount_pattern = re.compile(
        r"(\d{1,3}(,\d{3})+)|(\d+)\s*(원|달러|USD|KRW|%)"
    )
    return any(amount_pattern.search(l.text) for l in lines)


def select_relevant_clauses(
    contract: StructuredContract,
    agent_type: str,
) -> list[Clause]:
    """Agent 유형에 따라 관련 조항만 선별.

    Args:
        contract: 구조화된 계약서
        agent_type: "vat" | "withholding"
    """
    keywords = (
        TAX_RELEVANT_KEYWORDS.get(agent_type, [])
        + TAX_RELEVANT_KEYWORDS["general_tax"]
        + TAX_RELEVANT_KEYWORDS["payment"]
    )

    relevant = []
    for clause in contract.clauses:
        text_lower = clause.text.lower()
        if any(kw.lower() in text_lower for kw in keywords):
            relevant.append(clause)

    # 필수 조항은 항상 포함
    for clause in contract.clauses:
        if any(t in clause.title for t in ESSENTIAL_TITLES):
            if clause not in relevant:
                relevant.append(clause)

    # clause_id 기준 정렬
    relevant.sort(key=lambda c: int(c.clause_id) if c.clause_id.isdigit() else 999)
    return relevant
