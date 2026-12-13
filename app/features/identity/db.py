"""SQLite storage for demo accounts (standard library only). One short-lived connection per use."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, nickname TEXT NOT NULL, nickname_key TEXT NOT NULL UNIQUE,
  pin_salt TEXT NOT NULL, pin_hash TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profiles(
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  display_name TEXT NOT NULL, grade TEXT, chapter TEXT, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS day_plans(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL, goal TEXT NOT NULL, confidence TEXT NOT NULL,
  minutes INTEGER NOT NULL, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS assessments(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  chapter TEXT NOT NULL, grade TEXT NOT NULL, created_at TEXT NOT NULL,
  answers_json TEXT NOT NULL, result_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS progress(
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  chapter TEXT NOT NULL, grade TEXT NOT NULL, data_json TEXT NOT NULL, updated_at TEXT NOT NULL,
  PRIMARY KEY(user_id, chapter, grade));
"""

_ready: set[str] = set()


def init_schema(path: str) -> None:
    """Create the file, its folder and the tables if they are missing."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.executescript(SCHEMA)
        connection.commit()
    finally:
        connection.close()
    _ready.add(path)


@contextmanager
def connect(path: str) -> Iterator[sqlite3.Connection]:
    if path not in _ready or not Path(path).exists():
        init_schema(path)  # also recreates the file if it was wiped while the server ran
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()
