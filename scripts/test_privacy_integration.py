import json
import unittest
import httpx

from unittest.mock import (
    patch,
    AsyncMock
)

from backend.app.engines import llm_engine

from backend.app.engines.privacy_engine import (
    sanitize_messages
)


class PrivacyIntegrationTests(
    unittest.IsolatedAsyncioTestCase
):

    async def test_ollama_payload_protection(self):

        captured = {}

        async def mock_ollama(request):

            payload = json.loads(
                request.content.decode("utf-8")
            )

            captured.update(payload)

            return httpx.Response(
                200,
                json={
                    "model": "qwen2.5:1.5b",
                    "message": {
                        "content": (
                            "Example email: "
                            "output@example.invalid"
                        )
                    },
                    "eval_count": 20,
                    "eval_duration": 1_000_000_000,
                    "total_duration": 2_000_000_000
                }
            )

        messages = [
            {
                "role": "user",
                "content": (
                    "My email is history@example.invalid"
                )
            },
            {
                "role": "assistant",
                "content": "I understand."
            },
            {
                "role": "system",
                "content": (
                    "Document context: PAN ABCDE1234F"
                )
            },
            {
                "role": "user",
                "content": "api_key=DEMO_SECRET_VALUE"
            }
        ]

        original_messages = json.dumps(messages)

        plan = {
            "status": "ready",
            "model": "qwen2.5:1.5b",
            "mode": "lightweight",
            "reason": "Mock execution",
            "resources": {},
            "keep_alive": 0,
            "num_ctx": 2048,
            "num_predict": 256
        }

        transport = httpx.MockTransport(
            mock_ollama
        )

        client = httpx.AsyncClient(
            transport=transport
        )

        with (
            patch.object(
                llm_engine.httpx,
                "AsyncClient",
                return_value=client
            ),
            patch.object(
                llm_engine,
                "select_execution_plan",
                return_value=plan
            ),
            patch.object(
                llm_engine,
                "memory_sample",
                return_value={}
            ),
            patch.object(
                llm_engine,
                "sample_resources",
                new_callable=AsyncMock
            ),
            patch.object(
                llm_engine,
                "calculate_peaks",
                return_value={}
            ),
            patch.object(
                llm_engine,
                "save_inference_run"
            )
        ):

            result = await llm_engine.generate_response(
                messages,
                model="auto"
            )

        outgoing = json.dumps(captured)

        self.assertNotIn(
            "history@example.invalid",
            outgoing
        )

        self.assertNotIn(
            "ABCDE1234F",
            outgoing
        )

        self.assertNotIn(
            "DEMO_SECRET_VALUE",
            outgoing
        )

        self.assertIn(
            "[REDACTED_EMAIL]",
            outgoing
        )

        self.assertIn(
            "[REDACTED_PAN]",
            outgoing
        )

        self.assertIn(
            "[REDACTED_CREDENTIAL]",
            outgoing
        )

        self.assertNotIn(
            "output@example.invalid",
            result["answer"]
        )

        self.assertEqual(
            result["privacy"]["total_detections"],
            3
        )

        self.assertEqual(
            result["privacy"]["output_detections"],
            1
        )

        self.assertEqual(
            original_messages,
            json.dumps(messages)
        )

    async def test_safe_message_unchanged(self):

        messages = [
            {
                "role": "user",
                "content": "Explain binary search."
            }
        ]

        sanitized, report = sanitize_messages(
            messages
        )

        self.assertEqual(
            sanitized,
            messages
        )

        self.assertEqual(
            report["total_detections"],
            0
        )

    async def test_invalid_content_rejected(self):

        messages = [
            {
                "role": "user",
                "content": ["Unsupported content"]
            }
        ]

        with self.assertRaises(ValueError):

            sanitize_messages(messages)


if __name__ == "__main__":

    unittest.main(verbosity=2)