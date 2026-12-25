import math
import struct

from backend.app.engines.embedding_engine import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSIONS
)


INDEX_VERSION = "minilm-pooled-v1"

VECTOR_FORMAT = struct.Struct(
    f"<{EMBEDDING_DIMENSIONS}f"
)


def init_embeddings(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS document_embeddings (
            chunk_id INTEGER PRIMARY KEY,
            model TEXT NOT NULL,
            index_version TEXT NOT NULL,
            vector BLOB NOT NULL
                CHECK(length(vector) = 1536),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (chunk_id)
                REFERENCES document_chunks(id)
                ON DELETE CASCADE
        )
    """)


def pack_vector(vector: list[float]) -> bytes:

    if len(vector) != EMBEDDING_DIMENSIONS:
        raise ValueError("Invalid embedding dimensions.")

    if not all(math.isfinite(value) for value in vector):
        raise ValueError("Invalid embedding values.")

    if not any(vector):
        raise ValueError("Zero-length embedding.")

    return VECTOR_FORMAT.pack(*vector)


def unpack_vector(data: bytes) -> list[float]:

    if len(data) != VECTOR_FORMAT.size:
        raise ValueError("Invalid stored embedding size.")

    vector = list(VECTOR_FORMAT.unpack(data))

    if not all(math.isfinite(value) for value in vector):
        raise ValueError("Invalid stored embedding values.")

    if not any(vector):
        raise ValueError("Zero-length embedding.")

    return vector


def save_embedding(
    conn,
    chunk_id: int,
    vector: list[float]
):

    conn.execute("""
        INSERT INTO document_embeddings (
            chunk_id,
            model,
            index_version,
            vector
        )
        VALUES (?, ?, ?, ?)

        ON CONFLICT(chunk_id) DO UPDATE SET
            model = excluded.model,
            index_version = excluded.index_version,
            vector = excluded.vector,
            created_at = CURRENT_TIMESTAMP
    """, (
        chunk_id,
        EMBEDDING_MODEL,
        INDEX_VERSION,
        pack_vector(vector)
    ))


def get_embedding(conn, chunk_id: int):

    row = conn.execute("""
        SELECT vector
        FROM document_embeddings
        WHERE chunk_id = ?
          AND model = ?
          AND index_version = ?
    """, (
        chunk_id,
        EMBEDDING_MODEL,
        INDEX_VERSION
    )).fetchone()

    if row is None:
        return None

    return unpack_vector(row[0])