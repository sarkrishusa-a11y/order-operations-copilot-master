import asyncpg
from config import settings
from typing import Optional

class DBPool:
    _pool: Optional[asyncpg.Pool] = None

    @classmethod
    async def init(cls) -> asyncpg.Pool:
        if cls._pool is None:
            cls._pool = await asyncpg.create_pool(settings.DATABASE_URL)
        return cls._pool

    @classmethod
    def get(cls) -> asyncpg.Pool:
        if cls._pool is None:
            raise RuntimeError("DBPool not initialized. Call DBPool.init() first.")
        return cls._pool
