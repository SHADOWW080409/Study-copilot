import sqlite3
import json
from pathlib import Path

DB_PATH = Path("study.db")

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                page_num INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding TEXT NOT NULL
            )
        """)

def save_chunks(filename: str, rows: list[tuple[int, str, list[float]]]):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM chunks WHERE filename = ?", (filename,))
        conn.executemany(
            "INSERT INTO chunks (filename, page_num, content, embedding) VALUES (?, ?, ?, ?)",
            [(filename, page, text, json.dumps(vec)) for page, text, vec in rows],
        )

def get_all_chunks(filename: str | None = None):
    with sqlite3.connect(DB_PATH) as conn:
        if filename:
            cur = conn.execute(
                "SELECT filename, page_num, content, embedding FROM chunks WHERE filename = ?",
                (filename,),
            )
        else:
            cur = conn.execute("SELECT filename, page_num, content, embedding FROM chunks")
        return [
            {"filename": r[0], "page": r[1], "content": r[2], "embedding": json.loads(r[3])}
            for r in cur.fetchall()
        ]

def list_documents() -> list[str]:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("SELECT DISTINCT filename FROM chunks ORDER BY filename")
        return [r[0] for r in cur.fetchall()]
