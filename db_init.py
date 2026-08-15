import sqlite3
from pathlib import Path

conn: sqlite3.Connection | None = None


def get_connection(db_path: Path) -> sqlite3.Connection:
    """
    Connects to the SQLite database at db_path.
    If the file doesn't exist, SQLite will create it automatically.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(db_path, check_same_thread=False)


def initialize(connection: sqlite3.Connection):
    """
    Creates the videos table if it doesn't already exist and stores the connection.
    """
    global conn
    conn = connection
    sql_create_table = """
    CREATE TABLE IF NOT EXISTS videos (
        id   INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL
    );
    """
    conn.execute(sql_create_table)
    conn.commit()


def get_filename(id: int) -> str:
    query = """
    SELECT name FROM videos WHERE id = ?
    """
    cursor = conn.cursor()
    cursor.execute(query, (id,))
    row = cursor.fetchone()
    return row[0] if row else None


def insert_file(name: str) -> int:
    """
    Inserts a new video filename and returns the new row's ID.
    """
    sql_insert = "INSERT INTO videos (name) VALUES (?);"
    cursor = conn.execute(sql_insert, (name,))
    conn.commit()
    return cursor.lastrowid
