"""The REST API.

Run it from the project root with:
    uvicorn app.main:app --reload
Interactive docs are then at http://localhost:8000/docs
"""

import logging
import os
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from app.agent import MovieAgent
from app.database import DEFAULT_DB_PATH
from app.llm import DEFAULT_BASE_URL, DEFAULT_MODEL, LLMClient, OllamaClient
from app.repository import MovieRepository, SqliteMovieRepository
from app.schemas import ChatRequest, ChatResponse, HealthResponse, MovieOut

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logging.getLogger("httpx2").setLevel(logging.WARNING)  # hide one log line per LLM request
logger = logging.getLogger(__name__)

app = FastAPI(
    title="MovieHelper",
    description="Ask questions about movies. Answers combine data from a SQLite movie database "
    "with conversational replies from an open-source LLM (llama3.2 via Ollama).",
    version="1.0.0",
)


# --- Dependencies ---------------------------------------------------------------
# Each is created once (lru_cache) and handed to the endpoints by FastAPI.
# Tests replace them with fakes through app.dependency_overrides.


@lru_cache
def get_repository() -> MovieRepository:
    return SqliteMovieRepository(os.getenv("MOVIES_DB_PATH", DEFAULT_DB_PATH))


@lru_cache
def get_llm() -> LLMClient:
    return OllamaClient(
        base_url=os.getenv("OLLAMA_BASE_URL", DEFAULT_BASE_URL),
        model=os.getenv("LLM_MODEL", DEFAULT_MODEL),
    )


def get_agent(
    repository: MovieRepository = Depends(get_repository),
    llm: LLMClient = Depends(get_llm),
) -> MovieAgent:
    return MovieAgent(repository, llm)


@app.exception_handler(FileNotFoundError)
def database_missing(request: Request, error: FileNotFoundError) -> JSONResponse:
    logger.error("%s", error)
    return JSONResponse(status_code=503, content={"detail": str(error)})


# --- Endpoints ------------------------------------------------------------------
# Plain "def" (not "async def") because the database and LLM calls block:
# FastAPI runs plain functions in a thread pool, so one slow LLM reply
# does not hold up other requests.


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, agent: MovieAgent = Depends(get_agent)) -> ChatResponse:
    """Ask a question about movies, e.g. "tell me about Inception"."""
    reply = agent.ask(request.message)
    logger.info("Answered %r as %s using %d movie(s)", request.message, reply.intent, len(reply.movies))
    return ChatResponse(
        answer=reply.answer,
        intent=reply.intent,
        movies=[MovieOut.model_validate(movie) for movie in reply.movies],
    )


@app.get("/movies/{movie_id}", response_model=MovieOut)
def get_movie(movie_id: int, repository: MovieRepository = Depends(get_repository)) -> MovieOut:
    """Get one movie's details straight from the database (no LLM)."""
    movie = repository.get_by_id(movie_id)
    if movie is None:
        raise HTTPException(status_code=404, detail=f"No movie with id {movie_id}")
    return MovieOut.model_validate(movie)


@app.get("/health", response_model=HealthResponse)
def health(repository: MovieRepository = Depends(get_repository)) -> HealthResponse:
    """Check that the API is running and the movie database is available (503 if not)."""
    return HealthResponse(status="ok")
