"""Text generation with a language model.

LLMClient is the interface the rest of the application depends on.
OllamaClient implements it with an open-source model served locally by Ollama,
using the openai library (Ollama accepts the same request format).
"""

import logging
from abc import ABC, abstractmethod

from openai import OpenAI, OpenAIError

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "http://localhost:11434/v1"
DEFAULT_MODEL = "llama3.2"


class LLMError(Exception):
    """Raised when the language model cannot produce a response."""


class LLMClient(ABC):
    @abstractmethod
    def generate(self, system: str, user: str) -> str:
        """Return the model's reply to the user message, following the system instructions.

        Raises LLMError if no reply can be produced.
        """


class OllamaClient(LLMClient):
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        timeout: float = 60.0,
        client: OpenAI | None = None,
    ) -> None:
        # Ollama ignores the API key, but the openai library requires one.
        # max_retries=0: if the model is down, fail fast and let the caller fall back.
        self._client = client or OpenAI(base_url=base_url, api_key="ollama", timeout=timeout, max_retries=0)
        self._model = model

    def generate(self, system: str, user: str) -> str:
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0.3,  # low: stick closely to the facts it is given
            )
        except OpenAIError as error:
            logger.error("LLM request failed: %s", error)
            raise LLMError(f"LLM request failed: {error}") from error

        if not response.choices:
            raise LLMError("LLM returned no choices")
        content = response.choices[0].message.content
        if not content or not content.strip():
            raise LLMError("LLM returned an empty response")
        return content.strip()
