import unittest

from backend.app.engines.context_engine import (
    estimate_tokens,
    prepare_context,
    ContextBudgetError
)


class ContextEngineTests(unittest.TestCase):

    def test_empty_tokens(self):

        self.assertEqual(estimate_tokens(""), 0)


    def test_latest_message_preserved(self):

        messages = [
            {
                "role": "user",
                "content": "My project is Aurora."
            }
        ]

        selected, report = prepare_context(messages)

        self.assertEqual(selected, messages)


    def test_recent_history_preserved(self):

        messages = [
            {
                "role": "user",
                "content": "My project uses Python."
            },
            {
                "role": "assistant",
                "content": "Understood."
            },
            {
                "role": "user",
                "content": "What language does it use?"
            }
        ]

        selected, report = prepare_context(messages)

        self.assertEqual(len(selected), 3)

        self.assertFalse(
            report["context_trimmed"]
        )


    def test_old_history_trimmed(self):

        messages = [
            {
                "role": "user",
                "content": "Old information " * 500
            },
            {
                "role": "assistant",
                "content": "Old response."
            },
            {
                "role": "user",
                "content": "My project is Aurora."
            },
            {
                "role": "assistant",
                "content": "Understood."
            },
            {
                "role": "user",
                "content": "What is my project?"
            }
        ]

        selected, report = prepare_context(messages)

        self.assertEqual(len(selected), 3)

        self.assertTrue(
            report["context_trimmed"]
        )

        self.assertEqual(
            report["excluded_history_messages"],
            2
        )


    def test_oversized_message_rejected(self):

        messages = [
            {
                "role": "user",
                "content": "Very long message " * 1000
            }
        ]

        with self.assertRaises(ContextBudgetError):

            prepare_context(messages)


    def test_token_budget_respected(self):

        messages = [
            {
                "role": "user",
                "content": "Explain Python."
            }
        ]

        _, report = prepare_context(
            messages,
            num_ctx=2048,
            num_predict=512
        )

        self.assertLessEqual(
            report["estimated_input_tokens"],
            report["input_token_budget"]
        )

        self.assertEqual(
            report["input_token_budget"],
            1280
        )


    def test_message_order_preserved(self):

        messages = [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": "Second"},
            {"role": "user", "content": "Third"}
        ]

        selected, _ = prepare_context(messages)

        self.assertEqual(selected, messages)


if __name__ == "__main__":

    unittest.main(verbosity=2)