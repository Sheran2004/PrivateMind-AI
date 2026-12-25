import heapq

from fastapi import HTTPException

from backend.app.database.db import get_connection

from backend.app.database.embeddings import (
    unpack_vector,
    INDEX_VERSION
)

from backend.app.engines.embedding_engine import (
    embed_document_chunk,
    cosine_similarity,
    EMBEDDING_MODEL
)

from backend.app.engines.vector_index_engine import (
    validate_document,
    calculate_index_status
)


def semantic_search(
    query: str,
    document_id: str | None = None,
    limit: int = 5
):

    query = query.strip()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty."
        )

    conn = get_connection()

    try:

        validate_document(conn, document_id)

        status = calculate_index_status(
            conn,
            document_id
        )

        if status["indexed_chunks"] == 0:

            return {
                "query": query,
                "retrieval_method": "Semantic",
                "embedding_model": EMBEDDING_MODEL,
                "index_status": status,
                "results": []
            }

        try:

            query_vector = embed_document_chunk(query)

        except (RuntimeError, ValueError):

            raise HTTPException(
                status_code=503,
                detail="Query embedding generation failed."
            ) from None

        sql = """
            SELECT
                e.chunk_id,
                e.vector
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

        rows = conn.execute(sql, parameters)

        def ranked_candidates():

            for row in rows:

                vector = unpack_vector(row["vector"])

                score = cosine_similarity(
                    query_vector,
                    vector
                )

                yield score, row["chunk_id"]

        ranked = heapq.nlargest(
            limit,
            ranked_candidates(),
            key=lambda item: (item[0], -item[1])
        )

        results = []

        for score, chunk_id in ranked:

            row = conn.execute("""
                SELECT
                    c.id AS chunk_id,
                    d.id AS document_id,
                    d.filename,
                    c.page_number,
                    c.content

                FROM document_chunks c

                JOIN documents d
                    ON d.id = c.document_id

                WHERE c.id = ?
            """, (chunk_id,)).fetchone()

            if row is not None:

                results.append({
                    **dict(row),
                    "score": round(score, 6),
                    "semantic_score": round(score, 6)
                })

        return {
            "query": query,
            "retrieval_method": "Semantic",
            "embedding_model": EMBEDDING_MODEL,
            "index_status": status,
            "results": results
        }

    finally:

        conn.close()