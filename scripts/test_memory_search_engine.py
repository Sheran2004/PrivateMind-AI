import sqlite3
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from backend.app.database import db

from backend.app.database.memory_embeddings import (
    init_memory_embeddings,
    save_memory_embedding
)

from backend.app.engines import (
    memory_engine,
    memory_search_engine
)


class MemorySearchTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.db_path = (
            Path(self.temp_dir.name) / "test.db"
        )

        self.addCleanup(self.temp_dir.cleanup)

        def connection():

            conn = sqlite3.connect(self.db_path)

            conn.row_factory = sqlite3.Row

            conn.execute("PRAGMA foreign_keys = ON")

            return conn

        self.connection = connection

        for module in [
            db,
            memory_engine,
            memory_search_engine
        ]:

            patcher = patch.object(
                module,
                "get_connection",
                side_effect=connection
            )

            patcher.start()

            self.addCleanup(patcher.stop)

        db.init_db()

        memory_engine.set_memory_enabled(True)

        first = memory_engine.save_memory(
            "I prefer Java.",
            "preference"
        )

        second = memory_engine.save_memory(
            "I am learning Spring Boot.",
            "learning"
        )

        third = memory_engine.save_memory(
            "I enjoy playing cricket.",
            "personal"
        )

        self.java_id = first["memory"]["id"]

        self.query_vector = [1.0] + [0.0] * 383

        vectors = [
            (
                first["memory"]["id"],
                self.query_vector
            ),
            (
                second["memory"]["id"],
                [0.8, 0.6] + [0.0] * 382
            ),
            (
                third["memory"]["id"],
                [0.0, 1.0] + [0.0] * 382
            )
        ]

        conn = connection()

        try:

            init_memory_embeddings(conn)

            for memory_id, vector in vectors:

                save_memory_embedding(
                    conn,
                    memory_id,
                    vector
                )

            conn.commit()

        finally:

            conn.close()

        patcher = patch.object(
            memory_search_engine,
            "embed_document_chunk",
            return_value=self.query_vector
        )

        self.mock_embedding = patcher.start()

        self.addCleanup(patcher.stop)

    def test_relevant_memory_retrieval(self):

        result = memory_search_engine.search_memories(
            "Which language do I prefer?"
        )

        self.assertEqual(result["status"], "ready")

        self.assertEqual(
            result["results"][0]["id"],
            self.java_id
        )

    def test_irrelevant_memory_filtered(self):

        result = memory_search_engine.search_memories(
            "Which language do I prefer?"
        )

        self.assertEqual(len(result["results"]), 2)

        contents = [
            item["content"]
            for item in result["results"]
        ]

        self.assertNotIn(
            "I enjoy playing cricket.",
            contents
        )

    def test_result_limit(self):

        result = memory_search_engine.search_memories(
            "Programming",
            limit=1
        )

        self.assertEqual(len(result["results"]), 1)

    def test_disabled_memory(self):

        memory_engine.set_memory_enabled(False)

        result = memory_search_engine.search_memories(
            "Which language do I prefer?"
        )

        self.assertEqual(result["status"], "disabled")
        self.assertEqual(result["results"], [])

        self.mock_embedding.assert_not_called()

    def test_no_relevant_memory(self):

        self.mock_embedding.return_value = (
            [0.0, 0.0, 1.0] + [0.0] * 381
        )

        result = memory_search_engine.search_memories(
            "Unrelated question"
        )

        self.assertEqual(
            result["status"],
            "no_relevant_memory"
        )

        self.assertEqual(result["results"], [])

    def test_no_indexed_memories(self):

        conn = self.connection()

        try:

            conn.execute(
                "DELETE FROM memory_embeddings"
            )

            conn.commit()

        finally:

            conn.close()

        result = memory_search_engine.search_memories(
            "Programming"
        )

        self.assertEqual(result["status"], "not_indexed")
        self.assertEqual(result["results"], [])

        self.mock_embedding.assert_not_called()

    def test_empty_query(self):

        with self.assertRaises(ValueError):

            memory_search_engine.search_memories(" ")

    def test_invalid_limit(self):

        with self.assertRaises(ValueError):

            memory_search_engine.search_memories(
                "Java",
                limit=10
            )

    def test_deleted_memory_not_retrieved(self):

        memory_engine.delete_memory(self.java_id)

        result = memory_search_engine.search_memories(
            "Programming"
        )

        ids = [
            item["id"]
            for item in result["results"]
        ]

        self.assertNotIn(self.java_id, ids)


if __name__ == "__main__":

    unittest.main(verbosity=2)