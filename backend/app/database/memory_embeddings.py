from backend.app.database.embeddings import (
    pack_vector,
    unpack_vector,
    INDEX_VERSION
)

from backend.app.engines.embedding_engine import (
    EMBEDDING_MODEL
)


def init_memory_embeddings(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS memory_embeddings (
            memory_id TEXT PRIMARY KEY,
            model TEXT NOT NULL,
            index_version TEXT NOT NULL,
            vector BLOB NOT NULL
                CHECK(length(vector) = 1536),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (memory_id)
                REFERENCES memories(id)
                ON DELETE CASCADE
        )
    """)


def memory_embedding_table_exists(conn):

    row = conn.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name = 'memory_embeddings'
    """).fetchone()

    return row is not None


def save_memory_embedding(
    conn,
    memory_id: str,
    vector: list[float]
):

    conn.execute("""
        INSERT INTO memory_embeddings (
            memory_id,
            model,
            index_version,
            vector
        )

        VALUES (?, ?, ?, ?)

        ON CONFLICT(memory_id) DO UPDATE SET
            model = excluded.model,
            index_version = excluded.index_version,
            vector = excluded.vector,
            created_at = CURRENT_TIMESTAMP

    """, (
        memory_id,
        EMBEDDING_MODEL,
        INDEX_VERSION,
        pack_vector(vector)
    ))


def get_memory_embedding(
    conn,
    memory_id: str
):

    if not memory_embedding_table_exists(conn):
        return None

    row = conn.execute("""
        SELECT vector
        FROM memory_embeddings

        WHERE memory_id = ?
          AND model = ?
          AND index_version = ?

    """, (
        memory_id,
        EMBEDDING_MODEL,
        INDEX_VERSION
    )).fetchone()

    if row is None:
        return None

    return unpack_vector(row[0])