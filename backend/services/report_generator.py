"""검토 보고서 생성 — 체크리스트 결과를 종합하여 ReviewReport 생성."""

from backend.models.schemas import (
    ChecklistItem,
    ClassificationResult,
    ReviewReport,
    ReviewResult,
    ReviewSummary,
    RiskLevel,
)


def generate_report(
    contract_id: str,
    contract_title: str,
    classification: ClassificationResult,
    vat_results: list[ChecklistItem],
    wht_results: list[ChecklistItem],
) -> ReviewReport:
    """모든 Agent 결과를 종합하여 최종 ReviewReport 생성."""
    all_items = vat_results + wht_results

    fail_count = sum(1 for i in all_items if i.result == ReviewResult.FAIL)
    review_count = sum(1 for i in all_items if i.result == ReviewResult.REVIEW_NEEDED)
    pass_count = sum(1 for i in all_items if i.result == ReviewResult.PASS)

    # 위험도 자동 판정
    if fail_count >= 3:
        overall_risk = RiskLevel.HIGH
    elif fail_count >= 1 or review_count >= 3:
        overall_risk = RiskLevel.MEDIUM
    else:
        overall_risk = RiskLevel.LOW

    return ReviewReport(
        contract_id=contract_id,
        contract_title=contract_title,
        classification=classification,
        summary=ReviewSummary(
            total_items=len(all_items),
            pass_count=pass_count,
            fail_count=fail_count,
            review_needed_count=review_count,
            overall_risk=overall_risk,
        ),
        checklist=all_items,
    )
