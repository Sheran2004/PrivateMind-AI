import asyncio
import sqlite3
import unittest
import tempfile

from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from fastapi import HTTPException

from backend.app.api import chat


class HistoryDeletionTests(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):

        self.temporary = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.temporary.cleanup
        )

        self.path = (
            Path(self.temporary.name) / "test.db"
        )

        self.ids = [
            str(uuid4()) for _ in range(3)
        ]

        conn = self.connection()

        conn.executescript("""
            CREATE TABLE conversations (
                id TEXT PRIMARY KEY
            );

            CREATE TABLE messages (
                id INTEGER PRIMARY KEY,
                conversation_id TEXT,
                FOREIGN KEY(conversation_id)
                    REFERENCES conversations(id)
                    ON DELETE CASCADE
            );
        """)

        for item in self.ids:

            conn.execute(
                "INSERT INTO conversations VALUES (?)",
                (item,)
            )

            conn.execute(
                "INSERT INTO messages (conversation_id) VALUES (?)",
                (item,)
            )

        conn.commit()
        conn.close()

        for mock in [
            patch.object(
                chat,
                "get_connection",
                self.connection
            ),
            patch.object(
                chat,
                "chat_lock",
                asyncio.Lock()
            )
        ]:

            mock.start()
            self.addCleanup(mock.stop)

    def connection(self):

        conn = sqlite3.connect(self.path)

        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    def counts(self):

        conn = self.connection()

        try:

            return (
                conn.execute(
                    "SELECT COUNT(*) FROM conversations"
                ).fetchone()[0],
                conn.execute(
                    "SELECT COUNT(*) FROM messages"
                ).fetchone()[0]
            )

        finally:

            conn.close()

    async def test_individual_delete(self):

        result = await chat.delete_conversations(
            chat.DeleteConversationsRequest(
                conversation_ids=[self.ids[0]]
            )
        )

        self.assertEqual(result["deleted"], 1)
        self.assertEqual(self.counts(), (2, 2))

    async def test_selected_delete(self):

        result = await chat.delete_conversations(
            chat.DeleteConversationsRequest(
                conversation_ids=self.ids[:2]
            )
        )

        self.assertEqual(result["deleted"], 2)
        self.assertEqual(self.counts(), (1, 1))

    async def test_delete_all(self):

        result = await chat.delete_conversations(
            chat.DeleteConversationsRequest(
                delete_all=True
            )
        )

        self.assertEqual(result["deleted"], 3)
        self.assertEqual(self.counts(), (0, 0))

    async def test_empty_selection_rejected(self):

        with self.assertRaises(HTTPException):

            await chat.delete_conversations(
                chat.DeleteConversationsRequest()
            )

        self.assertEqual(self.counts(), (3, 3))

    async def test_conflicting_selection_rejected(self):

        with self.assertRaises(HTTPException):

            await chat.delete_conversations(
                chat.DeleteConversationsRequest(
                    conversation_ids=[self.ids[0]],
                    delete_all=True
                )
            )

        self.assertEqual(self.counts(), (3, 3))

    async def test_unknown_conversation(self):

        result = await chat.delete_conversations(
            chat.DeleteConversationsRequest(
                conversation_ids=[uuid4()]
            )
        )

        self.assertEqual(result["deleted"], 0)
        self.assertEqual(self.counts(), (3, 3))


if __name__ == "__main__":

    unittest.main(verbosity=2)