"""The JSON shapes the API accepts and returns.

FastAPI uses these to validate requests and to generate the docs at /docs.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.parser import Intent


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(
        min_length=1,
        max_length=500,
        description="A question or request about movies.",
        examples=["recommend action movies from 2020", "tell me about Inception"],
    )


class MovieOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # allows building it from a Movie

    id: int
    title: str
    year: int | None
    overview: str | None
    director: str | None
    genres: list[str]
    cast: list[str] = Field(description="Top-billed actors, in billing order.")
    vote_average: float = Field(description="Average TMDB rating out of 10.")
    vote_count: int


class ChatResponse(BaseModel):
    answer: str = Field(description="The agent's conversational answer.")
    intent: Intent = Field(description="What the agent understood the user wanted.")
    movies: list[MovieOut] = Field(description="The movies from the database the answer is based on.")


class HealthResponse(BaseModel):
    status: str
