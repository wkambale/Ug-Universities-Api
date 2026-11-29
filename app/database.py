from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine_args: dict[str, Any] = {"echo": False}
if not settings.DATABASE_URL.startswith("sqlite"):
    engine_args.update(
        {
            "pool_size": 5,
            "max_overflow": 10,
        }
    )

engine = create_async_engine(settings.DATABASE_URL, **engine_args)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
