# MovieHelper

A REST API for a conversational movie assistant. Ask it things like *"tell me about Inception"* or *"recommend action movies from 2020"* and it answers in plain English.

Every answer is built from real data: the API looks the movies up in a local **SQLite** database (the [TMDB 5000 Movie Dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata)), then an open-source LLM (**llama3.2**, run locally with [Ollama](https://ollama.com)) turns those results into a conversational reply.

- [Setup](#setup)
- [Using the API](#using-the-api)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Testing](#testing)
- [Limitations and what's incomplete](#limitations-and-whats-incomplete)
- [What I'd do next](#what-id-do-next)

---

## Setup

**You need:** Python 3.11 or newer, and [Ollama](https://ollama.com) for the LLM.

**1. Install the dependencies**

```bash
git clone <this repository's URL>
cd <repository folder>
python3 -m venv .venv               # Windows: python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**2. Download the dataset into `data/`**

The dataset is not committed to the repository. Its official source is [Kaggle](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata) (needs a login). The same two files are available without a login from a Hugging Face mirror:

```bash
curl -L -o data/tmdb_5000_movies.csv  https://huggingface.co/datasets/jyshbgde/cinescopeDataset/resolve/main/tmdb_5000_movies.csv
curl -L -o data/tmdb_5000_credits.csv https://huggingface.co/datasets/jyshbgde/cinescopeDataset/resolve/main/tmdb_5000_credits.csv
```

**3. Load it into SQLite**

```bash
python -m app.ingest
# ... INFO __main__: Loaded 4803 movies, 20 genres and 23594 cast entries into .../data/movies.db
```

This takes about a second and can be re-run at any time: it rebuilds `data/movies.db` from scratch.

**4. Download the LLM**

Install Ollama from [ollama.com](https://ollama.com) (on Linux: `curl -fsSL https://ollama.com/install.sh | sh`), then:

```bash
ollama pull llama3.2      # about 2 GB
```

Ollama runs in the background after installing. If it isn't running, start it with `ollama serve`.

**5. Start the API**

```bash
uvicorn app.main:app --reload
```

The API is now at `http://localhost:8000`, with interactive documentation at **http://localhost:8000/docs**, where every endpoint can be tried from the browser.

**Optional settings** (environment variables):

| Variable | Default | Purpose |
|---|---|---|
| `MOVIES_DB_PATH` | `data/movies.db` | Where the SQLite database is |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Where Ollama is running |
| `LLM_MODEL` | `llama3.2` | Which Ollama model to use |
| `LOG_LEVEL` | `INFO` | Logging detail (`DEBUG`, `INFO`, `WARNING`…) |

---

## Using the API

| Endpoint | What it does |
|---|---|
| `POST /chat` | Ask a question in plain English. Returns the answer, what the agent understood, and the movies the answer is based on. |
| `GET /movies/{id}` | One movie's full details, straight from the database (no LLM). |
| `GET /health` | Checks the API is up and the database is available. |

Movie ids are TMDB's own ids (e.g. The Matrix is `603`), so they aren't numbered 1, 2, 3…. Every movie returned by `/chat` includes its `id`, ready to use with `/movies/{id}`.

### Sample requests and responses

These are real responses. The LLM's wording varies a little from run to run; the movies don't.

**Asking about a movie**

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "tell me about Inception"}'
```

```json
{
  "answer": "Inception is a 2010 film directed by Christopher Nolan, starring Leonardo DiCaprio, Joseph Gordon-Levitt, Ellen Page, Tom Hardy, and Ken Watanabe.",
  "intent": "movie_info",
  "movies": [
    {
      "id": 27205,
      "title": "Inception",
      "year": 2010,
      "overview": "Cobb, a skilled thief who commits corporate espionage by infiltrating the subconscious of his targets is offered a chance to regain his old life as payment for a task considered to be impossible: \"inception\", the implantation of another person's idea into a target's subconscious.",
      "director": "Christopher Nolan",
      "genres": ["Action", "Adventure", "Mystery", "Science Fiction", "Thriller"],
      "cast": ["Leonardo DiCaprio", "Joseph Gordon-Levitt", "Ellen Page", "Tom Hardy", "Ken Watanabe"],
      "vote_average": 8.1,
      "vote_count": 13752
    }
  ]
}
```

**Recommendations, including a year the dataset doesn't cover**

The dataset ends in 2017, so instead of returning nothing the agent says so and suggests the best action movies from any year:

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "recommend action movies from 2020"}'
```

```json
{
  "answer": "I couldn't find any action movies from 2020: my data covers movies released up to 2017. Here are the best-rated action movies from any year instead.\n\nHere are the top-rated action movies:\n\n1. The Dark Knight (2008) - Batman raises the stakes in his war on crime.\n2. The Empire Strikes Back (1980) - Luke Skywalker learns the ways of the Jedi from aging master Yoda.\n3. Seven Samurai (1954) - A samurai answers a village's request for protection after he falls on hard times.\n4. Inception (2010) - Cobb, a skilled thief, is offered a chance to regain his old life by performing an impossible task.\n5. The Lord of the Rings: The Return of the King (2003) - Aragorn, Gandalf, and the fellowship struggle to save Gondor from Sauron's forces.",
  "intent": "recommend",
  "movies": [
    { "id": 155, "title": "The Dark Knight", "year": 2008, "...": "..." },
    { "id": 1891, "title": "The Empire Strikes Back", "year": 1980, "...": "..." },
    { "id": 346, "title": "Seven Samurai", "year": 1954, "...": "..." },
    { "id": 27205, "title": "Inception", "year": 2010, "...": "..." },
    { "id": 122, "title": "The Lord of the Rings: The Return of the King", "year": 2003, "...": "..." }
  ]
}
```

*(Movie details trimmed: each movie has the same fields as in the first example.)*

**Asking for one movie from a series**

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "recommend me the highest rated harry potter film"}'
```

```json
{
  "answer": "The highest rated Harry Potter film is Harry Potter and the Prisoner of Azkaban (2004) with a rating of 7.7/10 from 5877 votes.",
  "intent": "recommend",
  "movies": [{ "id": 673, "title": "Harry Potter and the Prisoner of Azkaban", "year": 2004, "...": "..." }]
}
```

**A question that isn't about movies**

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "what'\''s the weather like?"}'
```

```json
{
  "answer": "I can tell you about a movie or recommend some. Try 'tell me about Inception' or 'recommend comedies from 2010'.",
  "intent": "unknown",
  "movies": []
}
```

**One movie by id**

```bash
curl http://localhost:8000/movies/603
```

```json
{
  "id": 603,
  "title": "The Matrix",
  "year": 1999,
  "overview": "Set in the 22nd century, The Matrix tells the story of a computer hacker who joins a group of underground insurgents fighting the vast and powerful computers who now rule the earth.",
  "director": "Lilly Wachowski, Lana Wachowski",
  "genres": ["Action", "Science Fiction"],
  "cast": ["Keanu Reeves", "Laurence Fishburne", "Carrie-Anne Moss", "Hugo Weaving", "Gloria Foster"],
  "vote_average": 7.9,
  "vote_count": 8907
}
```

**Errors**

| Situation | Status | Response |
|---|---|---|
| Unknown movie id | `404` | `{"detail": "No movie with id 1"}` |
| Empty or over-long message, or a non-numeric id | `422` | FastAPI's validation details |
| Database not built yet | `503` | `{"detail": "Database not found at .../movies.db. Run 'python -m app.ingest' first."}` |
| LLM not running | `200` | Still answers: a plain reply built from the database results |

---

## How it works

The core idea: **the database supplies the facts and the LLM supplies the conversation.** The LLM never answers from its own knowledge; it only rewords movies the database returned, and its output is checked before it is used.

```
POST /chat  "recommend action movies from 2020"
   │
   ▼
1. Understand   Rules (parser.py): intent, genre, year, title words, how many movies
                  → RECOMMEND, genre=Action, year=2020, count=5
                If the rules find nothing specific, the LLM reads the message instead and
                returns JSON, which is validated field by field before it is used.
   │
   ▼
2. Retrieve     SQLite (repository.py): the best-rated matches
                  → nothing from 2020 (the data ends in 2017), so the best action movies from any year
   │
   ▼
3. Respond      LLM (llama3.2): writes a short, friendly answer using ONLY those movies
                Then checked in code: if any of the movies is missing from the answer, the
                LLM's answer is discarded and a plain answer is built from the data instead.
```

### Combining structured data with the LLM

- **Rules first, LLM as a fallback for understanding.** This is a hybrid NLU approach: rule-based intent classification and slot filling (genre, year, title words, how many movies), with the LLM handling messages the rules can't. Common phrasings ("tell me about X", "recommend comedies from 2010") are handled by regular expressions and a genre dictionary: instant, predictable and easy to test. Only messages the rules can't make sense of (e.g. *"something to make me laugh"*) go to the LLM, which returns JSON.
- **The LLM's understanding is validated, never trusted as-is.** Genres must be one of the 20 in the database. Years and title words are only accepted if the user actually typed them (in testing, the model invented a year for *"something with spaceships"*).
- **Grounded answers.** The prompt gives the LLM the retrieved movies as its only source of facts, tells it how they were chosen, and tells it to be honest when the user asked for something the database can't check, e.g. *"I can't search by studio, but here are some great picks"* for Disney movies.
- **Answers are checked against the data.** In testing, the 3B model sometimes swapped the database's movies for ones it remembered (asked for Tom Hanks comedies, it listed Tom Hanks films the database never returned). Every recommended movie must now appear in the answer, or the plain data-based answer is used. Prompts reduce this kind of error; the code check catches it.
- **Always an answer.** If Ollama is down or times out, the agent still replies with the facts from the database, so `/chat` never fails just because the LLM is unavailable.

### Design decisions

- **TMDB 5000 over MovieLens:** MovieLens has no cast, director or plot overview, which the brief asks for.
- **SQLite with five tables:** `movies` (including the director), `genres`, `movie_genres`, `ratings` and `movie_cast` (top 5 billed actors). TMDB only provides one average rating per movie, so `ratings` has one row per movie; it is kept as its own table so per-user ratings (e.g. from MovieLens) could be added without changing `movies`.
- **Interfaces for the database and the LLM:** the agent depends on `MovieRepository` and `LLMClient`, not on SQLite or Ollama directly, and receives them through its constructor. The tests swap in simple in-memory fakes, and either could be replaced (e.g. Postgres, a hosted model) without touching the agent.
- **The `openai` library pointed at Ollama:** Ollama accepts the same request format as OpenAI's API, so the well-known `openai` client talks to the local, open-source llama3.2.
- **Recommendations need at least 50 votes:** without a minimum, movies with a single 10/10 vote top every list.
- **Plain `def` endpoints:** the database and LLM calls block, so FastAPI runs each request in a thread pool and a slow LLM reply doesn't hold up other requests.
- **Short answers:** one line per movie. The full details are already in the response's `movies` list, and shorter answers are faster and leave less room for the model to add things.

---

## Project structure

```
app/
  database.py     SQLite schema and connection
  ingest.py       Loads the TMDB CSVs into SQLite (python -m app.ingest)
  models.py       The Movie object used throughout the app
  repository.py   MovieRepository interface + SQLite implementation (lookups and search)
  parser.py       Rule-based understanding: intent, genre, year, title, how many movies
  llm.py          LLMClient interface + Ollama implementation
  agent.py        MovieAgent: understand → retrieve → respond, with validation and fallbacks
  schemas.py      Request and response models (validation and the /docs page)
  main.py         FastAPI app: endpoints, logging and configuration
tests/
  fakes.py        In-memory stand-ins for the database and the LLM
  test_*.py       One test file per module
data/             The dataset CSVs and movies.db go here (not committed)
```

---

## Testing

```bash
pytest                                       # 91 tests, under a second
pytest --cov=app --cov-report=term-missing   # with coverage (98%)
```

The tests need neither Ollama nor the dataset: they build small databases in temporary folders and use a fake LLM. They cover each module on its own and the API end to end, including:

- both examples from the brief ("recommend action movies from 2020", "tell me about Inception");
- the LLM being down, returning invalid JSON, inventing a year or genre, or leaving movies out of its answer;
- invalid requests, unknown movies and a missing database.

---

## Limitations and what's incomplete

- **The data ends in 2017.** Both datasets named in the brief stop around 2017–2018. Requests for later years are explained and answered with the best matches from any year.
- **Movies only:** no TV shows.
- **Searches only by title words, genre and year.** There is no search by actor, director or studio (studios aren't stored), so *"Tom Hanks comedies"* returns top comedies, and the answer says how they were chosen.
- **"Tell me about X" needs the exact title** (case doesn't matter). Misspellings and partial titles aren't matched in that case.
- **The parser understands common English phrasings.** Anything else depends on the LLM fallback, which is slower and less predictable. Decades (*"90s movies"*) aren't supported.
- **The small model isn't perfectly reliable.** It occasionally adds true facts from its own knowledge, and when it leaves a recommended movie out, the plain list is used instead of a conversational answer.
- **Speed:** on a laptop CPU, a single-movie answer takes about 5 seconds and a list of five about 20 seconds (half reading the prompt, half writing the answer).
- **No conversation memory:** each message is answered on its own, so follow-ups like *"who directed it?"* don't work.
- **Multiple directors are stored as one comma-separated string**, which is ambiguous for names like "George Tillman, Jr.".
- **No authentication or rate limiting** on the API.

---

## What I'd do next

- **A `GET /movies` search endpoint** (`?title=matrix&genre=Action&year=1999`), so clients can browse and find ids without the chat. The repository already supports these filters.
- **Search by actor and director:** the cast is already stored; add studios from the dataset's `production_companies` column.
- **Fuzzy title matching** for misspellings and partial titles.
- **Semantic search with embeddings:** embed each movie's overview so requests like *"movies like Inception"* or *"something with spaceships"* match on meaning, not just genre and title words.
- **Conversation memory**, so follow-up questions refer back to the previous answer.
- **Faster responses:** stream the answer as it is written, and run the model on a GPU (about 1–2 seconds rather than 20).
- **A larger model** for more reliable instruction-following, keeping the code checks.
- **Current movies:** add an importer for the TMDB API. Only the ingestion step depends on the data source.
- **A `directors` table** instead of comma-separated names.
- **Docker Compose** to start the API and Ollama with one command.
