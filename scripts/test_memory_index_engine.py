import sqlite3
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from backend.app.database import db

from backend.app.database.memory_embeddings import (
    get_memory_embedding
)

from backend.app.engines import (
    memory_engine,
    memory_index_engine
)


class MemoryIndexTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.db_path = (
            Path(self.temp_dir.name) / "test.db"
        )

        def connection():

            conn = sqlite3.connect(self.db_path)

            conn.row_factory = sqlite3.Row

            conn.execute("PRAGMA foreign_keys = ON")

            return conn

        self.connection = connection

        self.addCleanup(self.temp_dir.cleanup)

        for module in [
            db,
            memory_engine,
            memory_index_engine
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

        result = memory_engine.save_memory(
            "I prefer Java.",
            "preference"
        )

        self.memory_id = result["memory"]["id"]

        self.vector = [1.0] + [0.0] * 383

        self.embedding_patch = patch.object(
            memory_index_engine,
            "embed_document_chunk",
            return_value=self.vector
        )

        self.mock_embedding = (
            self.embedding_patch.start()
        )

        self.addCleanup(self.embedding_patch.stop)

    def test_initial_status(self):

        status = (
            memory_index_engine.get_memory_index_status()
        )

        self.assertEqual(status["total_memories"], 1)
        self.assertEqual(status["indexed_memories"], 0)
        self.assertEqual(status["pending_memories"], 1)

    def test_successful_indexing(self):

        result = (
            memory_index_engine.index_memory_embeddings()
        )

        self.assertEqual(result["processed_memories"], 1)
        self.assertEqual(result["indexed_memories"], 1)
        self.assertTrue(result["complete"])

    def test_vector_storage(self):

        memory_index_engine.index_memory_embeddings()

        conn = self.connection()

        try:

            vector = get_memory_embedding(
                conn,
                self.memory_id
            )

            self.assertEqual(vector, self.vector)

        finally:

            conn.close()

    def test_no_duplicate_indexing(self):

        memory_index_engine.index_memory_embeddings()

        result = (
            memory_index_engine.index_memory_embeddings()
        )

        self.assertEqual(result["processed_memories"], 0)

        self.mock_embedding.assert_called_once()

    def test_disabled_indexing(self):

        memory_engine.set_memory_enabled(False)

        with self.assertRaises(
            memory_engine.MemoryDisabledError
        ):

            memory_index_engine.index_memory_embeddings()

        self.mock_embedding.assert_not_called()

    def test_delete_cascade(self):

        memory_index_engine.index_memory_embeddings()

        memory_engine.delete_memory(self.memory_id)

        conn = self.connection()

        try:

            count = conn.execute("""
                SELECT COUNT(*)
                FROM memory_embeddings
            """).fetchone()[0]

            self.assertEqual(count, 0)

        finally:

            conn.close()

    def test_embedding_failure(self):

        self.mock_embedding.side_effect = RuntimeError(
            "Embedding unavailable."
        )

        with self.assertRaises(RuntimeError):

            memory_index_engine.index_memory_embeddings()

        status = (
            memory_index_engine.get_memory_index_status()
        )

        self.assertEqual(status["indexed_memories"], 0)
        self.assertEqual(status["pending_memories"], 1)

    def test_invalid_batch_size(self):

        with self.assertRaises(ValueError):

            memory_index_engine.index_memory_embeddings(
                limit=10
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)