from backend.app.database.db import get_connection


def init_documents(connection=None):

    owns_connection = connection is None

    conn = (
        get_connection()
        if owns_connection
        else connection
    )

    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                total_chunks INTEGER DEFAULT 0,
                sha256 TEXT UNIQUE NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS document_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL,
                page_number INTEGER NOT NULL,
                content TEXT NOT NULL,
                FOREIGN KEY (document_id)
                    REFERENCES documents(id)
                    ON DELETE CASCADE
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS document_search
            USING fts5(
                chunk_id UNINDEXED,
                document_id UNINDEXED,
                content
            );
        """)

        conn.commit()

    finally:

        if owns_connection:

            conn.close()