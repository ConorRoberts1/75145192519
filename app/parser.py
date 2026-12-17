"""Rule-based parsing of a user's message into an intent and search filters."""

import logging
import re
from dataclasses import dataclass
from enum import StrEnum

logger = logging.getLogger(__name__)


class Intent(StrEnum):
    MOVIE_INFO = "movie_info"  # "tell me about Inception"
    RECOMMEND = "recommend"  # "recommend action movies from 2020"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ParsedQuery:
    intent: Intent
    title: str | None = None
    genre: str | None = None
    year: int | None = None


# Words a user might type, mapped to the genre names stored in the database.
GENRE_WORDS = {
    "action": "Action",
    "adventure": "Adventure",
    "adventures": "Adventure",
    "animated": "Animation",
    "animation": "Animation",
    "comedy": "Comedy",
    "comedies": "Comedy",
    "crime": "Crime",
    "documentary": "Documentary",
    "documentaries": "Documentary",
    "drama": "Drama",
    "dramas": "Drama",
    "family": "Family",
    "fantasy": "Fantasy",
    "foreign": "Foreign",
    "history": "History",
    "historical": "History",
    "horror": "Horror",
    "music": "Music",
    "musical": "Music",
    "mystery": "Mystery",
    "romance": "Romance",
    "romantic": "Romance",
    "science fiction": "Science Fiction",
    "sci-fi": "Science Fiction",
    "scifi": "Science Fiction",
    "thriller": "Thriller",
    "thrillers": "Thriller",
    "tv movie": "TV Movie",
    "war": "War",
    "western": "Western",
    "westerns": "Western",
}

# Signs that the user wants suggestions rather than one specific movie.
RECOMMEND_PATTERN = re.compile(r"\b(recommend|suggest|should i watch|movies|films)\b", re.IGNORECASE)

# Ways of asking about one movie. The (?P<title>...) group captures its title.
TITLE_PATTERNS = [
    re.compile(r"tell me about (?P<title>.+)", re.IGNORECASE),
    re.compile(r"what(?: is|'s) (?P<title>.+?) about", re.IGNORECASE),
    re.compile(r"who directed (?P<title>.+)", re.IGNORECASE),
    re.compile(r"who (?:is|was|stars|starred|acts|acted) in (?P<title>.+)", re.IGNORECASE),
    re.compile(r"(?:info|information|details) (?:on|about) (?P<title>.+)", re.IGNORECASE),
]

YEAR_PATTERN = re.compile(r"\b(19\d\d|20\d\d)\b")


def parse_query(text: str) -> ParsedQuery:
    """Work out what the user is asking for."""
    genre = find_genre(text)
    year = find_year(text)
    title = find_title(text)

    if RECOMMEND_PATTERN.search(text):
        result = ParsedQuery(Intent.RECOMMEND, genre=genre, year=year)
    elif title:
        result = ParsedQuery(Intent.MOVIE_INFO, title=title)
    elif genre or year:
        result = ParsedQuery(Intent.RECOMMEND, genre=genre, year=year)
    else:
        result = ParsedQuery(Intent.UNKNOWN)

    logger.info("Parsed %r as %s", text, result)
    return result


def find_genre(text: str) -> str | None:
    """Return the first genre mentioned in the text, or None."""
    lowered = text.lower()
    for word, genre in GENRE_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", lowered):
            return genre
    return None


def find_year(text: str) -> int | None:
    """Return a four-digit year (1900-2099) mentioned in the text, or None."""
    match = YEAR_PATTERN.search(text)
    return int(match.group(1)) if match else None


def find_title(text: str) -> str | None:
    """Return the movie title from phrases like 'tell me about X', or None."""
    for pattern in TITLE_PATTERNS:
        match = pattern.search(text)
        if match:
            title = match.group("title").strip(" \"'?!.")
            title = re.sub(r"^the (?:movie|film) ", "", title, flags=re.IGNORECASE)
            return title or None
    return None
