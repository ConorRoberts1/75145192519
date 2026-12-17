"""Read access to the movie data.

MovieRepository is the interface the rest of the application depends on.
SqliteMovieRepository implements it on top of the SQLite database.
"""

import sqlite3
from abc import ABC, abstractmethod
from contextlib import closing
from pathlib import Path

from app.database import DEFAULT_DB_PATH, get_connection
from app.models import Movie

# Ratings based on very few votes are unreliable (a single 10/10 vote would
# top the chart), so recommendations ignore movies below this threshold.
MIN_VOTE_COUNT = 50

# A filter that is None is switched off by the "IS NULL OR" part.
SEARCH_SQL = """
    SELECT m.id
    FROM movies m
    JOIN ratings r ON r.movie_id = m.id
    WHERE r.vote_count >= :min_votes
      AND (:year IS NULL OR m.year = :year)
      AND (:title IS NULL OR m.title LIKE '%' || :title || '%')
      AND (:genre IS NULL OR m.id IN (
            SELECT mg.movie_id
            FROM movie_genres mg
            JOIN genres g ON g.id = mg.genre_id
            WHERE g.name = :genre COLLATE NOCASE))
    ORDER BY r.vote_average DESC, r.vote_count DESC
    LIMIT :limit
"""


class MovieRepository(ABC):
    """Read-only access to movies, independent of how they are stored."""

    @abstractmethod
    def get_by_id(self, movie_id: int) -> Movie | None:
        """Return the movie with this id, or None if there is none."""

    @abstractmethod
    def find_by_title(self, title: str) -> Movie | None:
        """Return the movie with this title (ignoring case), or None.

        If several movies share the title, return the one with the most votes.
        """

    @abstractmethod
    def search(
        self, genre: str | None = None, year: int | None = None, title: str | None = None, limit: int = 5
    ) -> list[Movie]:
        """Return the highest-rated movies matching every filter given.

        title matches any movie whose title contains it, e.g. "harry potter".
        """


class SqliteMovieRepository(MovieRepository):
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        # sqlite3.connect would silently create an empty database file,
        # so check first and fail with a helpful message instead.
        if not Path(db_path).exists():
            raise FileNotFoundError(f"Database not found at {db_path}. Run 'python -m app.ingest' first.")
        self._db_path = db_path

    def get_by_id(self, movie_id: int) -> Movie | None:
        with closing(get_connection(self._db_path)) as conn:
            return self._load_movie(conn, movie_id)

    def find_by_title(self, title: str) -> Movie | None:
        with closing(get_connection(self._db_path)) as conn:
            row = conn.execute(
                """
                SELECT m.id
                FROM movies m
                JOIN ratings r ON r.movie_id = m.id
                WHERE m.title = ? COLLATE NOCASE
                ORDER BY r.vote_count DESC
                LIMIT 1
                """,
                (title.strip(),),
            ).fetchone()
            if row is None:
                return None
            return self._load_movie(conn, row["id"])

    def search(
        self, genre: str | None = None, year: int | None = None, title: str | None = None, limit: int = 5
    ) -> list[Movie]:
        params = {"min_votes": MIN_VOTE_COUNT, "genre": genre, "year": year, "title": title, "limit": limit}
        with closing(get_connection(self._db_path)) as conn:
            rows = conn.execute(SEARCH_SQL, params).fetchall()
            return [self._load_movie(conn, row["id"]) for row in rows]

    def _load_movie(self, conn: sqlite3.Connection, movie_id: int) -> Movie | None:
        """Load one movie with its rating, genres and cast."""
        movie = conn.execute(
            """
            SELECT m.id, m.title, m.year, m.overview, m.director, r.vote_average, r.vote_count
            FROM movies m
            JOIN ratings r ON r.movie_id = m.id
            WHERE m.id = ?
            """,
            (movie_id,),
        ).fetchone()
        if movie is None:
            return None

        genres = conn.execute(
            """
            SELECT g.name
            FROM genres g
            JOIN movie_genres mg ON mg.genre_id = g.id
            WHERE mg.movie_id = ?
            ORDER BY g.name
            """,
            (movie_id,),
        ).fetchall()
        cast = conn.execute(
            "SELECT actor_name FROM movie_cast WHERE movie_id = ? ORDER BY cast_order",
            (movie_id,),
        ).fetchall()

        return Movie(
            id=movie["id"],
            title=movie["title"],
            year=movie["year"],
            overview=movie["overview"],
            director=movie["director"],
            genres=tuple(row["name"] for row in genres),
            cast=tuple(row["actor_name"] for row in cast),
            vote_average=movie["vote_average"],
            vote_count=movie["vote_count"],
        )
