import pytest

from app.parser import Intent, ParsedQuery, parse_query


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # The two examples from the brief
        ("recommend action movies from 2020", ParsedQuery(Intent.RECOMMEND, genre="Action", year=2020)),
        ("tell me about Inception", ParsedQuery(Intent.MOVIE_INFO, title="Inception")),
        # Other ways of asking about one movie
        ("Can you tell me about the dark knight?", ParsedQuery(Intent.MOVIE_INFO, title="the dark knight")),
        ("who directed Pulp Fiction?", ParsedQuery(Intent.MOVIE_INFO, title="Pulp Fiction")),
        ("What's Fight Club about", ParsedQuery(Intent.MOVIE_INFO, title="Fight Club")),
        ("who starred in Titanic", ParsedQuery(Intent.MOVIE_INFO, title="Titanic")),
        ("info on The Matrix", ParsedQuery(Intent.MOVIE_INFO, title="The Matrix")),
        ("tell me about the movie Avatar", ParsedQuery(Intent.MOVIE_INFO, title="Avatar")),
        # Titles containing words that could be mistaken for other signals
        ("tell me about Top Gun", ParsedQuery(Intent.MOVIE_INFO, title="Top Gun")),
        ("tell me about Star Wars", ParsedQuery(Intent.MOVIE_INFO, title="Star Wars")),
        # Other ways of asking for recommendations
        ("best sci-fi films", ParsedQuery(Intent.RECOMMEND, genre="Science Fiction")),
        ("any good comedies from 2010", ParsedQuery(Intent.RECOMMEND, genre="Comedy", year=2010)),
        ("suggest a war movie", ParsedQuery(Intent.RECOMMEND, genre="War")),
        ("horror 1980", ParsedQuery(Intent.RECOMMEND, genre="Horror", year=1980)),
        ("what should i watch tonight", ParsedQuery(Intent.RECOMMEND)),
        # Nothing recognisable
        ("hello", ParsedQuery(Intent.UNKNOWN)),
        ("", ParsedQuery(Intent.UNKNOWN)),
    ],
)
def test_parse_query(text, expected):
    assert parse_query(text) == expected
