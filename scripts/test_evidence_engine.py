import unittest

from backend.app.engines.evidence_engine import (
    filter_evidence
)


class EvidenceTests(unittest.TestCase):

    def test_relevant_keyword(self):

        chunks = [{
            "content": "Python and Java programming skills.",
            "semantic_score": 0.12
        }]

        result = filter_evidence(
            "What programming skills are mentioned?",
            chunks
        )

        self.assertEqual(len(result), 1)

    def test_relevant_semantic(self):

        chunks = [{
            "content": "Reset an account credential.",
            "semantic_score": 0.65
        }]

        result = filter_evidence(
            "Recover a forgotten password",
            chunks
        )

        self.assertEqual(len(result), 1)

    def test_irrelevant_evidence(self):

        chunks = [{
            "content": "Plants produce energy through photosynthesis.",
            "semantic_score": 0.04
        }]

        result = filter_evidence(
            "What are the programming skills?",
            chunks
        )

        self.assertEqual(len(result), 0)

    def test_empty_evidence(self):

        self.assertEqual(
            filter_evidence("Explain Python", []),
            []
        )

    def test_keyword_fallback(self):

        chunks = [{
            "content": "The candidate knows Java."
        }]

        result = filter_evidence(
            "Does the candidate know Java?",
            chunks
        )

        self.assertEqual(len(result), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)