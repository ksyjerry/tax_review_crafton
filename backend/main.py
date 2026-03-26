"""삼일 Tax AI — FastAPI 애플리케이션."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.prompts import router as prompts_router, seed_default_prompts
from backend.api.reviews import router as reviews_router
from backend.api.upload import router as upload_router
from backend.config import settings
from backend.db.database import close_db, init_db
from backend.utils.genai_client import GenAIClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """앱 시작/종료 시 GenAI 클라이언트 관리."""
    logger.info("삼일 Tax AI 시작")
    logger.info("GenAI Gateway: %s", settings.GENAI_BASE_URL)
    logger.info("모델: %s", settings.GENAI_MODEL)

    app.state.genai_client = GenAIClient(
        base_url=settings.GENAI_BASE_URL,
        api_key=settings.GENAI_API_KEY,
        model=settings.GENAI_MODEL,
    )

    # DB 테이블 생성 + 기본 프롬프트 시딩
    await init_db()
    await seed_default_prompts()
    logger.info("DB 초기화 완료")

    yield

    await app.state.genai_client.close()
    await close_db()
    logger.info("삼일 Tax AI 종료")


app = FastAPI(
    title="삼일 Tax AI",
    description="계약서 세무 검토 자동화 API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router, prefix="/api")
app.include_router(reviews_router, prefix="/api")
app.include_router(prompts_router, prefix="/api")


@app.get("/health")
async def health_check():
    """헬스 체크."""
    return {"status": "ok", "service": "삼일 Tax AI"}
