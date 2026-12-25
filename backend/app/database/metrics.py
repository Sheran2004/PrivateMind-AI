from backend.app.database.db import get_connection


def init_metrics(connection=None):

    owns_connection = connection is None

    conn = (
        get_connection()
        if owns_connection
        else connection
    )

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS inference_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                requested_model TEXT NOT NULL,
                selected_model TEXT,
                execution_mode TEXT,
                status TEXT NOT NULL,
                duration_seconds REAL,
                tokens_generated INTEGER,
                tokens_per_second REAL,
                initial_ram_used_gb REAL,
                peak_ram_used_gb REAL,
                initial_vram_used_gb REAL,
                peak_vram_used_gb REAL,
                sample_count INTEGER DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()

    finally:

        if owns_connection:

            conn.close()


def save_inference_run(data):

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO inference_runs (
                requested_model,
                selected_model,
                execution_mode,
                status,
                duration_seconds,
                tokens_generated,
                tokens_per_second,
                initial_ram_used_gb,
                peak_ram_used_gb,
                initial_vram_used_gb,
                peak_vram_used_gb,
                sample_count
            )
            VALUES (
                :requested_model,
                :selected_model,
                :execution_mode,
                :status,
                :duration_seconds,
                :tokens_generated,
                :tokens_per_second,
                :initial_ram_used_gb,
                :peak_ram_used_gb,
                :initial_vram_used_gb,
                :peak_vram_used_gb,
                :sample_count
            )
        """, data)

        conn.commit()

    finally:
        conn.close()