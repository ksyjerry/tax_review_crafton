"""비동기 작업 상태 관리 (인메모리).

fs_recon의 job_store.py 패턴을 따른다.
파일럿 단계에서는 인메모리 dict 사용, 프로덕션에서는 Redis/PostgreSQL 전환.
"""

import logging
import time
from datetime import datetime
from typing import Literal

from backend.config import settings

logger = logging.getLogger(__name__)

JobStatus = Literal["processing", "completed", "failed"]

# 인메모리 저장소
_store: dict[str, dict] = {}
MAX_LOGS = 200


def create_job(
    job_id: str,
    contract_filename: str = "",
    email: str = "",
) -> dict:
    """새 작업 레코드 생성."""
    job = {
        "job_id": job_id,
        "status": "processing",
        "progress": 0,
        "step": "초기화 중...",
        "error": None,
        "output_path": None,
        "review_report": None,
        "contract_filename": contract_filename,
        "page_count": 0,
        "created_at": time.time(),
        "logs": [],
        "email": email.strip().lower(),
    }
    _store[job_id] = job
    return job


def get_job(job_id: str) -> dict | None:
    """작업 조회."""
    return _store.get(job_id)


def update_job(job_id: str, **kwargs) -> None:
    """작업 필드 업데이트. step 변경 시 자동 로깅."""
    if job_id not in _store:
        logger.warning("update_job: job_id=%s not found", job_id)
        return
    if "step" in kwargs and kwargs["step"]:
        append_log(job_id, kwargs["step"])
    _store[job_id].update(kwargs)


def append_log(job_id: str, msg: str) -> None:
    """타임스탬프 포함 로그 추가."""
    if job_id not in _store:
        return
    entry = {"time": datetime.now().strftime("%H:%M:%S"), "msg": msg}
    logs: list = _store[job_id].setdefault("logs", [])
    logs.append(entry)
    if len(logs) > MAX_LOGS:
        _store[job_id]["logs"] = logs[-MAX_LOGS:]


def complete_job(job_id: str, output_path: str, review_report: dict | None = None) -> None:
    """작업 완료 처리."""
    append_log(job_id, "검토 완료 — 결과를 확인하세요")
    update_job(
        job_id,
        status="completed",
        progress=100,
        step="완료",
        output_path=output_path,
        review_report=review_report,
    )


def fail_job(job_id: str, error: str) -> None:
    """작업 실패 처리."""
    append_log(job_id, f"오류: {error}")
    update_job(job_id, status="failed", error=error, step="오류 발생")


def get_all_completed_jobs() -> list[dict]:
    """완료된 모든 작업 목록 (최신순)."""
    return sorted(
        [j for j in _store.values() if j["status"] == "completed"],
        key=lambda j: j.get("created_at", 0),
        reverse=True,
    )


def cleanup_expired_jobs() -> int:
    """만료된 작업 삭제."""
    ttl_sec = settings.JOB_TTL_MINUTES * 60
    now = time.time()
    expired = [
        jid
        for jid, job in list(_store.items())
        if now - job.get("created_at", now) > ttl_sec
    ]
    for jid in expired:
        del _store[jid]
    if expired:
        logger.info("Cleaned %d expired jobs", len(expired))
    return len(expired)
