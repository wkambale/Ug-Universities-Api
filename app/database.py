from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


def build_engine_args(database_url: str) -> dict[str, Any]:
    """Build SQLAlchemy async engine arguments appropriate for the target backend."""
    args: dict[str, Any] = {"echo": False}
    if not database_url.startswith("sqlite"):
        args.update(
            {
                "pool_size": 5,
                "max_overflow": 10,
                "pool_pre_ping": True,
                "pool_recycle": 1800,
            }
        )
    return args


engine = create_async_engine(settings.DATABASE_URL, **build_engine_args(settings.DATABASE_URL))
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
