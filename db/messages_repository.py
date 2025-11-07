from typing import List, Dict
from db.pool import DBPool


class MessageRepository:
    def __init__(self):
        self.pool = None

    async def init(self) -> None:
        self.pool = await DBPool.init()
        # create table if not exists
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_messages (
                    id SERIAL PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                """
            )

    async def create_message(
        self, user_id: str, session_id: str, role: str, content: str
    ) -> None:
        pool = self.pool or DBPool.get()
        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO conversation_messages (user_id, session_id, role, content) VALUES ($1, $2, $3, $4)",
                user_id,
                session_id,
                role,
                content,
            )

    async def get_history(
        self, user_id: str, session_id: str, limit: int = 20
    ) -> List[Dict]:
        pool = self.pool or DBPool.get()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT role, content, created_at FROM conversation_messages WHERE user_id=$1 AND session_id=$2 ORDER BY created_at DESC LIMIT $3",
                user_id,
                session_id,
                limit,
            )
        return [dict(row) for row in reversed(rows)]


# Global repository instance
message_repo = MessageRepository()
