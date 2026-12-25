import sqlite3
import unittest

from backend.app.database.embeddings import (
    init_embeddings,
    pack_vector,
    unpack_vector,
    save_embedding,
    get_embedding
)

from backend.app.engines.embedding_engine import (
    embed_document_chunk
)


class VectorStorageTests(unittest.TestCase):

    def setUp(self):

        self.conn = sqlite3.connect(":memory:")

        self.conn.execute("PRAGMA foreign_keys = ON")

        self.conn.execute("""
            CREATE TABLE document_chunks (
                id INTEGER PRIMARY KEY,
                content TEXT NOT NULL
            )
        """)

        self.conn.execute("""
            INSERT INTO document_chunks (id, content)
            VALUES (1, 'Sample document content')
        """)

        init_embeddings(self.conn)

        self.vector = [1.0] + [0.0] * 383

    def tearDown(self):

        self.conn.close()

    def test_binary_conversion(self):

        packed = pack_vector(self.vector)

        self.assertEqual(len(packed), 1536)

        restored = unpack_vector(packed)

        self.assertEqual(restored, self.vector)

    def test_save_and_retrieve(self):

        save_embedding(
            self.conn,
            1,
            self.vector
        )

        self.conn.commit()

        restored = get_embedding(self.conn, 1)

        self.assertEqual(restored, self.vector)

    def test_duplicate_embedding_update(self):

        save_embedding(self.conn, 1, self.vector)

        new_vector = [0.0, 1.0] + [0.0] * 382

        save_embedding(self.conn, 1, new_vector)

        count = self.conn.execute("""
            SELECT COUNT(*)
            FROM document_embeddings
        """).fetchone()[0]

        self.assertEqual(count, 1)

        self.assertEqual(
            get_embedding(self.conn, 1),
            new_vector
        )

    def test_cascade_delete(self):

        save_embedding(self.conn, 1, self.vector)

        self.conn.execute("""
            DELETE FROM document_chunks
            WHERE id = 1
        """)

        self.assertIsNone(
            get_embedding(self.conn, 1)
        )

    def test_invalid_dimensions(self):

        with self.assertRaises(ValueError):

            pack_vector([1.0, 2.0])

    def test_long_document_embedding(self):

        text = (
            "Artificial intelligence helps computers "
            "perform complex intelligent tasks. "
        ) * 10

        vector = embed_document_chunk(text)

        self.assertEqual(len(vector), 384)

        norm = sum(value * value for value in vector)

        self.assertAlmostEqual(norm, 1.0, places=5)

        print("\nDocument embedding generated successfully.")
        print("Dimensions:", len(vector))


if __name__ == "__main__":
    unittest.main(verbosity=2)