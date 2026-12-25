from backend.app.database.db import (
    get_connection
)

from backend.app.database.memory_embeddings import (
    init_memory_embeddings,
    memory_embedding_table_exists,
    save_memory_embedding,
    INDEX_VERSION
)

from backend.app.engines.embedding_engine import (
    embed_document_chunk,
    EMBEDDING_MODEL
)

from backend.app.engines.memory_engine import (
    MemoryDisabledError
)


def memory_enabled(conn):

    row = conn.execute("""
        SELECT enabled
        FROM memory_settings
        WHERE id = 1
    """).fetchone()

    return row is not None and bool(row[0])


def calculate_memory_index_status(conn):

    total = conn.execute("""
        SELECT COUNT(*)
        FROM memories
    """).fetchone()[0]

    indexed = 0

    if memory_embedding_table_exists(conn):

        indexed = conn.execute("""
            SELECT COUNT(*)

            FROM memory_embeddings e

            JOIN memories m
                ON m.id = e.memory_id

            WHERE e.model = ?
              AND e.index_version = ?

        """, (
            EMBEDDING_MODEL,
            INDEX_VERSION
        )).fetchone()[0]

    pending = total - indexed

    progress = (
        round(indexed / total * 100, 2)
        if total > 0
        else 100.0
    )

    return {
        "enabled": memory_enabled(conn),
        "model": EMBEDDING_MODEL,
        "index_version": INDEX_VERSION,
        "total_memories": total,
        "indexed_memories": indexed,
        "pending_memories": pending,
        "progress_percent": progress,
        "complete": pending == 0
    }


def get_memory_index_status():

    conn = get_connection()

    try:

        return calculate_memory_index_status(conn)

    finally:

        conn.close()


def index_memory_embeddings(limit: int = 2):

    if type(limit) is not int or not 1 <= limit <= 3:

        raise ValueError(
            "Invalid memory indexing batch size."
        )

    conn = get_connection()

    try:

        if not memory_enabled(conn):

            raise MemoryDisabledError(
                "Long-term memory is disabled."
            )

        needs_schema = (
            not memory_embedding_table_exists(conn)
        )

        init_memory_embeddings(conn)

        memories = conn.execute("""
            SELECT
                m.id,
                m.content

            FROM memories m

            LEFT JOIN memory_embeddings e
                ON m.id = e.memory_id
                AND e.model = ?
                AND e.index_version = ?

            WHERE e.memory_id IS NULL

            ORDER BY m.created_at ASC, m.id ASC

            LIMIT ?

        """, (
            EMBEDDING_MODEL,
            INDEX_VERSION,
            limit
        )).fetchall()

        processed = 0

        for memory in memories:

            vector = embed_document_chunk(
                memory["content"]
            )

            save_memory_embedding(
                conn,
                memory["id"],
                vector
            )

            processed += 1

        if processed > 0 or needs_schema:

            conn.commit()

        return {
            "processed_memories": processed,
            **calculate_memory_index_status(conn)
        }

    except Exception:

        conn.rollback()

        raise

    finally:

        conn.close()