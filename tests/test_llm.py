from unittest.mock import Mock

import pytest
from openai import OpenAIError

from app.llm import LLMError, OllamaClient


def _openai_returning(content: str | None) -> Mock:
    """A stand-in for the openai client whose chat call returns the given text."""
    openai_client = Mock()
    openai_client.chat.completions.create.return_value = Mock(choices=[Mock(message=Mock(content=content))])
    return openai_client


def test_generate_returns_the_model_reply():
    llm = OllamaClient(client=_openai_returning("  Try Blade Runner.  "))

    assert llm.generate("Be helpful.", "Recommend a sci-fi movie.") == "Try Blade Runner."


def test_generate_sends_system_and_user_messages():
    openai_client = _openai_returning("ok")

    OllamaClient(model="llama3.2", client=openai_client).generate("Be helpful.", "Hi")

    call = openai_client.chat.completions.create.call_args
    assert call.kwargs["model"] == "llama3.2"
    assert call.kwargs["messages"] == [
        {"role": "system", "content": "Be helpful."},
        {"role": "user", "content": "Hi"},
    ]


def test_generate_raises_llm_error_when_request_fails():
    openai_client = Mock()
    openai_client.chat.completions.create.side_effect = OpenAIError("Connection error.")

    with pytest.raises(LLMError, match="Connection error"):
        OllamaClient(client=openai_client).generate("Be helpful.", "Hi")


def test_generate_raises_llm_error_when_reply_has_no_choices():
    openai_client = Mock()
    openai_client.chat.completions.create.return_value = Mock(choices=[])

    with pytest.raises(LLMError, match="no choices"):
        OllamaClient(client=openai_client).generate("Be helpful.", "Hi")


@pytest.mark.parametrize("content", [None, "", "   "])
def test_generate_raises_llm_error_on_empty_reply(content):
    with pytest.raises(LLMError, match="empty"):
        OllamaClient(client=_openai_returning(content)).generate("Be helpful.", "Hi")
