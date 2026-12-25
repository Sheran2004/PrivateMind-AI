from fastapi import HTTPException

from backend.app.database.db import get_connection

from backend.app.database.embeddings import (
    init_embeddings,
    save_embedding,
    INDEX_VERSION
)

from backend.app.engines.embedding_engine import (
    embed_document_chunk,
    EMBEDDING_MODEL
)


def table_exists(conn):

    row = conn.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name = 'document_embeddings'
    """).fetchone()

    return row is not None


def validate_document(conn, document_id):

    if document_id is None:
        return

    document = conn.execute("""
        SELECT id FROM documents
        WHERE id = ?
    """, (document_id,)).fetchone()

    if document is None:

        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )


def calculate_index_status(conn, document_id=None):

    total_sql = """
        SELECT COUNT(*)
        FROM document_chunks c
    """

    parameters = []

    if document_id is not None:

        total_sql += " WHERE c.document_id = ?"

        parameters.append(document_id)

    total_chunks = conn.execute(
        total_sql,
        parameters
    ).fetchone()[0]

    indexed_chunks = 0

    if table_exists(conn):

        sql = """
            SELECT COUNT(*)
            FROM document_embeddings e
            JOIN document_chunks c
                ON c.id = e.chunk_id
            WHERE e.model = ?
              AND e.index_version = ?
        """

        parameters = [
            EMBEDDING_MODEL,
            INDEX_VERSION
        ]

        if document_id is not None:

            sql += " AND c.document_id = ?"

            parameters.append(document_id)

        indexed_chunks = conn.execute(
            sql,
            parameters
        ).fetchone()[0]

    pending_chunks = total_chunks - indexed_chunks

    progress = (
        round(indexed_chunks / total_chunks * 100, 2)
        if total_chunks > 0
        else 100.0
    )

    return {
        "model": EMBEDDING_MODEL,
        "index_version": INDEX_VERSION,
        "total_chunks": total_chunks,
        "indexed_chunks": indexed_chunks,
        "pending_chunks": pending_chunks,
        "progress_percent": progress,
        "complete": pending_chunks == 0
    }


def get_index_status(document_id=None):

    conn = get_connection()

    try:

        validate_document(conn, document_id)

        return calculate_index_status(
            conn,
            document_id
        )

    finally:

        conn.close()


def index_document_embeddings(
    document_id=None,
    limit=2
):

    if not 1 <= limit <= 3:
        raise ValueError("Invalid indexing batch size.")

    conn = get_connection()

    try:

        validate_document(conn, document_id)

        needs_schema = not table_exists(conn)

        init_embeddings(conn)

        sql = """
            SELECT
                c.id,
                c.content
            FROM document_chunks c

            LEFT JOIN document_embeddings e
                ON c.id = e.chunk_id
                AND e.model = ?
                AND e.index_version = ?

            WHERE e.chunk_id IS NULL
        """

        parameters = [
            EMBEDDING_MODEL,
            INDEX_VERSION
        ]

        if document_id is not None:

            sql += " AND c.document_id = ?"

            parameters.append(document_id)

        sql += " ORDER BY c.id ASC LIMIT ?"

        parameters.append(limit)

        chunks = conn.execute(
            sql,
            parameters
        ).fetchall()

        processed_chunks = 0

        for chunk in chunks:

            try:

                vector = embed_document_chunk(
                    chunk["content"]
                )

            except (RuntimeError, ValueError):

                raise HTTPException(
                    status_code=503,
                    detail=(
                        "Local document embedding failed. "
                        "Check Ollama and available resources."
                    )
                ) from None

            save_embedding(
                conn,
                chunk["id"],
                vector
            )

            processed_chunks += 1

        if processed_chunks > 0 or needs_schema:
            conn.commit()

        return {
            "processed_chunks": processed_chunks,
            **calculate_index_status(
                conn,
                document_id
            )
        }

    except Exception:

        conn.rollback()

        raise

    finally:

        conn.close()