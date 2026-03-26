"""삼일 Tax AI — 환경 설정."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """환경 변수 기반 설정. .env 파일에서 자동 로드."""

    # PwC GenAI Gateway
    GENAI_BASE_URL: str = "https://genai-sharedservice-americas.pwcinternal.com"
    GENAI_API_KEY: str = Field(default="", validation_alias="PwC_LLM_API_KEY")
    GENAI_MODEL: str = Field(
        default="bedrock.anthropic.claude-sonnet-4-6",
        validation_alias="PwC_LLM_MODEL",
    )

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:3edc1qaz@localhost:5432/tax_review"
    DATABASE_URL_SYNC: str = "postgresql+psycopg2://postgres:3edc1qaz@localhost:5432/tax_review"

    # OCR 설정
    OCR_BATCH_SIZE: int = 4
    OCR_DPI: int = 300
    OCR_CONFIDENCE_THRESHOLD: float = 0.85
    MAX_VISION_PAGES: int = 30

    # 파일 처리
    MAX_FILE_SIZE_MB: int = 50
    TEMP_DIR: str = "./temp"
    JOB_TTL_MINUTES: int = 60

    model_config = {
        "env_file": [".env", "backend/.env"],
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def uploads_dir(self) -> Path:
        return Path(self.TEMP_DIR) / "uploads"

    @property
    def outputs_dir(self) -> Path:
        return Path(self.TEMP_DIR) / "outputs"


settings = Settings()

# 디렉토리 자동 생성
settings.uploads_dir.mkdir(parents=True, exist_ok=True)
settings.outputs_dir.mkdir(parents=True, exist_ok=True)
