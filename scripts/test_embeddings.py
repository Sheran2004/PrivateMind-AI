import json
import time
import unittest

from unittest.mock import patch

from backend.app.engines.embedding_engine import (
    embed_texts,
    cosine_similarity,
    EMBEDDING_DIMENSIONS
)


class EmbeddingTests(unittest.TestCase):

    def test_cosine_similarity(self):

        self.assertAlmostEqual(
            cosine_similarity([1, 0], [1, 0]),
            1.0
        )

        self.assertAlmostEqual(
            cosine_similarity([1, 0], [0, 1]),
            0.0
        )

    def test_semantic_search(self):

        query = "How can I recover a forgotten password?"

        documents = [
            "Reset your account password using a recovery link.",
            "Plants produce energy using sunlight.",
            "Python is a popular programming language."
        ]

        started = time.perf_counter()

        vectors = embed_texts(
            [query, *documents]
        )

        elapsed = time.perf_counter() - started

        self.assertEqual(len(vectors), 4)

        for vector in vectors:
            self.assertEqual(
                len(vector),
                EMBEDDING_DIMENSIONS
            )

        query_vector = vectors[0]

        results = []

        for document, vector in zip(
            documents,
            vectors[1:]
        ):

            score = cosine_similarity(
                query_vector,
                vector
            )

            results.append((document, score))

        results.sort(
            key=lambda item: item[1],
            reverse=True
        )

        print("\n\nSEMANTIC SEARCH RESULTS")

        for document, score in results:
            print(f"{score:.4f} | {document}")

        print(f"\nEmbedding time: {elapsed:.3f}s")
        print(f"Dimensions: {len(query_vector)}")

        self.assertEqual(
            results[0][0],
            documents[0]
        )

    @patch(
        "backend.app.engines.embedding_engine.httpx.Client"
    )
    def test_privacy_protection(self, mock_client):

        client = mock_client.return_value.__enter__.return_value

        client.post.return_value.json.return_value = {
            "embeddings": [
                [1.0] + [0.0] * 383
            ]
        }

        embed_texts([
            "Email: demo@example.invalid "
            "api_key=DEMO_SECRET_2026"
        ])

        payload = client.post.call_args.kwargs["json"]

        serialized = json.dumps(payload)

        self.assertNotIn(
            "demo@example.invalid",
            serialized
        )

        self.assertNotIn(
            "DEMO_SECRET_2026",
            serialized
        )

        self.assertIn(
            "[REDACTED_EMAIL]",
            serialized
        )

        self.assertIn(
            "[REDACTED_CREDENTIAL]",
            serialized
        )

    def test_empty_input(self):

        self.assertEqual(
            embed_texts([]),
            []
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)