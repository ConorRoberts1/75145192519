"""SQLite connection handling and schema for the movie database."""

import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "movies.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS movies (
    id        INTEGER PRIMARY KEY,  -- TMDB movie id
    title     TEXT NOT NULL,
    year      INTEGER,              -- NULL when the release date is unknown
    overview  TEXT,
    director  TEXT                  -- comma-separated when there are several
);

CREATE TABLE IF NOT EXISTS genres (
    id   INTEGER PRIMARY KEY,       -- TMDB genre id
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS movie_genres (
    movie_id INTEGER NOT NULL REFERENCES movies (id) ON DELETE CASCADE,
    genre_id INTEGER NOT NULL REFERENCES genres (id),
    PRIMARY KEY (movie_id, genre_id)
);

-- TMDB provides one aggregate rating per movie, not individual user ratings.
CREATE TABLE IF NOT EXISTS ratings (
    movie_id     INTEGER PRIMARY KEY REFERENCES movies (id) ON DELETE CASCADE,
    vote_average REAL NOT NULL,
    vote_count   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS movie_cast (
    movie_id   INTEGER NOT NULL REFERENCES movies (id) ON DELETE CASCADE,
    cast_order INTEGER NOT NULL,    -- 0 = top billed
    actor_name TEXT NOT NULL,
    PRIMARY KEY (movie_id, cast_order)
);

CREATE INDEX IF NOT EXISTS idx_movies_year ON movies (year);
CREATE INDEX IF NOT EXISTS idx_movies_title ON movies (title COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_movie_genres_genre ON movie_genres (genre_id);
"""


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a connection with dict-like rows and foreign keys enforced."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """Create all tables and indexes if they do not already exist."""
    conn.executescript(SCHEMA)
