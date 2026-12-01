"""SQLite storage layer: frontier (URL queue), documents (pages), chunks (retrieval units)."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS frontier (
    url    TEXT PRIMARY KEY,           -- normalised URL
    depth  INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'  -- pending | done | blocked | error | skipped
);
CREATE TABLE IF NOT EXISTS documents (
    id           INTEGER PRIMARY KEY,
    url          TEXT UNIQUE NOT NULL,
    domain       TEXT NOT NULL,
    title        TEXT,
    text         TEXT NOT NULL,
    content_hash TEXT UNIQUE NOT NULL,  -- dedupe identical pages served at different URLs
    fetched_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks (
    id     INTEGER PRIMARY KEY,
    doc_id INTEGER NOT NULL REFERENCES documents(id),
    idx    INTEGER NOT NULL,            -- position of chunk within its document
    text   TEXT NOT NULL,
    UNIQUE (doc_id, idx)
);
"""

def connect(path="econ.db"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn
