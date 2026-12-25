import asyncio
import httpx
import time
import logging

from fastapi import HTTPException

from backend.app.engines.adaptive_engine import (
    select_execution_plan
)

from backend.app.engines.performance_engine import (
    memory_sample,
    sample_resources,
    calculate_peaks
)

from backend.app.database.metrics import (
    save_inference_run
)

from backend.app.engines.privacy_engine import (
    sanitize_messages,
    scan_text
)

from backend.app.engines.context_engine import (
    prepare_context,
    ContextBudgetError
)

from backend.app.engines.memory_context_engine import (
    retrieve_chat_memories,
    build_memory_context
)

logger = logging.getLogger(__name__)

OLLAMA_URL = "http://127.0.0.1:11434"

ALLOWED_MODELS = {
    "auto",
    "qwen2.5:1.5b",
    "qwen2.5:3b"
}


async def generate_response(
    messages: list,
    model: str = "qwen2.5:1.5b",
    *,
    manage_context: bool = False
):

    if model not in ALLOWED_MODELS:
        raise ValueError("Unsupported model")

    memory_retrieval = None

    if manage_context and messages:

        memory_retrieval = await asyncio.to_thread(
            retrieve_chat_memories,
            messages[-1]["content"]
        )

    plan = await asyncio.to_thread(
        select_execution_plan,
        model
    )

    if model == "auto":

        for attempt in range(4):

            if plan["status"] != "resource_pressure":
                break

            logger.info(
                "Resource recovery attempt %s/4: "
                "Available RAM=%s GB, VRAM=%s GB",
                attempt + 1,
                plan["resources"]["ram_available_gb"],
                plan["resources"]["vram_available_gb"]
            )

            await asyncio.sleep(1.5)

            plan = await asyncio.to_thread(
                select_execution_plan,
                model
            )

    samples = [
        memory_sample(plan["resources"])
    ]

    stop_event = asyncio.Event()
    monitor_task = None

    started_at = time.perf_counter()

    record = {
        "requested_model": model,
        "selected_model": plan["model"],
        "execution_mode": plan["mode"],
        "status": "failed",
        "duration_seconds": None,
        "tokens_generated": None,
        "tokens_per_second": None
    }

    try:

        if plan["status"] != "ready":

            record["status"] = "paused"

            raise HTTPException(
                status_code=503,
                detail=plan["reason"]
            )

        monitor_task = asyncio.create_task(
            sample_resources(stop_event, samples)
        )

        protected_messages, privacy_report = (
            await asyncio.to_thread(
                sanitize_messages,
                messages
            )
        )

        if privacy_report["total_detections"] > 0:

            logger.info(
                "PrivacyGuard redacted %d sensitive spans",
                privacy_report["total_detections"]
            )

        context_report = None

        if manage_context:

            try:

                protected_messages, context_report = (
                    await asyncio.to_thread(
                        prepare_context,
                        protected_messages,
                        plan["num_ctx"],
                        plan["num_predict"]
                    )
                )

            except ContextBudgetError:

                raise HTTPException(
                    status_code=413,
                    detail=(
                        "The current message exceeds the estimated "
                        "context budget. Please shorten your message."
                    )
                ) from None

        memory_prompt = ""
        memory_report = None

        if (
            context_report is not None
            and memory_retrieval is not None
        ):

            memory_prompt, memory_report = (
                await asyncio.to_thread(
                    build_memory_context,
                    memory_retrieval,
                    context_report
                )
            )

            context_report["estimated_input_tokens"] += (
                memory_report["estimated_memory_tokens"]
            )

        payload = {
            "model": plan["model"],
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are PrivateMind AI, a helpful "
                        "offline personal AI assistant. "
                        "Provide accurate and clear answers. "
                        "Acknowledge uncertainty when necessary. "
                        "Information marked REDACTED has been "
                        "intentionally hidden for privacy. "
                        "Do not guess or reconstruct hidden values."
                ) + memory_prompt
                },
                *protected_messages
            ],
            "stream": False,
            "keep_alive": plan["keep_alive"],
            "options": {
                "temperature": 0.4,
                "num_ctx": plan["num_ctx"],
                "num_predict": plan["num_predict"]
            }
        }

        async with httpx.AsyncClient(
            timeout=180.0,
            trust_env=False
        ) as client:

            response = await client.post(
                f"{OLLAMA_URL}/api/chat",
                json=payload
            )

            response.raise_for_status()
            data = response.json()

        raw_answer = data["message"]["content"]

        output_privacy = await asyncio.to_thread(
            scan_text,
            raw_answer
        )

        answer = output_privacy["redacted_text"]

        privacy_report["output_detections"] = (
            output_privacy["total_detections"]
        )

        privacy_report["output_categories"] = (
            output_privacy["categories"]
        )

        tokens = data.get("eval_count", 0)

        generation_duration = (
            data.get("eval_duration", 0)
            / 1_000_000_000
        )

        generation_speed = (
            round(tokens / generation_duration, 2)
            if generation_duration > 0
            else None
        )

        record.update({
            "selected_model": data["model"],
            "status": "success",
            "tokens_generated": tokens,
            "tokens_per_second": generation_speed
        })

        return {
            "answer": answer,
            "model": data["model"],
            "tokens_generated": tokens,
            "tokens_per_second": generation_speed,
            "duration_seconds": round(
                data.get("total_duration", 0)
                / 1_000_000_000,
                2
            ),
            "execution_mode": plan["mode"],
            "execution_reason": plan["reason"],
            "resources_before_inference": plan["resources"],
            "privacy": privacy_report,
            **(
                {"context": context_report}
                if context_report is not None
                else {}
            ),
            **(
                {"memory": memory_report}
                if memory_report is not None
                else {}
            )
        }

    finally:

        record["duration_seconds"] = round(
            time.perf_counter() - started_at,
            3
        )

        stop_event.set()

        if monitor_task is not None:
            try:
                await monitor_task
            except Exception:
                logger.error("Resource sampling failed")

        record.update(calculate_peaks(samples))

        try:
            await asyncio.to_thread(
                save_inference_run,
                record
            )

        except Exception:
            logger.error("Unable to save inference metrics")