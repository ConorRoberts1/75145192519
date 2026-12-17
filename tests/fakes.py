"""Simple in-memory stand-ins for the database and the LLM, used by the agent tests."""

from app.llm import LLMClient, LLMError
from app.models import Movie
from app.repository import MovieRepository


def make_movie(movie_id: int, title: str, year: int, genres: tuple[str, ...], rating: float = 7.0) -> Movie:
    return Movie(
        id=movie_id,
        title=title,
        year=year,
        overview=f"Overview of {title}.",
        director=f"Director of {title}",
        genres=genres,
        cast=("Actor One", "Actor Two"),
        vote_average=rating,
        vote_count=1000,
    )


class FakeMovieRepository(MovieRepository):
    def __init__(self, movies: list[Movie]) -> None:
        self._movies = movies

    def get_by_id(self, movie_id: int) -> Movie | None:
        return next((movie for movie in self._movies if movie.id == movie_id), None)

    def find_by_title(self, title: str) -> Movie | None:
        return next((movie for movie in self._movies if movie.title.lower() == title.strip().lower()), None)

    def search(
        self, genre: str | None = None, year: int | None = None, title: str | None = None, limit: int = 5
    ) -> list[Movie]:
        matches = [
            movie
            for movie in self._movies
            if (genre is None or genre in movie.genres)
            and (year is None or movie.year == year)
            and (title is None or title.lower() in movie.title.lower())
        ]
        return sorted(matches, key=lambda movie: movie.vote_average, reverse=True)[:limit]


class FakeLLMClient(LLMClient):
    """Returns the given replies in order (repeating the last one), or fails if told to.

    Every call is recorded in .calls as (system, user) so tests can check the prompts.
    """

    def __init__(self, *replies: str, fail: bool = False) -> None:
        self._replies = list(replies) or ["A friendly answer."]
        self._fail = fail
        self.calls: list[tuple[str, str]] = []

    def generate(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        if self._fail:
            raise LLMError("model unavailable")
        if len(self._replies) > 1:
            return self._replies.pop(0)
        return self._replies[0]
