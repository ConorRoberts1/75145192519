import pytest

from app.agent import HELP_MESSAGE, MovieAgent
from app.parser import Intent
from tests.fakes import FakeLLMClient, FakeMovieRepository, make_movie

MOVIES = [
    make_movie(1, "Inception", 2010, ("Action", "Science Fiction"), rating=8.1),
    make_movie(2, "Mad Max: Fury Road", 2015, ("Action",), rating=7.2),
    make_movie(3, "The Martian", 2015, ("Science Fiction",), rating=7.6),
    make_movie(4, "Inside Out", 2015, ("Animation", "Comedy"), rating=8.0),
    make_movie(5, "Star Wars", 1977, ("Adventure", "Science Fiction"), rating=8.1),
]


@pytest.fixture
def repository() -> FakeMovieRepository:
    return FakeMovieRepository(MOVIES)


def titles(reply) -> list[str]:
    return [movie.title for movie in reply.movies]


# --- Questions about one movie ----------------------------------------------


def test_movie_info_answers_from_database_facts(repository):
    llm = FakeLLMClient("Inception is a 2010 film.")

    reply = MovieAgent(repository, llm).ask("tell me about Inception")

    assert reply.intent == Intent.MOVIE_INFO
    assert titles(reply) == ["Inception"]
    assert reply.answer == "Inception is a 2010 film."
    system_prompt, user_message = llm.calls[0]
    assert "Director of Inception" in system_prompt  # the LLM is given the database facts
    assert user_message == "tell me about Inception"


def test_unknown_title_says_so_without_calling_llm(repository):
    llm = FakeLLMClient()

    reply = MovieAgent(repository, llm).ask("tell me about Breaking Bad")

    assert reply.movies == ()
    assert "couldn't find a movie called \"Breaking Bad\"" in reply.answer
    assert llm.calls == []


def test_bare_title_is_treated_as_movie_info(repository):
    llm = FakeLLMClient()

    reply = MovieAgent(repository, llm).ask("Star Wars")

    assert reply.intent == Intent.MOVIE_INFO
    assert titles(reply) == ["Star Wars"]
    assert len(llm.calls) == 1  # only the answer: no LLM parsing was needed


def test_bare_title_containing_a_year_is_not_read_as_that_year():
    odyssey = make_movie(6, "2001: A Space Odyssey", 1968, ("Science Fiction",))
    shrek = make_movie(7, "Shrek", 2001, ("Comedy",))
    repository = FakeMovieRepository([odyssey, shrek])

    reply = MovieAgent(repository, FakeLLMClient()).ask("2001: A Space Odyssey")

    assert reply.intent == Intent.MOVIE_INFO
    assert titles(reply) == ["2001: A Space Odyssey"]


# --- Recommendations ----------------------------------------------------------


def test_recommend_passes_every_matching_movie_to_llm(repository):
    llm = FakeLLMClient()

    reply = MovieAgent(repository, llm).ask("recommend movies from 2015")

    assert reply.intent == Intent.RECOMMEND
    assert titles(reply) == ["Inside Out", "The Martian", "Mad Max: Fury Road"]
    system_prompt, _ = llm.calls[0]
    assert all(title in system_prompt for title in titles(reply))


def test_recommend_for_year_after_dataset_explains_and_suggests_any_year(repository):
    llm = FakeLLMClient("Try Inception and Mad Max: Fury Road.")

    reply = MovieAgent(repository, llm).ask("recommend action movies from 2020")

    assert reply.intent == Intent.RECOMMEND
    assert titles(reply) == ["Inception", "Mad Max: Fury Road"]
    assert reply.answer.startswith("I couldn't find any action movies from 2020")
    assert "2017" in reply.answer
    assert reply.answer.endswith("Try Inception and Mad Max: Fury Road.")
    _, user_message = llm.calls[0]
    assert "2020" not in user_message  # the LLM is asked a question it can answer


def test_recommend_for_year_before_dataset_does_not_blame_the_end_date(repository):
    reply = MovieAgent(repository, FakeLLMClient(fail=True)).ask("recommend action movies from 1915")

    assert reply.answer.startswith("I couldn't find any action movies from 1915 in my data.")
    assert "2017" not in reply.answer
    assert titles(reply) == ["Inception", "Mad Max: Fury Road"]


def test_recommend_tells_llm_how_the_movies_were_chosen(repository):
    llm = FakeLLMClient()

    MovieAgent(repository, llm).ask("recommend action movies from 2015")

    system_prompt, _ = llm.calls[0]
    assert "genre (Action) and release year (2015)" in system_prompt


def test_recommend_answer_missing_a_movie_is_replaced_with_plain_answer(repository):
    # The model kept one of our movies but swapped the other for one it remembered.
    llm = FakeLLMClient("Watch Inception and Big.")

    reply = MovieAgent(repository, llm).ask("recommend action movies")

    assert reply.answer.startswith("Here are the best-rated movies by genre (Action):")
    assert "2. Mad Max: Fury Road (2015), rated 7.2/10" in reply.answer
    assert "Big" not in reply.answer
    assert "Overview of" not in reply.answer  # the plain list stays short


def test_recommend_one_movie_when_user_asks_for_one(repository):
    llm = FakeLLMClient("Inception is the one to watch.")

    reply = MovieAgent(repository, llm).ask("recommend the best action movie")

    assert titles(reply) == ["Inception"]
    system_prompt, _ = llm.calls[0]
    assert "recommend that one movie in one or two short sentences" in system_prompt
    assert "numbered list" not in system_prompt


def test_plain_answer_for_one_movie_when_llm_is_down(repository):
    reply = MovieAgent(repository, FakeLLMClient(fail=True)).ask("recommend the best action movie")

    assert reply.answer == "Here's the best-rated movie by genre (Action):\n1. Inception (2010), rated 8.1/10"


def test_recommend_the_number_of_movies_asked_for(repository):
    llm = FakeLLMClient()

    reply = MovieAgent(repository, llm).ask("recommend 2 science fiction movies")

    assert titles(reply) == ["Inception", "Star Wars"]
    system_prompt, _ = llm.calls[0]
    assert "numbered list with exactly 2 items" in system_prompt


def test_recommend_with_no_matches_at_all(repository):
    reply = MovieAgent(repository, FakeLLMClient()).ask("recommend western movies")

    assert reply.movies == ()
    assert "couldn't find any movies" in reply.answer


# --- When the LLM is unavailable ------------------------------------------------


def test_llm_failure_falls_back_to_plain_answer_with_the_facts(repository):
    reply = MovieAgent(repository, FakeLLMClient(fail=True)).ask("tell me about Inception")

    assert reply.intent == Intent.MOVIE_INFO
    assert "Inception (2010)" in reply.answer
    assert "Director of Inception" in reply.answer


# --- Messages the rules cannot understand -----------------------------------------


def test_llm_understands_message_the_rules_cannot(repository):
    llm = FakeLLMClient('{"intent": "recommend", "title": null, "genre": "Comedy", "year": null}', "Enjoy Inside Out!")

    reply = MovieAgent(repository, llm).ask("something to make me laugh")

    assert reply.intent == Intent.RECOMMEND
    assert titles(reply) == ["Inside Out"]
    assert reply.answer == "Enjoy Inside Out!"


def test_vague_recommendation_asks_llm_for_title_words(repository):
    # The rules see "recommend" but no genre or year, so the LLM is asked for more detail.
    llm = FakeLLMClient('{"intent": "recommend", "title": "star wars", "genre": null, "year": null}', "Star Wars!")

    reply = MovieAgent(repository, llm).ask("recommend me the highest rated star wars film")

    assert titles(reply) == ["Star Wars"]
    answer_prompt, _ = llm.calls[1]
    assert 'title containing "star wars"' in answer_prompt


def test_llm_title_words_are_ignored_unless_the_user_typed_them(repository):
    llm = FakeLLMClient('{"intent": "recommend", "title": "Inception", "genre": null, "year": null}')

    reply = MovieAgent(repository, llm).ask("recommend something good")

    assert len(reply.movies) == 5  # no title filter applied


def test_llm_full_title_is_cut_down_to_the_words_the_user_typed(repository):
    llm = FakeLLMClient('{"intent": "recommend", "title": "Star Wars: A New Hope", "genre": null, "year": null}', "Star Wars!")

    reply = MovieAgent(repository, llm).ask("recommend the highest rated star wars film")

    assert titles(reply) == ["Star Wars"]


def test_vague_recommendation_still_works_when_llm_cannot_help(repository):
    llm = FakeLLMClient("not json")

    reply = MovieAgent(repository, llm).ask("what should i watch tonight")

    assert reply.intent == Intent.RECOMMEND
    assert len(reply.movies) == 5  # best-rated movies overall


def test_llm_year_is_ignored_unless_the_user_typed_it(repository):
    llm = FakeLLMClient('{"intent": "recommend", "title": null, "genre": "Science Fiction", "year": 1977}')

    reply = MovieAgent(repository, llm).ask("I want something with spaceships")

    assert titles(reply) == ["Inception", "Star Wars", "The Martian"]  # all years, not just 1977


def test_llm_genre_outside_the_known_list_is_ignored(repository):
    llm = FakeLLMClient('{"intent": "recommend", "title": null, "genre": "Spaceship Movies", "year": null}')

    reply = MovieAgent(repository, llm).ask("I want something with spaceships")

    assert reply.intent == Intent.RECOMMEND
    assert len(reply.movies) == 5  # no genre filter applied


@pytest.mark.parametrize(
    "llm_reply",
    [
        '{"intent": "unknown", "title": null, "genre": null, "year": null}',  # not about movies
        "Sorry, I can only talk about movies.",  # not JSON at all
        '["recommend"]',  # JSON, but not an object
        '{"intent": "movie_info", "title": null}',  # movie_info without a title
    ],
)
def test_off_topic_or_unusable_llm_reply_gives_help_message(repository, llm_reply):
    reply = MovieAgent(repository, FakeLLMClient(llm_reply)).ask("what's the weather like?")

    assert reply.intent == Intent.UNKNOWN
    assert reply.answer == HELP_MESSAGE


def test_llm_json_wrapped_in_extra_text_is_still_read(repository):
    llm = FakeLLMClient('Sure! ```json\n{"intent": "movie_info", "title": "Inception"}\n```', "Answer.")

    reply = MovieAgent(repository, llm).ask("that dream heist film")

    assert titles(reply) == ["Inception"]


def test_llm_failure_while_understanding_gives_help_message(repository):
    reply = MovieAgent(repository, FakeLLMClient(fail=True)).ask("what's the weather like?")

    assert reply.answer == HELP_MESSAGE


def test_empty_message_gives_help_without_calling_llm(repository):
    llm = FakeLLMClient()

    reply = MovieAgent(repository, llm).ask("   ")

    assert reply.answer == HELP_MESSAGE
    assert llm.calls == []
