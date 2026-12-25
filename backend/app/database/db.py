import os
from pathlib import Path

from backend.app.database.vault_session import VaultSession


DATA_DIR = Path(
    os.getenv("LOCALAPPDATA") or Path.home()
) / "PrivateMindAI"

DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "privatemind.db"

VAULT_PATH = DATA_DIR / "privatemind.vault"

vault = VaultSession(
    VAULT_PATH,
    idle_timeout_seconds=int(
        os.getenv(
            "PRIVATEMIND_IDLE_TIMEOUT_SECONDS",
            "900"
        )
    )
)


def get_connection():

    return vault.get_connection()


def init_db(connection=None):

    owns_connection = connection is None

    conn = (
        get_connection()
        if owns_connection
        else connection
    )

    try:

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL CHECK (
                    length(trim(content)) BETWEEN 1 AND 1000
                ),
                category TEXT NOT NULL DEFAULT 'general',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS memory_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                enabled INTEGER NOT NULL DEFAULT 0
                    CHECK (enabled IN (0, 1))
            );

            INSERT OR IGNORE INTO memory_settings (
                id,
                enabled
            )
            VALUES (1, 0);

            CREATE INDEX IF NOT EXISTS idx_memories_category
            ON memories(category);

            CREATE INDEX IF NOT EXISTS idx_memories_created_at
            ON memories(created_at);
        """)

        conn.commit()

    finally:

        if owns_connection:

            conn.close()

def ensure_memory_schema():

    conn = get_connection()

    try:

        tables = {
            row[0]
            for row in conn.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
            """)
        }

        indexes = {
            row[0]
            for row in conn.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'index'
            """)
        }

        required_tables = {
            "memories",
            "memory_settings"
        }

        required_indexes = {
            "idx_memories_category",
            "idx_memories_created_at"
        }

        schema_ready = (
            required_tables.issubset(tables)
            and required_indexes.issubset(indexes)
        )

        if schema_ready:

            settings = conn.execute("""
                SELECT id
                FROM memory_settings
                WHERE id = 1
            """).fetchone()

            schema_ready = settings is not None

    finally:

        conn.close()

    if schema_ready:
        return False

    init_db()

    return True