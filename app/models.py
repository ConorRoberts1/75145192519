"""Domain objects shared across the application."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Movie:
    id: int
    title: str
    year: int | None
    overview: str | None
    director: str | None
    genres: tuple[str, ...]
    cast: tuple[str, ...]  # top-billed actors, in billing order
    vote_average: float
    vote_count: int
