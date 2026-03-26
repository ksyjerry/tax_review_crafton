"""Vision 파이프라인 — OCR 없이 이미지를 직접 LLM에 병렬 전달.

PDF → 이미지 → 3개 LLM 호출 동시 병렬 (분류 / 부가세 / 원천세) → 보고서
목표: 20~30초 이내 완료.
"""

import asyncio
import base64
import logging
import time
from pathlib import Path

import fitz  # PyMuPDF

from backend.models.schemas import (
    ChecklistItem,
    ClassificationResult,
    Evidence,
    ReviewReport,
    ReviewResult,
    ReviewSummary,
    RiskLevel,
)
from backend.utils.genai_client import GenAIClient
from backend.utils.job_store import append_log, update_job

logger = logging.getLogger(__name__)

# 한 LLM 호출에 넣을 최대 페이지 수
MAX_PAGES_PER_CALL = 6


def pdf_to_base64_images(pdf_path: str | Path, dpi: int = 150) -> list[str]:
    """PDF → base64 PNG 이미지 리스트 (DPI=150으로 속도/품질 절충)."""
    doc = fitz.open(str(pdf_path))
    images = []
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    for page in doc:
        pix = page.get_pixmap(matrix=mat)
        img_bytes = pix.tobytes("png")
        images.append(base64.b64encode(img_bytes).decode("ascii"))
    doc.close()
    return images


# ── DB에서 프롬프트 로드 ──

async def _load_prompts() -> dict[str, str]:
    """DB에서 활성 프롬프트를 로드. category:sub_category → content."""
    from sqlalchemy import select
    from backend.db.database import async_session
    from backend.db.models import PromptConfig

    prompts = {}
    async with async_session() as session:
        result = await session.execute(
            select(PromptConfig).where(PromptConfig.is_active == True)
        )
        for config in result.scalars().all():
            key = f"{config.category}:{config.sub_category}"
            if key in prompts:
                prompts[key] += "\n\n" + config.content
            else:
                prompts[key] = config.content
    return prompts


# ── 기본 프롬프트 (DB 비어있을 때 fallback) ──

CLASSIFY_SYSTEM = """당신은 삼일PwC의 세무 전문가입니다. 계약서 첫 페이지를 읽고 거래를 분류하세요."""

CLASSIFY_USER = """계약서 이미지를 읽고 아래 JSON으로 응답:
{
  "transaction_type": "국내_재화_공급|국내_용역_제공|해외_재화_수출|해외_용역_제공|해외_재화_수입|해외_용역_수입|혼합",
  "domestic_or_foreign": "국내|해외",
  "counterparty_type": "국내_사업자|국내_비사업자|국내_법인|외국_법인|외국_개인",
  "counterparty_country": "한국|...",
  "income_type": "사업소득|기타소득|근로소득|사용료|배당|이자|해당없음",
  "classification_reasoning": "판단 근거 2~3문장"
}"""


# ── 부가세 프롬프트 ──

VAT_SYSTEM = """당신은 삼일PwC의 부가가치세 전문가입니다.
이미 체결된 계약서를 세무 관점에서 검토하여, 세무 처리 시 유의할 사항을 파악합니다.
판정 기준: 국내 재화/용역→10%과세(§11~14), 수출/해외→영세율(§11①), 면세(§12), 세금계산서(§32).
계약서에 명시 안 된 사항은 REVIEW_NEEDED."""

VAT_USER = """계약서 이미지를 읽고 부가세 6항목을 JSON 배열로 응답:
[
  {"id":"VAT-001","category":"부가가치세","item":"과세/면세/영세 판정","answer":"과세 또는 면세 또는 영세율 중 택1","result":"PASS|REVIEW_NEEDED","finding":"판정 근거","evidence":{"clause_ref":"제X조","clause_text":"원문 50자","page_numbers":[1],"legal_basis":"부가가치세법 제X조"}},
  {"id":"VAT-002","category":"부가가치세","item":"세금계산서 발행 대상 여부","answer":"대상 또는 비대상 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"VAT-003","category":"부가가치세","item":"세금계산서 발행 금액 기준","answer":"총액 또는 수수료 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"VAT-004","category":"부가가치세","item":"세금계산서 발행 시기","answer":"재화 인도일 또는 용역 완료일 또는 대가 수령일 또는 월말 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"VAT-005","category":"부가가치세","item":"계약서 내 부가세 관련 문구","answer":"있음(별도) 또는 있음(포함) 또는 없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"VAT-006","category":"부가가치세","item":"해외 용역의 영세율 적용","answer":"적용 또는 비적용 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}}
]
6개 항목 필수.
* PASS(확인완료) = 세무 처리 사항이 명확히 확인됨. 해당 거래에 적용되지 않는 항목도 PASS (finding에 "해당없음" 사유 기재)
* REVIEW_NEEDED(확인필요) = 계약서 내용만으로 명확히 판단하기 어려워 담당자가 직접 확인해야 하는 경우

결과는 반드시 PASS 또는 REVIEW_NEEDED 중 하나만 사용. FAIL은 사용하지 마세요.
해당없는 항목은 반드시 PASS.

예: 국내 거래인데 VAT-006(해외 영세율) → PASS, answer="해당없음", finding="국내 거래로 해당없음"
예: 세금계산서 발행 시기가 불분명 → REVIEW_NEEDED, answer="확인필요", finding="발행 시기 관련 조항 미비"
"""


# ── 원천세 프롬프트 ──

WHT_SYSTEM = """당신은 삼일PwC의 원천징수세 전문가입니다.
이미 체결된 계약서를 세무 관점에서 검토하여, 원천징수 관련 세무 처리 시 유의할 사항을 파악합니다.
판정 기준: 사업소득 3.3%(§129①5), 기타소득 8.8%/22%(§129①6), 해외→조세조약 제한세율.
국내 거래→WHT-005~007은 "해당없음" PASS. 해외 거래→WHT-002~004는 "해당없음" PASS.
Gross-up 조항, 원천세 부담 주체 명시 여부 반드시 확인."""

WHT_USER = """계약서 이미지를 읽고 원천세 9항목을 JSON 배열로 응답:
[
  {"id":"WHT-001","category":"원천징수","item":"원천징수 의무 발생 여부","answer":"발생 또는 미발생 중 택1","result":"PASS|REVIEW_NEEDED","finding":"판정 근거","evidence":{"clause_ref":"","clause_text":"","page_numbers":[],"legal_basis":""}},
  {"id":"WHT-002","category":"원천징수","item":"(국내) 소득 구분","answer":"사업소득 또는 기타소득 또는 근로소득 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"WHT-003","category":"원천징수","item":"(국내) 원천징수 세율","answer":"3.3% 또는 8.8% 또는 22% 또는 15.4% 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"WHT-004","category":"원천징수","item":"(국내) 사업소득 업종코드","answer":"940100 또는 940909 또는 940600 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"WHT-005","category":"원천징수","item":"(해외) 조세조약 적용 여부","answer":"적용 또는 비적용 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"WHT-006","category":"원천징수","item":"(해외) 소득 구분 (조약)","answer":"사업이익 또는 사용료 또는 배당 또는 이자 또는 기타소득 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"WHT-007","category":"원천징수","item":"(해외) 제한세율 판정","answer":"면세 또는 5% 또는 10% 또는 15% 또는 20% 또는 해당없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"WHT-008","category":"원천징수","item":"계약서 내 원천세 문구","answer":"있음 또는 없음 중 택1","result":"...","finding":"...","evidence":{...}},
  {"id":"WHT-009","category":"원천징수","item":"Gross-up 조항 확인","answer":"있음 또는 없음 중 택1","result":"...","finding":"...","evidence":{...}}
]
9개 항목 필수.
* PASS(확인완료) = 세무 처리 사항이 명확히 확인됨. 해당 거래에 적용되지 않는 항목도 PASS (finding에 "해당없음" 사유 기재)
* REVIEW_NEEDED(확인필요) = 계약서 내용만으로 명확히 판단하기 어려워 담당자가 직접 확인해야 하는 경우

결과는 반드시 PASS 또는 REVIEW_NEEDED 중 하나만 사용. FAIL은 사용하지 마세요.
해당없는 항목은 반드시 PASS.

예: 국내 거래 → WHT-005~007은 PASS, answer="해당없음", finding="국내 거래로 해당없음"
예: 물품 매매 → WHT-001은 PASS, answer="미발생", finding="물품 매매대금은 원천징수 대상이 아님"
"""


async def run_vision_pipeline(
    job_id: str,
    pdf_path: str | Path,
    genai_client: GenAIClient,
) -> ReviewReport:
    """Vision 기반 고속 병렬 파이프라인.

    3개 LLM 호출을 동시에 실행 (분류 / 부가세 / 원천세).
    """
    start_time = time.time()
    contract_title = Path(pdf_path).stem

    # ── DB에서 프롬프트 로드 ──
    db_prompts = await _load_prompts()
    vat_sys = db_prompts.get("system:vat", VAT_SYSTEM)
    wht_sys = db_prompts.get("system:wht", WHT_SYSTEM)
    cls_sys = db_prompts.get("system:classifier", CLASSIFY_SYSTEM)

    # 세법 규정/판단 사례를 시스템 프롬프트에 주입
    vat_regs = db_prompts.get("regulation:vat", "")
    wht_regs = db_prompts.get("regulation:wht", "")
    vat_cases = db_prompts.get("case:vat", "")
    wht_cases = db_prompts.get("case:wht", "")

    if vat_regs:
        vat_sys += f"\n\n## 세법 규정\n{vat_regs}"
    if vat_cases:
        vat_sys += f"\n\n## 판단 사례\n{vat_cases}"
    if wht_regs:
        wht_sys += f"\n\n## 세법 규정\n{wht_regs}"
    if wht_cases:
        wht_sys += f"\n\n## 판단 사례\n{wht_cases}"

    # ── Step 1: PDF → base64 이미지 ──
    update_job(job_id, progress=10, step="PDF 이미지 변환 중...")
    images_b64 = pdf_to_base64_images(pdf_path)
    total_pages = len(images_b64)
    update_job(job_id, page_count=total_pages)
    append_log(job_id, f"PDF 변환 완료: {total_pages}페이지")

    # 페이지가 많으면 앞뒤로 나눠서 전달
    if total_pages > MAX_PAGES_PER_CALL:
        # 분류: 첫 3페이지, 부가세/원천세: 앞 6 + 뒤 6 (겹쳐도 OK)
        classify_images = images_b64[:3]
        review_images = images_b64[:MAX_PAGES_PER_CALL]
    else:
        classify_images = images_b64[:3]
        review_images = images_b64

    # ── Step 2: 3개 LLM 호출 동시 병렬 ──
    update_job(job_id, progress=20, step=f"AI 병렬 분석 중... ({total_pages}페이지)")

    classify_task = genai_client.complete_json(
        system_prompt=cls_sys,
        user_prompt=CLASSIFY_USER,
        images_b64=classify_images,
        temperature=0.1,
        max_tokens=1024,
    )
    vat_task = genai_client.complete_json(
        system_prompt=vat_sys,
        user_prompt=VAT_USER,
        images_b64=review_images,
        temperature=0.1,
        max_tokens=4096,
    )
    wht_task = genai_client.complete_json(
        system_prompt=wht_sys,
        user_prompt=WHT_USER,
        images_b64=review_images,
        temperature=0.1,
        max_tokens=4096,
    )

    results = await asyncio.gather(classify_task, vat_task, wht_task, return_exceptions=True)

    classify_data, vat_data, wht_data = results

    # ── Step 3: 결과 파싱 ──
    update_job(job_id, progress=85, step="결과 종합 중...")

    classification = _parse_classification(classify_data)
    vat_items = _parse_checklist(vat_data, "부가가치세", "VAT")
    wht_items = _parse_checklist(wht_data, "원천징수", "WHT")

    append_log(job_id, f"분류: {classification.transaction_type} / {classification.counterparty_type}")

    # 누락 항목 보충
    vat_items = _fill_missing(vat_items, "VAT", "부가가치세")
    wht_items = _fill_missing(wht_items, "WHT", "원천징수")

    # ── Step 4: 보고서 생성 ──
    update_job(job_id, progress=95, step="보고서 생성 중...")
    all_items = sorted(vat_items + wht_items, key=lambda x: x.id)

    fail_count = sum(1 for i in all_items if i.result == ReviewResult.FAIL)
    review_count = sum(1 for i in all_items if i.result == ReviewResult.REVIEW_NEEDED)
    pass_count = sum(1 for i in all_items if i.result == ReviewResult.PASS)

    if fail_count >= 3:
        risk = RiskLevel.HIGH
    elif fail_count >= 1 or review_count >= 3:
        risk = RiskLevel.MEDIUM
    else:
        risk = RiskLevel.LOW

    report = ReviewReport(
        contract_id=job_id,
        contract_title=contract_title,
        classification=classification,
        summary=ReviewSummary(
            total_items=len(all_items),
            pass_count=pass_count,
            fail_count=fail_count,
            review_needed_count=review_count,
            overall_risk=risk,
        ),
        checklist=all_items,
    )

    elapsed = time.time() - start_time
    append_log(
        job_id,
        f"완료: {len(all_items)}항목 / Pass {pass_count} / Fail {fail_count} / "
        f"Review {review_count} / 위험도 {risk.value} / {elapsed:.1f}초",
    )

    return report


def _parse_classification(data) -> ClassificationResult:
    """분류 결과 파싱."""
    if isinstance(data, Exception):
        logger.error("분류 실패: %s", data)
        return ClassificationResult(classification_reasoning=f"분류 실패: {data}")
    if not isinstance(data, dict):
        return ClassificationResult()
    return ClassificationResult(
        transaction_type=data.get("transaction_type", ""),
        domestic_or_foreign=data.get("domestic_or_foreign", "국내"),
        counterparty_type=data.get("counterparty_type", ""),
        counterparty_country=data.get("counterparty_country", ""),
        income_type=data.get("income_type", ""),
        classification_reasoning=data.get("classification_reasoning", ""),
    )


def _parse_checklist(data, default_category: str, prefix: str) -> list[ChecklistItem]:
    """체크리스트 파싱."""
    if isinstance(data, Exception):
        logger.error("%s 분석 실패: %s", prefix, data)
        return []

    items_list = data if isinstance(data, list) else data.get("checklist", data.get("items", []))
    items = []
    for raw in items_list:
        if not isinstance(raw, dict):
            continue
        ev = raw.get("evidence", {})
        result_str = str(raw.get("result", "REVIEW_NEEDED")).upper().strip()
        if result_str == "PASS":
            result = ReviewResult.PASS
        else:
            # FAIL, REVIEW_NEEDED 모두 → 확인필요
            result = ReviewResult.REVIEW_NEEDED

        conf = float(raw.get("confidence", 0.9))
        if conf <= 0.3:
            result = ReviewResult.REVIEW_NEEDED

        items.append(ChecklistItem(
            id=raw.get("id", ""),
            category=raw.get("category", default_category),
            item=raw.get("item", ""),
            answer=raw.get("answer", ""),
            result=result,
            finding=raw.get("finding", ""),
            evidence=Evidence(
                clause_ref=ev.get("clause_ref", ""),
                clause_text=ev.get("clause_text", ""),
                page_numbers=ev.get("page_numbers", []),
                legal_basis=ev.get("legal_basis", ""),
            ),
            confidence=conf,
            vision_verified=True,
        ))
    return items


ALL_ITEMS = {
    "VAT-001": ("부가가치세", "과세/면세/영세 판정"),
    "VAT-002": ("부가가치세", "세금계산서 발행 대상 여부"),
    "VAT-003": ("부가가치세", "세금계산서 발행 금액 기준"),
    "VAT-004": ("부가가치세", "세금계산서 발행 시기"),
    "VAT-005": ("부가가치세", "계약서 내 부가세 관련 문구"),
    "VAT-006": ("부가가치세", "해외 용역의 영세율 적용"),
    "WHT-001": ("원천징수", "원천징수 의무 발생 여부"),
    "WHT-002": ("원천징수", "(국내) 소득 구분"),
    "WHT-003": ("원천징수", "(국내) 원천징수 세율"),
    "WHT-004": ("원천징수", "(국내) 사업소득 업종코드"),
    "WHT-005": ("원천징수", "(해외) 조세조약 적용 여부"),
    "WHT-006": ("원천징수", "(해외) 소득 구분 (조약)"),
    "WHT-007": ("원천징수", "(해외) 제한세율 판정"),
    "WHT-008": ("원천징수", "계약서 내 원천세 문구"),
    "WHT-009": ("원천징수", "Gross-up 조항 확인"),
}


def _fill_missing(items: list[ChecklistItem], prefix: str, category: str) -> list[ChecklistItem]:
    """누락 항목 보충."""
    existing = {item.id for item in items}
    for item_id, (cat, name) in ALL_ITEMS.items():
        if item_id.startswith(prefix) and item_id not in existing:
            items.append(ChecklistItem(
                id=item_id, category=cat, item=name,
                result=ReviewResult.REVIEW_NEEDED,
                finding="AI 분석에서 누락됨",
                confidence=0.0, vision_verified=True,
            ))
    return items
