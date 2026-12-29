
import sqlite3

DATABASE = "medicines.db"


def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_database():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_name TEXT NOT NULL,
            dosage TEXT NOT NULL,
            scheduled_at TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            taken_at TEXT,
            snoozed_until TEXT
        )
    """)

    # Upgrade an existing Version 1 database safely
    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(medicines)"
        ).fetchall()
    ]

    if "snoozed_until" not in columns:
        conn.execute(
            "ALTER TABLE medicines ADD COLUMN snoozed_until TEXT"
        )

    conn.commit()
    conn.close()
