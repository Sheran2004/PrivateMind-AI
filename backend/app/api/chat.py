import asyncio
import uuid
import httpx

from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.database.db import get_connection
from backend.app.engines.llm_engine import generate_response
from uuid import UUID
from pydantic import StrictBool


router = APIRouter(prefix="/api/v1", tags=["AI Chat"])

chat_lock = asyncio.Lock()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    conversation_id: str | None = None
    model: Literal[
        "auto",
        "qwen2.5:1.5b",
        "qwen2.5:3b"
    ] = "qwen2.5:1.5b"


@router.post("/chat")
async def chat(request: ChatRequest):

    async with chat_lock:

        conversation_id = (
            request.conversation_id or str(uuid.uuid4())
        )

        conn = get_connection()

        try:
            conversation = conn.execute(
                "SELECT id FROM conversations WHERE id = ?",
                (conversation_id,)
            ).fetchone()

            if request.conversation_id and not conversation:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found"
                )

            history = conn.execute(
                """
                SELECT role, content FROM (
                    SELECT id, role, content
                    FROM messages
                    WHERE conversation_id = ?
                    ORDER BY id DESC
                    LIMIT 20
                )
                ORDER BY id ASC
                """,
                (conversation_id,)
            ).fetchall()

        finally:
            conn.close()

        messages = [dict(row) for row in history]

        messages.append({
            "role": "user",
            "content": request.message
        })

        try:
            result = await generate_response(
                messages,
                request.model,
                manage_context=True
            )

        except httpx.RequestError:
            raise HTTPException(
                status_code=503,
                detail="Ollama is unavailable or timed out."
            )

        except httpx.HTTPStatusError:
            raise HTTPException(
                status_code=502,
                detail="Ollama could not generate a response."
            )

        conn = get_connection()

        try:
            if not conversation:
                conn.execute(
                    """
                    INSERT INTO conversations (id, title)
                    VALUES (?, ?)
                    """,
                    (conversation_id, request.message[:50])
                )

            conn.executemany(
                """
                INSERT INTO messages
                (conversation_id, role, content)
                VALUES (?, ?, ?)
                """,
                [
                    (
                        conversation_id,
                        "user",
                        request.message
                    ),
                    (
                        conversation_id,
                        "assistant",
                        result["answer"]
                    )
                ]
            )

            conn.commit()

        finally:
            conn.close()

        return {
            "conversation_id": conversation_id,
            **result
        }


@router.get("/conversations")
def get_conversations():

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT * FROM conversations
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


@router.get("/conversations/{conversation_id}/messages")
def get_messages(conversation_id: str):

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT * FROM messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (conversation_id,)
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()

class DeleteConversationsRequest(BaseModel):

    conversation_ids: list[UUID] = Field(
        default_factory=list,
        max_length=500
    )

    delete_all: StrictBool = False


@router.post("/conversations/delete")
async def delete_conversations(
    request: DeleteConversationsRequest
):

    if request.delete_all and request.conversation_ids:

        raise HTTPException(
            status_code=400,
            detail="Choose selected conversations or all conversations."
        )

    if not request.delete_all and not request.conversation_ids:

        raise HTTPException(
            status_code=400,
            detail="Select conversations to delete."
        )

    async with chat_lock:

        conn = get_connection()

        try:

            if request.delete_all:

                cursor = conn.execute(
                    "DELETE FROM conversations"
                )

            else:

                ids = list(dict.fromkeys(
                    str(item)
                    for item in request.conversation_ids
                ))

                placeholders = ",".join(
                    "?" for _ in ids
                )

                cursor = conn.execute(
                    f"""
                    DELETE FROM conversations
                    WHERE id IN ({placeholders})
                    """,
                    ids
                )

            deleted = cursor.rowcount

            conn.commit()

            return {
                "status": "success",
                "deleted": deleted
            }

        except Exception:

            conn.rollback()

            raise

        finally:

            conn.close()