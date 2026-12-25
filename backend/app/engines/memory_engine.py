import uuid

from backend.app.database.db import get_connection

from backend.app.engines.privacy_engine import (
    scan_text
)


MAX_MEMORIES = 500
MAX_MEMORY_LENGTH = 1000

ALLOWED_CATEGORIES = {
    "general",
    "preference",
    "project",
    "learning",
    "personal"
}


class MemoryDisabledError(ValueError):
    pass


class MemorySensitiveError(ValueError):
    pass


class MemoryLimitError(ValueError):
    pass


def _read_status(conn):

    settings = conn.execute("""
        SELECT enabled
        FROM memory_settings
        WHERE id = 1
    """).fetchone()

    count = conn.execute("""
        SELECT COUNT(*)
        FROM memories
    """).fetchone()[0]

    return {
        "enabled": bool(settings["enabled"]),
        "total_memories": count,
        "max_memories": MAX_MEMORIES,
        "max_memory_length": MAX_MEMORY_LENGTH
    }


def get_memory_status():

    conn = get_connection()

    try:

        return _read_status(conn)

    finally:

        conn.close()


def set_memory_enabled(enabled: bool):

    if type(enabled) is not bool:
        raise ValueError("Memory setting must be a boolean.")

    conn = get_connection()

    try:

        conn.execute("""
            UPDATE memory_settings
            SET enabled = ?
            WHERE id = 1
        """, (int(enabled),))

        conn.commit()

        return _read_status(conn)

    finally:

        conn.close()


def save_memory(
    content: str,
    category: str = "general"
):

    if not isinstance(content, str):
        raise ValueError("Memory content must be text.")

    content = " ".join(content.split())

    if not content:
        raise ValueError("Memory content cannot be empty.")

    if len(content) > MAX_MEMORY_LENGTH:
        raise ValueError("Memory content is too long.")

    if category not in ALLOWED_CATEGORIES:
        raise ValueError("Unsupported memory category.")

    conn = get_connection()

    try:

        status = _read_status(conn)

        if not status["enabled"]:

            raise MemoryDisabledError(
                "Long-term memory is disabled."
            )

        privacy = scan_text(content)

        if privacy["total_detections"] > 0:

            raise MemorySensitiveError(
                "Memory contains sensitive information."
            )

        existing = conn.execute("""
            SELECT *
            FROM memories
        """).fetchall()

        for row in existing:

            if row["content"].casefold() == content.casefold():

                return {
                    "created": False,
                    "memory": dict(row)
                }

        if status["total_memories"] >= MAX_MEMORIES:

            raise MemoryLimitError(
                "Maximum saved memory limit reached."
            )

        memory_id = str(uuid.uuid4())

        conn.execute("""
            INSERT INTO memories (
                id,
                content,
                category
            )
            VALUES (?, ?, ?)
        """, (
            memory_id,
            content,
            category
        ))

        conn.commit()

        memory = conn.execute("""
            SELECT *
            FROM memories
            WHERE id = ?
        """, (memory_id,)).fetchone()

        return {
            "created": True,
            "memory": dict(memory)
        }

    finally:

        conn.close()


def list_memories():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM memories
            ORDER BY created_at DESC, id ASC
        """).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def delete_memory(memory_id: str):

    conn = get_connection()

    try:

        cursor = conn.execute("""
            DELETE FROM memories
            WHERE id = ?
        """, (memory_id,))

        deleted = cursor.rowcount > 0

        if deleted:
            conn.commit()

        return deleted

    finally:

        conn.close()