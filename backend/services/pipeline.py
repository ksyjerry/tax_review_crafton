"""검토 파이프라인 오케스트레이터 — PDF → OCR → 분류 → 부가세 → 원천세 → 보고서."""

import logging
from pathlib import Path

from backend.models.schemas import ReviewReport
from backend.services.classifier import classify_contract
from backend.services.ocr_service import ocr_pdf
from backend.services.report_generator import generate_report
from backend.services.structure_parser import parse_structure
from backend.services.vat_agent import run_vat_review
from backend.services.withholding_agent import run_wht_review
from backend.utils.genai_client import GenAIClient
from backend.utils.job_store import append_log, update_job

logger = logging.getLogger(__name__)


async def run_review_pipeline(
    job_id: str,
    pdf_path: str | Path,
    genai_client: GenAIClient,
) -> ReviewReport:
    """계약서 세무 검토 전체 파이프라인 실행.

    각 단계 완료 시 job_store에 진행률을 업데이트한다.
    """
    contract_id = job_id
    contract_title = Path(pdf_path).stem

    def progress(pct: int, msg: str) -> None:
        update_job(job_id, progress=pct, step=msg)

    # ── Step 1: OCR ──
    append_log(job_id, f"계약서 처리 시작: {contract_title}")
    ocr_results = await ocr_pdf(pdf_path, progress_callback=progress)

    update_job(job_id, page_count=len(ocr_results))

    # ── Step 2: 구조 파싱 ──
    progress(45, "계약서 구조 분석 중...")
    contract = parse_structure(ocr_results)
    append_log(
        job_id,
        f"구조 분석 완료: {len(contract.clauses)}개 조항, "
        f"신뢰도 {contract.overall_confidence:.1%}",
    )

    # ── Step 3: 분류 ──
    progress(55, "거래 유형 분류 중...")
    classification = await classify_contract(genai_client, contract)
    append_log(
        job_id,
        f"분류 결과: {classification.transaction_type} / "
        f"{classification.counterparty_type} / {classification.income_type}",
    )

    # ── Step 4: 부가세 검토 ──
    progress(65, "부가가치세 검토 중...")
    vat_results = await run_vat_review(genai_client, classification, contract)
    vat_pass = sum(1 for i in vat_results if i.result.value == "PASS")
    append_log(job_id, f"부가세 검토 완료: {vat_pass}/{len(vat_results)} Pass")

    # ── Step 5: 원천세 검토 ──
    progress(80, "원천징수세 검토 중...")
    wht_results = await run_wht_review(genai_client, classification, contract)
    wht_pass = sum(1 for i in wht_results if i.result.value == "PASS")
    append_log(job_id, f"원천세 검토 완료: {wht_pass}/{len(wht_results)} Pass")

    # ── Step 6: 보고서 생성 ──
    progress(95, "검토 보고서 생성 중...")
    report = generate_report(
        contract_id=contract_id,
        contract_title=contract_title,
        classification=classification,
        vat_results=vat_results,
        wht_results=wht_results,
    )

    append_log(
        job_id,
        f"최종 결과: 전체 {report.summary.total_items}항목 / "
        f"Pass {report.summary.pass_count} / Fail {report.summary.fail_count} / "
        f"Review {report.summary.review_needed_count} / 위험도 {report.summary.overall_risk.value}",
    )

    return report
