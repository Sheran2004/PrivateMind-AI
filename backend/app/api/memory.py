from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool

from backend.app.engines.memory_engine import (
    get_memory_status,
    set_memory_enabled,
    save_memory,
    list_memories,
    delete_memory,
    MemoryDisabledError,
    MemorySensitiveError,
    MemoryLimitError
)

from backend.app.engines.memory_index_engine import (
    get_memory_index_status,
    index_memory_embeddings
)

from backend.app.engines.memory_search_engine import (
    search_memories
)


router = APIRouter(
    prefix="/api/v1/memory",
    tags=["Long-Term Memory"]
)


class MemorySettingsRequest(BaseModel):

    enabled: StrictBool


class MemoryCreateRequest(BaseModel):

    content: str = Field(
        min_length=1,
        max_length=1000
    )

    category: Literal[
        "general",
        "preference",
        "project",
        "learning",
        "personal"
    ] = "general"


@router.get("/status")
def memory_status():

    return get_memory_status()


@router.put("/settings")
def update_memory_settings(
    request: MemorySettingsRequest
):

    return set_memory_enabled(
        request.enabled
    )


@router.get("/items")
def get_memories():

    memories = list_memories()

    return {
        "total": len(memories),
        "memories": memories
    }


@router.post("/items")
def create_memory(request: MemoryCreateRequest):

    try:

        return save_memory(
            request.content,
            request.category
        )

    except MemoryDisabledError:

        raise HTTPException(
            status_code=403,
            detail="Long-term memory is disabled."
        ) from None

    except MemorySensitiveError:

        raise HTTPException(
            status_code=422,
            detail="Memory contains sensitive information."
        ) from None

    except MemoryLimitError:

        raise HTTPException(
            status_code=409,
            detail="Maximum saved memory limit reached."
        ) from None

    except ValueError:

        raise HTTPException(
            status_code=400,
            detail="Invalid memory content or category."
        ) from None


@router.delete("/items/{memory_id}")
def remove_memory(memory_id: UUID):

    deleted = delete_memory(str(memory_id))

    if not deleted:

        raise HTTPException(
            status_code=404,
            detail="Memory not found."
        )

    return {
        "status": "deleted",
        "memory_id": str(memory_id)
    }

class MemoryIndexRequest(BaseModel):

    limit: int = Field(
        default=2,
        ge=1,
        le=3,
        strict=True
    )


class MemorySearchRequest(BaseModel):

    query: str = Field(
        min_length=1,
        max_length=1000
    )

    limit: int = Field(
        default=3,
        ge=1,
        le=3,
        strict=True
    )


@router.get("/embeddings/status")
def memory_index_status():

    return get_memory_index_status()


@router.post("/embeddings/index")
def index_memories(request: MemoryIndexRequest):

    try:

        return index_memory_embeddings(
            limit=request.limit
        )

    except MemoryDisabledError:

        raise HTTPException(
            status_code=403,
            detail="Long-term memory is disabled."
        ) from None


@router.post("/search")
def semantic_memory_search(
    request: MemorySearchRequest
):

    if not request.query.strip():

        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty."
        )

    try:

        return search_memories(
            query=request.query,
            limit=request.limit
        )

    except (RuntimeError, ValueError):

        raise HTTPException(
            status_code=503,
            detail="Local memory search failed."
        ) from None