from sqlalchemy.ext.asyncio import (
    AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine,
)
from config import settings
from database.models import Base
from utils.logger import logger

engine: AsyncEngine = create_async_engine(
    settings.database_url,
    echo=False,
    # Railway free PostgreSQL: max 5 connection.
    # Production plan: pool_size=10, max_overflow=20
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=1800,  # 30 daqiqa — Railway idle connection ni uzadi
    connect_args={
        "server_settings": {
            "application_name": "portalbot",
        }
    },
)

AsyncSessionFactory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("✅ DB jadvallari tayyor.")
    await _seed_defaults()


async def _seed_defaults() -> None:
    from database.crud import get_setting, set_setting
    async with AsyncSessionFactory() as s:
        if await get_setting(s, "bot_status") is None:
            await set_setting(s, "bot_status", "ON")
            logger.info("✅ bot_status = ON")


async def close_db() -> None:
    await engine.dispose()
    logger.info("🔒 DB engine yopildi.")
