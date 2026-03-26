"""DB 연결 관리 — SQLAlchemy async engine + session."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from backend.config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    """FastAPI Depends용 DB 세션 생성기."""
    async with async_session() as session:
        yield session


async def init_db():
    """테이블 생성 (개발용, 프로덕션에서는 Alembic 사용)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db():
    """엔진 종료."""
    await engine.dispose()
