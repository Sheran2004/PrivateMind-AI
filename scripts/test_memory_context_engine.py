import unittest

from unittest.mock import patch

from backend.app.engines import (
    memory_context_engine
)


class MemoryContextTests(unittest.TestCase):

    def setUp(self):

        self.context = {
            "input_token_budget": 1536,
            "estimated_input_tokens": 100
        }

        self.retrieval = {
            "status": "ready",
            "results": [
                {
                    "id": "M1",
                    "content": "I prefer Java."
                }
            ]
        }

    def test_memory_inclusion(self):

        prompt, report = (
            memory_context_engine.build_memory_context(
                self.retrieval,
                self.context
            )
        )

        self.assertIn("I prefer Java.", prompt)

        self.assertEqual(
            report["included_memories"], 1
        )

        self.assertEqual(
            report["status"], "included"
        )

    def test_disabled_memory(self):

        prompt, report = (
            memory_context_engine.build_memory_context(
                {
                    "status": "disabled",
                    "results": []
                },
                self.context
            )
        )

        self.assertEqual(prompt, "")

        self.assertEqual(
            report["included_memories"], 0
        )

        self.assertEqual(
            report["status"], "disabled"
        )

    def test_context_budget_protection(self):

        context = {
            "input_token_budget": 1536,
            "estimated_input_tokens": 1530
        }

        prompt, report = (
            memory_context_engine.build_memory_context(
                self.retrieval,
                context
            )
        )

        self.assertEqual(prompt, "")

        self.assertEqual(
            report["included_memories"], 0
        )

        self.assertEqual(
            report["status"],
            "context_budget_limited"
        )

    def test_memory_token_limit(self):

        prompt, report = (
            memory_context_engine.build_memory_context(
                self.retrieval,
                self.context
            )
        )

        self.assertGreater(
            report["estimated_memory_tokens"], 0
        )

        self.assertLessEqual(
            report["estimated_memory_tokens"],
            256
        )

        self.assertLessEqual(
            self.context["estimated_input_tokens"]
            + report["estimated_memory_tokens"],
            self.context["input_token_budget"]
        )

    def test_sensitive_memory_sanitization(self):

        retrieval = {
            "status": "ready",
            "results": [
                {
                    "id": "M2",
                    "content": "My email is demo@example.com"
                }
            ]
        }

        prompt, report = (
            memory_context_engine.build_memory_context(
                retrieval,
                self.context
            )
        )

        self.assertEqual(
            report["included_memories"], 1
        )

        self.assertNotIn(
            "demo@example.com",
            prompt
        )

    def test_maximum_memory_count(self):

        retrieval = {
            "status": "ready",
            "results": [
                {
                    "id": f"M{i}",
                    "content": f"Preference {i}"
                }
                for i in range(5)
            ]
        }

        prompt, report = (
            memory_context_engine.build_memory_context(
                retrieval,
                self.context
            )
        )

        self.assertEqual(
            report["included_memories"], 3
        )

        self.assertEqual(
            report["excluded_memories"], 2
        )

        self.assertNotIn("Preference 3", prompt)
        self.assertNotIn("Preference 4", prompt)

    def test_retrieval_failure(self):

        with patch.object(
            memory_context_engine,
            "search_memories",
            side_effect=RuntimeError(
                "Ollama unavailable"
            )
        ):

            result = (
                memory_context_engine.retrieve_chat_memories(
                    "Which language do I prefer?"
                )
            )

        self.assertEqual(
            result["status"],
            "retrieval_unavailable"
        )

        self.assertEqual(result["results"], [])

    def test_long_query_skips_retrieval(self):

        with patch.object(
            memory_context_engine,
            "search_memories"
        ) as mock_search:

            result = (
                memory_context_engine.retrieve_chat_memories(
                    "Programming " * 200
                )
            )

        self.assertEqual(
            result["status"],
            "query_too_long"
        )

        mock_search.assert_not_called()

    def test_no_relevant_memory(self):

        prompt, report = (
            memory_context_engine.build_memory_context(
                {
                    "status": "no_relevant_memory",
                    "results": []
                },
                self.context
            )
        )

        self.assertEqual(prompt, "")

        self.assertEqual(
            report["included_memories"], 0
        )

        self.assertEqual(
            report["status"],
            "no_relevant_memory"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)