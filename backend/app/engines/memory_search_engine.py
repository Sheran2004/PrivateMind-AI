from backend.app.database.db import (
    get_connection
)

from backend.app.database.memory_embeddings import (
    unpack_vector,
    INDEX_VERSION
)

from backend.app.engines.embedding_engine import (
    embed_document_chunk,
    cosine_similarity,
    EMBEDDING_MODEL
)

from backend.app.engines.memory_index_engine import (
    calculate_memory_index_status
)


MIN_SIMILARITY = 0.45
MAX_RESULTS = 3
MAX_QUERY_LENGTH = 1000


def search_memories(
    query: str,
    limit: int = 3
):

    if not isinstance(query, str):

        raise ValueError("Search query must be text.")

    query = query.strip()

    if not query:

        raise ValueError("Search query cannot be empty.")

    if len(query) > MAX_QUERY_LENGTH:

        raise ValueError("Memory search query is too long.")

    if type(limit) is not int or not 1 <= limit <= MAX_RESULTS:

        raise ValueError("Invalid memory search limit.")

    conn = get_connection()

    try:

        status = calculate_memory_index_status(conn)

        result = {
            "enabled": status["enabled"],
            "retrieval_method": "Semantic Memory",
            "embedding_model": EMBEDDING_MODEL,
            "index_status": status,
            "results": []
        }

        if not status["enabled"]:

            result["status"] = "disabled"

            return result

        if status["indexed_memories"] == 0:

            result["status"] = "not_indexed"

            return result

        query_vector = embed_document_chunk(query)

        rows = conn.execute("""
            SELECT
                m.id,
                m.content,
                m.category,
                m.created_at,
                e.vector

            FROM memory_embeddings e

            JOIN memories m
                ON m.id = e.memory_id

            WHERE e.model = ?
              AND e.index_version = ?

        """, (
            EMBEDDING_MODEL,
            INDEX_VERSION
        )).fetchall()

        candidates = []

        for row in rows:

            vector = unpack_vector(row["vector"])

            score = cosine_similarity(
                query_vector,
                vector
            )

            if score < MIN_SIMILARITY:

                continue

            candidates.append({
                "id": row["id"],
                "content": row["content"],
                "category": row["category"],
                "created_at": row["created_at"],
                "semantic_score": round(score, 6)
            })

        candidates.sort(
            key=lambda item: (
                -item["semantic_score"],
                item["id"]
            )
        )

        result["results"] = candidates[:limit]

        result["status"] = (
            "ready"
            if result["results"]
            else "no_relevant_memory"
        )

        return result

    finally:

        conn.close()