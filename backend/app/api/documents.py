import asyncio
import hashlib
import re
import uuid
import sqlite3

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel, Field

from backend.app.database.db import get_connection
from backend.app.engines.document_engine import (
    extract_document,
    create_chunks
)


router = APIRouter(
    prefix="/api/v1/documents",
    tags=["Documents"]
)

MAX_FILE_SIZE = 10 * 1024 * 1024


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    document_id: str | None = None
    limit: int = Field(default=5, ge=1, le=20)


@router.post("/upload")
def upload_document(file: UploadFile = File(...)):

    filename = Path(file.filename or "document").name

    extension = Path(filename).suffix.lower()

    if extension not in {".pdf", ".txt"}:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and TXT files are supported."
        )

    content = file.file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="File is empty."
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Maximum file size is 10 MB."
        )

    file_hash = hashlib.sha256(content).hexdigest()

    try:
        pages = extract_document(filename, content)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unable to process this document. "
                "Check the file format and content."
            )
        ) from None

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Document could not be processed."
        )

    chunks = []

    for page in pages:
        for text in create_chunks(page["text"]):
            chunks.append({
                "page": page["page"],
                "content": text
            })

    if not chunks:
        raise HTTPException(
            status_code=400,
            detail="No readable text found in document."
        )

    document_id = str(uuid.uuid4())
    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO documents
                (id, filename, file_size, total_chunks, sha256)
            VALUES (?, ?, ?, ?, ?)
        """, (
            document_id,
            filename,
            len(content),
            len(chunks),
            file_hash
        ))

        for chunk in chunks:

            cursor = conn.execute("""
                INSERT INTO document_chunks
                    (document_id, page_number, content)
                VALUES (?, ?, ?)
            """, (
                document_id,
                chunk["page"],
                chunk["content"]
            ))

            conn.execute("""
                INSERT INTO document_search
                    (chunk_id, document_id, content)
                VALUES (?, ?, ?)
            """, (
                cursor.lastrowid,
                document_id,
                chunk["content"]
            ))

        conn.commit()

    except sqlite3.IntegrityError:
        conn.rollback()

        raise HTTPException(
            status_code=409,
            detail="Document already exists or could not be saved."
        )

    finally:
        conn.close()

    return {
        "status": "indexed",
        "document_id": document_id,
        "filename": filename,
        "pages_with_text": len(pages),
        "total_chunks": len(chunks)
    }


@router.get("/")
def list_documents():

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT id, filename, file_size,
                   total_chunks, created_at
            FROM documents
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


@router.post("/search")
def search_documents(request: SearchRequest):

    words = re.findall(r"\w+", request.query)

    if not words:
        raise HTTPException(
            status_code=400,
            detail="Enter searchable keywords."
        )

    terms = " OR ".join(
        f'"{word}"' for word in words[:30]
    )

    sql = """
        SELECT
            c.id AS chunk_id,
            d.id AS document_id,
            d.filename,
            c.page_number,
            c.content,
            bm25(document_search) AS score
        FROM document_search
        JOIN document_chunks c
            ON c.id = document_search.chunk_id
        JOIN documents d
            ON d.id = c.document_id
        WHERE document_search MATCH ?
    """

    parameters = [terms]

    if request.document_id:
        sql += " AND d.id = ?"
        parameters.append(request.document_id)

    sql += " ORDER BY score ASC LIMIT ?"
    parameters.append(request.limit)

    conn = get_connection()

    try:
        rows = conn.execute(
            sql,
            parameters
        ).fetchall()

        return {
            "query": request.query,
            "results": [dict(row) for row in rows]
        }

    finally:
        conn.close()


@router.delete("/{document_id}")
def delete_document(document_id: str):

    conn = get_connection()

    try:
        document = conn.execute(
            "SELECT id FROM documents WHERE id = ?",
            (document_id,)
        ).fetchone()

        if not document:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        conn.execute(
            "DELETE FROM document_search WHERE document_id = ?",
            (document_id,)
        )

        conn.execute(
            "DELETE FROM documents WHERE id = ?",
            (document_id,)
        )

        conn.commit()

        return {
            "message": "Document and search entries deleted."
        }

    finally:
        conn.close()

from typing import Literal
import httpx

from backend.app.engines.rag_engine import answer_from_documents
from backend.app.api.chat import chat_lock


class DocumentQuestion(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=500
    )

    document_id: str | None = None

    model: Literal[
        "auto",
        "qwen2.5:1.5b",
        "qwen2.5:3b"
    ] = "qwen2.5:1.5b"

    retrieval_mode: Literal[
        "keyword",
        "semantic",
        "hybrid"
    ] = "hybrid"


from backend.app.engines.evidence_engine import (
    filter_evidence
)


@router.post("/ask")
async def ask_document(request: DocumentQuestion):

    async with chat_lock:

        search_request = SearchRequest(
            query=request.question,
            document_id=request.document_id,
            limit=5
        )

        if request.retrieval_mode == "keyword":

            search_result = await asyncio.to_thread(
                search_documents,
                search_request
            )

            search_result["retrieval_method"] = "BM25"

        elif request.retrieval_mode == "semantic":

            search_result = await asyncio.to_thread(
                semantic_search,
                request.question,
                request.document_id,
                5
            )

        else:

            search_result = await asyncio.to_thread(
                perform_hybrid_search,
                search_request
            )

        retrieved_chunks = search_result["results"]

        evidence_chunks = filter_evidence(
            request.question,
            retrieved_chunks
        )[:2]

        try:

            result = await answer_from_documents(
                question=request.question,
                chunks=evidence_chunks,
                model=request.model
            )

        except (httpx.RequestError, httpx.HTTPStatusError):

            raise HTTPException(
                status_code=503,
                detail="Local Ollama inference failed."
            )

        return {
            "question": request.question,
            "requested_retrieval_mode": request.retrieval_mode,
            "retrieval_method": search_result["retrieval_method"],
            "retrieved_chunks": len(retrieved_chunks),
            "evidence_chunks": len(evidence_chunks),
            "semantic_status": search_result.get(
                "semantic_status"
            ),
            **result
        }
    
import asyncio

from backend.app.engines.vector_index_engine import (
    get_index_status,
    index_document_embeddings
)


class EmbeddingIndexRequest(BaseModel):

    document_id: str | None = None

    limit: int = Field(
        default=2,
        ge=1,
        le=3
    )


@router.get("/embeddings/status")
def embedding_status(document_id: str | None = None):

    return get_index_status(document_id)


@router.post("/embeddings/index")
async def index_embeddings(
    request: EmbeddingIndexRequest
):

    async with chat_lock:

        return await asyncio.to_thread(
            index_document_embeddings,
            request.document_id,
            request.limit
        )

from backend.app.engines.semantic_search_engine import (
    semantic_search
)


@router.post("/semantic-search")
async def search_documents_semantic(
    request: SearchRequest
):

    async with chat_lock:

        return await asyncio.to_thread(
            semantic_search,
            request.query,
            request.document_id,
            request.limit
        )

from backend.app.engines.hybrid_search_engine import (
    fuse_rankings
)


def perform_hybrid_search(request: SearchRequest):

    query = request.query.strip()

    if not re.findall(r"\w+", query):

        raise HTTPException(
            status_code=400,
            detail="Enter searchable text."
        )

    candidate_limit = min(
        20,
        max(request.limit * 3, 10)
    )

    keyword_response = search_documents(
        SearchRequest(
            query=query,
            document_id=request.document_id,
            limit=candidate_limit
        )
    )

    keyword_results = keyword_response["results"]

    semantic_status = "ready"
    index_status = None

    try:

        semantic_response = semantic_search(
            query=query,
            document_id=request.document_id,
            limit=candidate_limit
        )

        semantic_results = semantic_response["results"]

        index_status = semantic_response["index_status"]

        if index_status["indexed_chunks"] == 0:

            semantic_status = "not_indexed"

        elif not index_status["complete"]:

            semantic_status = "partially_indexed"

    except HTTPException as error:

        if error.status_code != 503:
            raise

        semantic_results = []
        semantic_status = "unavailable"

    results = fuse_rankings(
        keyword_results=keyword_results,
        semantic_results=semantic_results,
        limit=request.limit
    )

    return {
        "query": query,
        "retrieval_method": (
            "Hybrid RRF"
            if semantic_results
            else "BM25"
        ),
        "rrf_k": 60,
        "keyword_candidates": len(keyword_results),
        "semantic_candidates": len(semantic_results),
        "semantic_status": semantic_status,
        "index_status": index_status,
        "results": results
    }


@router.post("/hybrid-search")
async def search_documents_hybrid(
    request: SearchRequest
):

    async with chat_lock:

        return await asyncio.to_thread(
            perform_hybrid_search,
            request
        )