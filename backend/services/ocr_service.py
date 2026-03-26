"""OCR 서비스 — PDF를 이미지로 변환 후 Surya OCR로 텍스트 추출.

MPS(Apple Metal) 가속을 활용하며, asyncio.to_thread로 비동기 래핑.
"""

import asyncio
import io
import logging
import re
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image

from backend.config import settings
from backend.models.schemas import OCRLine, OCRResult

logger = logging.getLogger(__name__)

# Surya 모델 싱글톤 (lazy loading)
_rec_predictor = None
_det_predictor = None


def _get_predictors():
    """Surya Detection + Recognition predictor를 lazy load.

    surya 0.17: RecognitionPredictor(foundation_predictor)
                DetectionPredictor(checkpoint, device, dtype)
    """
    global _rec_predictor, _det_predictor
    if _rec_predictor is None:
        logger.info("Surya 모델 로딩 중 (첫 호출 시 모델 다운로드)...")
        from surya.detection import DetectionPredictor
        from surya.recognition import FoundationPredictor, RecognitionPredictor

        _det_predictor = DetectionPredictor()
        foundation = FoundationPredictor()
        _rec_predictor = RecognitionPredictor(foundation)
        logger.info("Surya 모델 로딩 완료")
    return _rec_predictor, _det_predictor


def pdf_to_images(pdf_path: str | Path, dpi: int | None = None) -> list[tuple[int, bytes, int, int]]:
    """PDF의 각 페이지를 PNG 이미지로 변환.

    Returns:
        list of (page_number, image_bytes, width, height)
    """
    dpi = dpi or settings.OCR_DPI
    doc = fitz.open(str(pdf_path))
    pages = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        img_bytes = pix.tobytes("png")
        pages.append((page_num + 1, img_bytes, pix.width, pix.height))
    doc.close()
    logger.info("PDF → %d페이지 이미지 변환 완료 (DPI=%d)", len(pages), dpi)
    return pages


def _detect_table_layout(lines: list[OCRLine]) -> bool:
    """OCR 라인의 x좌표 분포로 테이블 여부 감지."""
    if len(lines) < 3:
        return False
    x_starts = [l.bbox[0] for l in lines if len(l.bbox) >= 4]
    if len(x_starts) < 3:
        return False
    # x좌표를 클러스터링하여 3개 이상 열이면 테이블
    x_starts.sort()
    clusters = 1
    for i in range(1, len(x_starts)):
        if x_starts[i] - x_starts[i - 1] > 50:
            clusters += 1
    return clusters >= 3


def _detect_amounts(lines: list[OCRLine]) -> bool:
    """금액/세율 패턴 감지."""
    amount_pattern = re.compile(
        r"(\d{1,3}(,\d{3})*(\.\d+)?)\s*(원|달러|USD|KRW|EUR|%)|"
        r"(₩|\$|€)\s*\d+"
    )
    return any(amount_pattern.search(line.text) for line in lines)


def _run_ocr_sync(page_images: list[tuple[int, bytes, int, int]]) -> list[OCRResult]:
    """동기 OCR 실행 (Surya 0.17+).

    surya 0.17 API: RecognitionPredictor(images, det_predictor=...) 형태로 호출.
    """
    rec_predictor, det_predictor = _get_predictors()

    # PIL 이미지로 변환
    pil_images = []
    for _, img_bytes, _, _ in page_images:
        pil_images.append(Image.open(io.BytesIO(img_bytes)).convert("RGB"))

    results = []
    batch_size = settings.OCR_BATCH_SIZE

    for batch_start in range(0, len(pil_images), batch_size):
        batch_end = min(batch_start + batch_size, len(pil_images))
        batch_imgs = pil_images[batch_start:batch_end]
        batch_page_info = page_images[batch_start:batch_end]

        logger.info(
            "OCR 배치 처리 중: 페이지 %d~%d / %d",
            batch_page_info[0][0],
            batch_page_info[-1][0],
            len(page_images),
        )

        # surya 0.17: RecognitionPredictor.__call__(images, det_predictor=...)
        ocr_results = rec_predictor(
            batch_imgs,
            det_predictor=det_predictor,
            recognition_batch_size=batch_size,
        )

        for (page_num, _, _, _), ocr_result in zip(batch_page_info, ocr_results):
            lines = []
            text_lines = getattr(ocr_result, "text_lines", [])
            for text_line in text_lines:
                bbox = []
                if hasattr(text_line, "bbox") and text_line.bbox:
                    raw_bbox = text_line.bbox
                    bbox = list(raw_bbox) if not isinstance(raw_bbox, list) else raw_bbox
                elif hasattr(text_line, "polygon") and text_line.polygon:
                    xs = [p[0] for p in text_line.polygon]
                    ys = [p[1] for p in text_line.polygon]
                    bbox = [min(xs), min(ys), max(xs), max(ys)]

                conf = getattr(text_line, "confidence", 0.9)
                text = getattr(text_line, "text", "")
                if text.strip():
                    lines.append(OCRLine(
                        text=text,
                        confidence=conf,
                        bbox=bbox,
                    ))

            full_text = "\n".join(l.text for l in lines)
            avg_conf = sum(l.confidence for l in lines) / len(lines) if lines else 0.0

            results.append(OCRResult(
                page_number=page_num,
                lines=lines,
                full_text=full_text,
                avg_confidence=avg_conf,
                has_table=_detect_table_layout(lines),
                has_amount=_detect_amounts(lines),
            ))

    return results


async def ocr_pdf(
    pdf_path: str | Path,
    progress_callback=None,
) -> list[OCRResult]:
    """PDF를 OCR 처리하여 페이지별 텍스트 추출 (비동기).

    Args:
        pdf_path: PDF 파일 경로
        progress_callback: 진행률 콜백 (percent, message) -> None
    """
    # 1단계: PDF → 이미지
    if progress_callback:
        progress_callback(5, "PDF → 이미지 변환 중...")
    page_images = await asyncio.to_thread(pdf_to_images, pdf_path)

    if progress_callback:
        progress_callback(10, f"OCR 처리 중... ({len(page_images)}페이지)")

    # 2단계: Surya OCR
    results = await asyncio.to_thread(_run_ocr_sync, page_images)

    if progress_callback:
        avg_conf = sum(r.avg_confidence for r in results) / len(results) if results else 0
        progress_callback(
            40,
            f"OCR 완료: {len(results)}페이지, 평균 신뢰도 {avg_conf:.1%}",
        )

    return results
