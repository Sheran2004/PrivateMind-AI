import unittest

from unittest.mock import AsyncMock, patch
from backend.app.engines import rag_engine


class RAGVerificationTests(unittest.TestCase):

    def setUp(self):

        self.sources = [
            {
                "source_id": "S1",
                "excerpt": "Technical skills: Python, Java, SQL."
            },
            {
                "source_id": "S2",
                "excerpt": "Experience with React and FastAPI."
            }
        ]

    def test_valid_extractions(self):

        result = rag_engine.verify_extractions(
            "- Python\n- Java\n- React",
            self.sources
        )

        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["source_id"], "S1")
        self.assertEqual(result[2]["source_id"], "S2")

    def test_unsupported_information(self):

        result = rag_engine.verify_extractions(
            "Kubernetes",
            self.sources
        )

        self.assertEqual(result, [])

    def test_duplicate_prevention(self):

        result = rag_engine.verify_extractions(
            "- Python\n- Python\n- PYTHON",
            self.sources
        )

        self.assertEqual(len(result), 1)

    def test_case_insensitive_matching(self):

        result = rag_engine.verify_extractions(
            "python",
            self.sources
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], "Python")

    def test_empty_extraction(self):

        result = rag_engine.verify_extractions(
            "",
            self.sources
        )

        self.assertEqual(result, [])

    def test_partial_word_rejection(self):

        result = rag_engine.verify_extractions(
            "Pyth",
            self.sources
        )

        self.assertEqual(result, [])


class RAGIntegrationTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):

        self.chunks = [
            {
                "chunk_id": 1,
                "document_id": "test-document",
                "filename": "test.txt",
                "page_number": 1,
                "content": "Technical skills: Python, Java, SQL."
            }
        ]

    @patch.object(
        rag_engine,
        "generate_response",
        new_callable=AsyncMock
    )
    async def test_verified_answer(self, mock_generate):

        mock_generate.return_value = {
            "answer": "- Python\n- Java\n- Kubernetes",
            "model": "qwen2.5:1.5b"
        }

        result = await rag_engine.answer_from_documents(
            "What are the technical skills?",
            self.chunks,
            "auto"
        )

        self.assertEqual(
            result["evidence_status"],
            "citation_ids_valid"
        )

        self.assertEqual(
            result["verified_extractions"],
            2
        )

        self.assertIn("Python [S1]", result["answer"])

        self.assertNotIn(
            "Kubernetes",
            result["answer"]
        )

    @patch.object(
        rag_engine,
        "generate_response",
        new_callable=AsyncMock
    )
    async def test_no_evidence(self, mock_generate):

        result = await rag_engine.answer_from_documents(
            "Unknown question",
            [],
            "auto"
        )

        self.assertEqual(
            result["evidence_status"],
            "insufficient_evidence"
        )

        mock_generate.assert_not_called()

    @patch.object(
        rag_engine,
        "generate_response",
        new_callable=AsyncMock
    )
    async def test_unverified_answer(self, mock_generate):

        mock_generate.return_value = {
            "answer": "Kubernetes",
            "model": "qwen2.5:1.5b"
        }

        result = await rag_engine.answer_from_documents(
            "What are the technical skills?",
            self.chunks,
            "auto"
        )

        self.assertEqual(
            result["evidence_status"],
            "insufficient_evidence"
        )

        self.assertEqual(result["sources"], [])

    @patch.object(
        rag_engine,
        "generate_response",
        new_callable=AsyncMock
    )
    async def test_explicit_refusal(self, mock_generate):

        mock_generate.return_value = {
            "answer": "INSUFFICIENT_EVIDENCE",
            "model": "qwen2.5:1.5b"
        }

        result = await rag_engine.answer_from_documents(
            "Unknown question",
            self.chunks,
            "auto"
        )

        self.assertEqual(
            result["evidence_status"],
            "insufficient_evidence"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)