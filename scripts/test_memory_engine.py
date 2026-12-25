import sqlite3
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from backend.app.database import db

from backend.app.engines import memory_engine


class MemoryEngineTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.db_path = (
            Path(self.temp_dir.name) / "test.db"
        )

        def test_connection():

            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row

            return conn

        self.db_patch = patch.object(
            db,
            "get_connection",
            side_effect=test_connection
        )

        self.memory_patch = patch.object(
            memory_engine,
            "get_connection",
            side_effect=test_connection
        )

        self.db_patch.start()
        self.memory_patch.start()

        self.addCleanup(self.temp_dir.cleanup)
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.memory_patch.stop)

        db.init_db()

    def test_default_disabled(self):

        status = memory_engine.get_memory_status()

        self.assertFalse(status["enabled"])
        self.assertEqual(status["total_memories"], 0)

    def test_enable_memory(self):

        result = memory_engine.set_memory_enabled(True)

        self.assertTrue(result["enabled"])

        self.assertTrue(
            memory_engine.get_memory_status()["enabled"]
        )

    def test_disabled_memory_rejection(self):

        with self.assertRaises(
            memory_engine.MemoryDisabledError
        ):

            memory_engine.save_memory(
                "I prefer Python."
            )

    def test_save_and_retrieve(self):

        memory_engine.set_memory_enabled(True)

        result = memory_engine.save_memory(
            "I prefer Python.",
            "preference"
        )

        self.assertTrue(result["created"])

        memories = memory_engine.list_memories()

        self.assertEqual(len(memories), 1)

        self.assertEqual(
            memories[0]["content"],
            "I prefer Python."
        )

    def test_duplicate_prevention(self):

        memory_engine.set_memory_enabled(True)

        first = memory_engine.save_memory(
            "I prefer Python."
        )

        second = memory_engine.save_memory(
            "i prefer python."
        )

        self.assertTrue(first["created"])
        self.assertFalse(second["created"])

        self.assertEqual(
            len(memory_engine.list_memories()),
            1
        )

    def test_sensitive_memory_rejection(self):

        memory_engine.set_memory_enabled(True)

        with self.assertRaises(
            memory_engine.MemorySensitiveError
        ):

            memory_engine.save_memory(
                "My email is demo@example.com"
            )

        self.assertEqual(
            len(memory_engine.list_memories()),
            0
        )

    def test_empty_memory_rejection(self):

        memory_engine.set_memory_enabled(True)

        with self.assertRaises(ValueError):

            memory_engine.save_memory("   ")

    def test_invalid_category(self):

        memory_engine.set_memory_enabled(True)

        with self.assertRaises(ValueError):

            memory_engine.save_memory(
                "I prefer Python.",
                "invalid"
            )

    def test_memory_limit(self):

        memory_engine.set_memory_enabled(True)

        with patch.object(
            memory_engine,
            "MAX_MEMORIES",
            1
        ):

            memory_engine.save_memory(
                "I prefer Python."
            )

            with self.assertRaises(
                memory_engine.MemoryLimitError
            ):

                memory_engine.save_memory(
                    "I prefer Java."
                )

    def test_disable_preserves_memories(self):

        memory_engine.set_memory_enabled(True)

        memory_engine.save_memory(
            "I prefer Python."
        )

        memory_engine.set_memory_enabled(False)

        self.assertEqual(
            len(memory_engine.list_memories()),
            1
        )

        self.assertFalse(
            memory_engine.get_memory_status()["enabled"]
        )

    def test_delete_memory(self):

        memory_engine.set_memory_enabled(True)

        result = memory_engine.save_memory(
            "I prefer Python."
        )

        memory_id = result["memory"]["id"]

        memory_engine.set_memory_enabled(False)

        self.assertTrue(
            memory_engine.delete_memory(memory_id)
        )

        self.assertFalse(
            memory_engine.delete_memory(memory_id)
        )

        self.assertEqual(
            len(memory_engine.list_memories()),
            0
        )

    def test_schema_preserves_settings(self):

        memory_engine.set_memory_enabled(True)

        memory_engine.save_memory(
            "I prefer Python."
        )

        db.init_db()

        status = memory_engine.get_memory_status()

        self.assertTrue(status["enabled"])
        self.assertEqual(status["total_memories"], 1)


if __name__ == "__main__":

    unittest.main(verbosity=2)