"""长期记忆实现：PostgreSQL 优先，缺依赖或连接失败自动退化到 SQLite。"""

import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS session_summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    user_id TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL,
    preferences TEXT NOT NULL DEFAULT '',
    closed_at TEXT NOT NULL
)
"""


class SQLiteLongTermMemory:
    """本地兜底：单文件归档会话摘要与用户偏好。"""

    name = "sqlite"

    def __init__(self, path: str = "var/memory.sqlite3") -> None:
        self._path = path

    def _connect(self) -> sqlite3.Connection:
        Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self._path)
        connection.execute(SCHEMA)
        return connection

    async def save(self, session_id: str, user_id: str, summary: str, preferences: str) -> None:
        connection = self._connect()
        try:
            with connection:
                connection.execute(
                    "INSERT INTO session_summaries (session_id, user_id, summary, preferences, closed_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (session_id, user_id, summary, preferences, datetime.now().isoformat(timespec="seconds")),
                )
        finally:
            connection.close()

    async def recall(self, user_id: str, limit: int = 5) -> list[dict]:
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT session_id, summary, preferences, closed_at FROM session_summaries"
                " WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        finally:
            connection.close()
        return [
            {"session_id": row[0], "summary": row[1], "preferences": row[2], "closed_at": row[3]}
            for row in rows
        ]


class PostgresLongTermMemory:
    """PostgreSQL 实现：每次调用建立短连接，避免长期持有连接池。"""

    name = "postgres"

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    @classmethod
    async def connect(cls, dsn: str) -> "PostgresLongTermMemory | None":
        try:
            import psycopg
        except ImportError:
            return None
        try:
            async with await psycopg.AsyncConnection.connect(dsn) as connection:
                await connection.execute(
                    "CREATE TABLE IF NOT EXISTS session_summaries ("
                    "id BIGSERIAL PRIMARY KEY, session_id TEXT NOT NULL, user_id TEXT NOT NULL DEFAULT '',"
                    "summary TEXT NOT NULL, preferences TEXT NOT NULL DEFAULT '', closed_at TEXT NOT NULL)"
                )
        except Exception:
            return None
        return cls(dsn)

    async def save(self, session_id: str, user_id: str, summary: str, preferences: str) -> None:
        import psycopg

        async with await psycopg.AsyncConnection.connect(self._dsn) as connection:
            await connection.execute(
                "INSERT INTO session_summaries (session_id, user_id, summary, preferences, closed_at)"
                " VALUES (%s, %s, %s, %s, %s)",
                (session_id, user_id, summary, preferences, datetime.now().isoformat(timespec="seconds")),
            )

    async def recall(self, user_id: str, limit: int = 5) -> list[dict]:
        import psycopg

        async with await psycopg.AsyncConnection.connect(self._dsn) as connection:
            cursor = await connection.execute(
                "SELECT session_id, summary, preferences, closed_at FROM session_summaries"
                " WHERE user_id = %s ORDER BY id DESC LIMIT %s",
                (user_id, limit),
            )
            rows = await cursor.fetchall()
        return [
            {"session_id": row[0], "summary": row[1], "preferences": row[2], "closed_at": row[3]}
            for row in rows
        ]
