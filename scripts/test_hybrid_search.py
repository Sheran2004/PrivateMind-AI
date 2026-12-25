import unittest

from backend.app.engines.hybrid_search_engine import (
    fuse_rankings
)


class HybridSearchTests(unittest.TestCase):

    def test_common_result_boost(self):

        keyword = [
            {"chunk_id": 1, "score": -0.8},
            {"chunk_id": 2, "score": -0.4}
        ]

        semantic = [
            {"chunk_id": 2, "score": 0.9},
            {"chunk_id": 3, "score": 0.7}
        ]

        results = fuse_rankings(
            keyword,
            semantic
        )

        self.assertEqual(
            results[0]["chunk_id"],
            2
        )

    def test_duplicate_prevention(self):

        results = fuse_rankings(
            [{"chunk_id": 1, "score": -0.5}],
            [{"chunk_id": 1, "score": 0.8}]
        )

        self.assertEqual(len(results), 1)

    def test_keyword_fallback(self):

        results = fuse_rankings(
            [
                {"chunk_id": 1, "score": -0.9},
                {"chunk_id": 2, "score": -0.4}
            ],
            []
        )

        self.assertEqual(len(results), 2)

        self.assertEqual(
            results[0]["chunk_id"],
            1
        )

    def test_semantic_only(self):

        results = fuse_rankings(
            [],
            [
                {"chunk_id": 3, "score": 0.9},
                {"chunk_id": 4, "score": 0.5}
            ]
        )

        self.assertEqual(
            results[0]["chunk_id"],
            3
        )

    def test_empty_results(self):

        self.assertEqual(
            fuse_rankings([], []),
            []
        )

    def test_result_limit(self):

        results = fuse_rankings(
            [
                {"chunk_id": 1, "score": -0.9},
                {"chunk_id": 2, "score": -0.5}
            ],
            [{"chunk_id": 3, "score": 0.8}],
            limit=1
        )

        self.assertEqual(len(results), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)