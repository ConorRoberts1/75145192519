from pathlib import Path

import pytest

from app.database import create_schema, get_connection
from app.repository import MIN_VOTE_COUNT, SqliteMovieRepository

# (id, title, year, director, genre ids, vote_average, vote_count)
MOVIES = [
    (1, "Inception", 2010, "Christopher Nolan", [28, 878], 8.1, 13752),
    (2, "Batman", 1966, "Leslie H. Martinson", [28], 6.1, 203),
    (3, "Batman", 1989, "Tim Burton", [28], 7.0, 2096),
    (4, "Mad Max: Fury Road", 2015, "George Miller", [28], 7.2, 9427),
    (5, "Obscure Action Film", 2015, "Nobody", [28], 9.9, MIN_VOTE_COUNT - 1),
    (6, "Inside Out", 2015, "Pete Docter", [16], 8.0, 6560),
]
GENRES = [(28, "Action"), (878, "Science Fiction"), (16, "Animation")]


@pytest.fixture
def repo(tmp_path: Path) -> SqliteMovieRepository:
    db_path = tmp_path / "movies.db"
    conn = get_connection(db_path)
    create_schema(conn)
    with conn:
        conn.executemany("INSERT INTO genres (id, name) VALUES (?, ?)", GENRES)
        for movie_id, title, year, director, genre_ids, vote_average, vote_count in MOVIES:
            conn.execute(
                "INSERT INTO movies (id, title, year, overview, director) VALUES (?, ?, ?, ?, ?)",
                (movie_id, title, year, f"Overview of {title}.", director),
            )
            conn.execute(
                "INSERT INTO ratings (movie_id, vote_average, vote_count) VALUES (?, ?, ?)",
                (movie_id, vote_average, vote_count),
            )
            conn.executemany(
                "INSERT INTO movie_genres (movie_id, genre_id) VALUES (?, ?)",
                [(movie_id, genre_id) for genre_id in genre_ids],
            )
        # Inserted out of billing order to check the cast comes back sorted.
        conn.executemany(
            "INSERT INTO movie_cast (movie_id, cast_order, actor_name) VALUES (?, ?, ?)",
            [(1, 1, "Joseph Gordon-Levitt"), (1, 0, "Leonardo DiCaprio")],
        )
    conn.close()
    return SqliteMovieRepository(db_path)


def test_get_by_id_returns_full_movie(repo):
    movie = repo.get_by_id(1)

    assert movie.title == "Inception"
    assert movie.year == 2010
    assert movie.director == "Christopher Nolan"
    assert movie.genres == ("Action", "Science Fiction")
    assert movie.cast == ("Leonardo DiCaprio", "Joseph Gordon-Levitt")
    assert (movie.vote_average, movie.vote_count) == (8.1, 13752)


def test_get_by_id_returns_none_for_unknown_id(repo):
    assert repo.get_by_id(999) is None


def test_find_by_title_ignores_case_and_whitespace(repo):
    assert repo.find_by_title("  inception ").id == 1


def test_find_by_title_prefers_most_voted_duplicate(repo):
    assert repo.find_by_title("Batman").year == 1989


def test_find_by_title_returns_none_for_unknown_title(repo):
    assert repo.find_by_title("Not A Real Movie") is None


def test_search_by_genre_sorts_by_rating(repo):
    titles = [movie.title for movie in repo.search(genre="action")]

    assert titles == ["Inception", "Mad Max: Fury Road", "Batman", "Batman"]


def test_search_by_genre_and_year(repo):
    titles = [movie.title for movie in repo.search(genre="Action", year=2015)]

    assert titles == ["Mad Max: Fury Road"]


def test_search_ignores_movies_with_too_few_votes(repo):
    titles = [movie.title for movie in repo.search(year=2015)]

    assert "Obscure Action Film" not in titles
    assert titles == ["Inside Out", "Mad Max: Fury Road"]


def test_search_by_words_in_title(repo):
    titles = [movie.title for movie in repo.search(title="batman")]

    assert titles == ["Batman", "Batman"]


def test_search_by_title_and_year(repo):
    assert [movie.year for movie in repo.search(title="Batman", year=1989)] == [1989]


def test_search_respects_limit(repo):
    assert len(repo.search(genre="Action", limit=2)) == 2


def test_search_returns_empty_list_when_nothing_matches(repo):
    # The dataset ends in 2017, so "action movies from 2020" finds nothing.
    assert repo.search(genre="Action", year=2020) == []


def test_missing_database_raises_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="app.ingest"):
        SqliteMovieRepository(tmp_path / "missing.db")
