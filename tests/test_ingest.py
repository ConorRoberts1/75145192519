import csv
import json
from pathlib import Path

import pytest

from app.database import get_connection
from app.ingest import extract_directors, ingest, parse_year, top_cast

MOVIE_FIELDS = ["id", "title", "release_date", "overview", "genres", "vote_average", "vote_count"]
CREDIT_FIELDS = ["movie_id", "title", "cast", "crew"]


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def dataset(tmp_path: Path) -> tuple[Path, Path]:
    """A two-movie dataset: one complete movie and one with missing data."""
    movies_csv = tmp_path / "movies.csv"
    credits_csv = tmp_path / "credits.csv"

    _write_csv(
        movies_csv,
        MOVIE_FIELDS,
        [
            {
                "id": "1",
                "title": "Complete Movie",
                "release_date": "2010-07-16",
                "overview": "A movie with all its data.",
                "genres": json.dumps([{"id": 28, "name": "Action"}, {"id": 18, "name": "Drama"}]),
                "vote_average": "8.1",
                "vote_count": "1000",
            },
            {
                "id": "2",
                "title": "Sparse Movie",
                "release_date": "",
                "overview": "",
                "genres": "[]",
                "vote_average": "0",
                "vote_count": "0",
            },
        ],
    )

    # Cast is listed out of billing order to check that top_cast sorts it.
    cast = [{"name": f"Actor {order}", "order": order} for order in [5, 0, 3, 1, 4, 2]]
    crew = [
        {"name": "Director A", "job": "Director"},
        {"name": "Director B", "job": "Director"},
        {"name": "Someone Else", "job": "Producer"},
    ]
    _write_csv(
        credits_csv,
        CREDIT_FIELDS,
        [
            {"movie_id": "1", "title": "Complete Movie", "cast": json.dumps(cast), "crew": json.dumps(crew)},
            {"movie_id": "2", "title": "Sparse Movie", "cast": "[]", "crew": "[]"},
        ],
    )
    return movies_csv, credits_csv


def test_ingest_loads_movies_and_related_tables(dataset, tmp_path):
    db_path = tmp_path / "movies.db"

    stats = ingest(*dataset, db_path=db_path)

    assert (stats.movies, stats.genres, stats.cast_members) == (2, 2, 5)
    conn = get_connection(db_path)
    movie = conn.execute("SELECT * FROM movies WHERE id = 1").fetchone()
    assert movie["title"] == "Complete Movie"
    assert movie["year"] == 2010
    assert movie["director"] == "Director A, Director B"

    cast = [row["actor_name"] for row in conn.execute(
        "SELECT actor_name FROM movie_cast WHERE movie_id = 1 ORDER BY cast_order"
    )]
    assert cast == ["Actor 0", "Actor 1", "Actor 2", "Actor 3", "Actor 4"]

    genres = {row["name"] for row in conn.execute(
        "SELECT g.name FROM genres g JOIN movie_genres mg ON g.id = mg.genre_id WHERE mg.movie_id = 1"
    )}
    assert genres == {"Action", "Drama"}

    rating = conn.execute("SELECT vote_average, vote_count FROM ratings WHERE movie_id = 1").fetchone()
    assert tuple(rating) == (8.1, 1000)
    conn.close()


def test_ingest_stores_missing_values_as_null(dataset, tmp_path):
    db_path = tmp_path / "movies.db"

    ingest(*dataset, db_path=db_path)

    conn = get_connection(db_path)
    movie = conn.execute("SELECT year, overview, director FROM movies WHERE id = 2").fetchone()
    assert tuple(movie) == (None, None, None)
    conn.close()


def test_ingest_can_run_twice(dataset, tmp_path):
    db_path = tmp_path / "movies.db"

    ingest(*dataset, db_path=db_path)
    stats = ingest(*dataset, db_path=db_path)

    assert stats.movies == 2


def test_ingest_raises_when_csv_is_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        ingest(tmp_path / "missing.csv", tmp_path / "missing.csv", db_path=tmp_path / "movies.db")


@pytest.mark.parametrize(
    ("release_date", "expected"),
    [("2010-07-16", 2010), ("1916-09-04", 1916), ("", None)],
)
def test_parse_year(release_date, expected):
    assert parse_year(release_date) == expected


def test_extract_directors_returns_none_without_a_director():
    assert extract_directors(json.dumps([{"name": "X", "job": "Producer"}])) is None


def test_top_cast_limits_size():
    cast = json.dumps([{"name": f"Actor {i}", "order": i} for i in range(10)])
    assert len(top_cast(cast, size=3)) == 3
