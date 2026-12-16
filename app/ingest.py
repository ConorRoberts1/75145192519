"""Load the TMDB 5000 Movie Dataset CSVs into the SQLite database.

Usage (from the project root):
    python -m app.ingest
"""

import csv
import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

from app.database import DEFAULT_DB_PATH, PROJECT_ROOT, create_schema, get_connection

logger = logging.getLogger(__name__)

DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_MOVIES_CSV = DATA_DIR / "tmdb_5000_movies.csv"
DEFAULT_CREDITS_CSV = DATA_DIR / "tmdb_5000_credits.csv"
TOP_CAST_SIZE = 5


@dataclass(frozen=True)
class IngestStats:
    movies: int
    genres: int
    cast_members: int


def parse_year(release_date: str) -> int | None:
    """Return the year from a 'YYYY-MM-DD' date, or None if the date is missing."""
    if not release_date:
        return None
    return int(release_date[:4])


def parse_genres(genres_json: str) -> list[tuple[int, str]]:
    """Return (genre_id, genre_name) pairs from TMDB's JSON genre list."""
    return [(genre["id"], genre["name"]) for genre in json.loads(genres_json)]


def extract_directors(crew_json: str) -> str | None:
    """Return every director, comma-separated, or None if the crew lists none."""
    names = [member["name"] for member in json.loads(crew_json) if member["job"] == "Director"]
    unique_names = list(dict.fromkeys(names))  # drop duplicates, keep order
    return ", ".join(unique_names) or None


def top_cast(cast_json: str, size: int = TOP_CAST_SIZE) -> list[str]:
    """Return the names of the top-billed actors, in billing order."""
    cast = sorted(json.loads(cast_json), key=lambda member: member["order"])
    return [member["name"] for member in cast[:size]]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def ingest(
    movies_csv: Path = DEFAULT_MOVIES_CSV,
    credits_csv: Path = DEFAULT_CREDITS_CSV,
    db_path: Path = DEFAULT_DB_PATH,
) -> IngestStats:
    """Rebuild the database at db_path from the two TMDB CSV files."""
    for path in (movies_csv, credits_csv):
        if not path.exists():
            raise FileNotFoundError(f"Dataset file not found: {path}")

    # Parse everything before touching the database, so bad input
    # never leaves an existing database deleted or half-written.
    credits_by_id = {row["movie_id"]: row for row in _read_csv(credits_csv)}

    movie_rows = []
    rating_rows = []
    genre_names: dict[int, str] = {}
    movie_genre_rows = []
    cast_rows = []

    for row in _read_csv(movies_csv):
        movie_id = int(row["id"])
        credits = credits_by_id.get(row["id"])
        if credits is None:
            logger.warning("No credits found for movie %d (%s)", movie_id, row["title"])

        director = extract_directors(credits["crew"]) if credits else None
        movie_rows.append(
            (movie_id, row["title"], parse_year(row["release_date"]), row["overview"] or None, director)
        )
        rating_rows.append((movie_id, float(row["vote_average"]), int(row["vote_count"])))

        for genre_id, genre_name in parse_genres(row["genres"]):
            genre_names[genre_id] = genre_name
            movie_genre_rows.append((movie_id, genre_id))

        if credits:
            for position, actor_name in enumerate(top_cast(credits["cast"])):
                cast_rows.append((movie_id, position, actor_name))

    # Rebuild from scratch so running the script twice is safe.
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)

    conn = get_connection(db_path)
    try:
        create_schema(conn)
        with conn:  # one transaction: commits on success, rolls back on error
            conn.executemany(
                "INSERT INTO movies (id, title, year, overview, director) VALUES (?, ?, ?, ?, ?)",
                movie_rows,
            )
            conn.executemany("INSERT INTO genres (id, name) VALUES (?, ?)", genre_names.items())
            conn.executemany(
                "INSERT INTO movie_genres (movie_id, genre_id) VALUES (?, ?)", movie_genre_rows
            )
            conn.executemany(
                "INSERT INTO ratings (movie_id, vote_average, vote_count) VALUES (?, ?, ?)",
                rating_rows,
            )
            conn.executemany(
                "INSERT INTO movie_cast (movie_id, cast_order, actor_name) VALUES (?, ?, ?)",
                cast_rows,
            )
    finally:
        conn.close()

    stats = IngestStats(movies=len(movie_rows), genres=len(genre_names), cast_members=len(cast_rows))
    logger.info(
        "Loaded %d movies, %d genres and %d cast entries into %s",
        stats.movies,
        stats.genres,
        stats.cast_members,
        db_path,
    )
    return stats


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        ingest()
    except FileNotFoundError as error:
        logger.error("%s. Download the TMDB 5000 dataset into the data/ folder.", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
