import pytest
from fastapi.testclient import TestClient

from app.main import app, get_llm, get_repository
from tests.fakes import FakeLLMClient, FakeMovieRepository, make_movie

MOVIES = [
    make_movie(1, "Inception", 2010, ("Action", "Science Fiction"), rating=8.1),
    make_movie(2, "Mad Max: Fury Road", 2015, ("Action",), rating=7.2),
]


def use_fakes(llm: FakeLLMClient) -> TestClient:
    """A test client whose app uses an in-memory database and the given fake LLM."""
    app.dependency_overrides[get_repository] = lambda: FakeMovieRepository(MOVIES)
    app.dependency_overrides[get_llm] = lambda: llm
    return TestClient(app)


@pytest.fixture
def client() -> TestClient:
    return use_fakes(FakeLLMClient("A friendly answer."))


@pytest.fixture(autouse=True)
def clear_overrides():
    """Remove the fakes after every test so tests cannot affect each other."""
    yield
    app.dependency_overrides.clear()


# --- POST /chat -------------------------------------------------------------------


def test_chat_returns_answer_intent_and_movies(client):
    response = client.post("/chat", json={"message": "tell me about Inception"})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "A friendly answer."
    assert body["intent"] == "movie_info"
    assert body["movies"][0]["title"] == "Inception"
    assert body["movies"][0]["genres"] == ["Action", "Science Fiction"]


def test_chat_handles_the_brief_example_for_2020(client):
    response = client.post("/chat", json={"message": "recommend action movies from 2020"})

    body = response.json()
    assert response.status_code == 200
    assert body["intent"] == "recommend"
    assert "2017" in body["answer"]
    assert [movie["title"] for movie in body["movies"]] == ["Inception", "Mad Max: Fury Road"]


def test_chat_still_answers_when_llm_is_down():
    client = use_fakes(FakeLLMClient(fail=True))

    response = client.post("/chat", json={"message": "tell me about Inception"})

    assert response.status_code == 200
    assert "Inception (2010)" in response.json()["answer"]


@pytest.mark.parametrize("body", [{"message": ""}, {"message": "   "}, {"message": "x" * 501}, {}])
def test_chat_rejects_invalid_requests(client, body):
    assert client.post("/chat", json=body).status_code == 422


# --- GET /movies/{id} -------------------------------------------------------------


def test_get_movie_returns_details(client):
    response = client.get("/movies/1")

    assert response.status_code == 200
    assert response.json()["title"] == "Inception"
    assert response.json()["director"] == "Director of Inception"


def test_get_movie_returns_404_for_unknown_id(client):
    response = client.get("/movies/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "No movie with id 999"}


# --- GET /health and a missing database -------------------------------------------


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_missing_database_returns_503(tmp_path, monkeypatch):
    monkeypatch.setenv("MOVIES_DB_PATH", str(tmp_path / "missing.db"))
    get_repository.cache_clear()  # make the app build a fresh repository from the setting

    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert "python -m app.ingest" in response.json()["detail"]
    get_repository.cache_clear()
