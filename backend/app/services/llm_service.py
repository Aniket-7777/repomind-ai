import logging

from google import genai
from google.genai import errors, types
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_retryable_gemini_error(exc: Exception) -> bool:
    """Return True for temporary Gemini API errors."""

    return isinstance(exc, (errors.ServerError, errors.ClientError)) and getattr(
        exc, "code", None
    ) in {429, 500, 503, 504}


class LLMService:
    """Generate repository-grounded answers using Google's Gemini API."""

    def __init__(self):
        self.model = settings.GEMINI_MODEL
        self.client = None

    def _get_client(self):
        """Initialize the Gemini client lazily."""

        if not settings.GEMINI_API_KEY:
            raise RuntimeError("Gemini API key is not configured.")

        if self.client is None:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)

        return self.client

    @retry(
        retry=retry_if_exception(is_retryable_gemini_error),
        stop=stop_after_attempt(4),
        wait=wait_random_exponential(
            multiplier=2,
            max=30,
        ),
        reraise=True,
        before_sleep=lambda retry_state: logger.warning(
            "Gemini request failed. Retrying attempt %s/4 after %.2f seconds. Error: %s",
            retry_state.attempt_number,
            retry_state.next_action.sleep,
            retry_state.outcome.exception(),
        ),
    )
    def generate_answer(self, question: str, context: str) -> str:
        """Generate an answer using only retrieved repository context."""

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not context or not context.strip():
            raise ValueError("Code context cannot be empty.")

        prompt = f"""
You are RepoMind AI, an expert software engineering assistant.

Your task is to answer questions about a GitHub repository using
ONLY the supplied repository code context.

STRICT RULES:

1. Base technical claims only on the supplied code.
2. Never invent functions, files, classes, or implementations.
3. Cite supporting sources using their exact IDs, such as [S1].
4. If the context does not contain enough evidence, clearly say so.
5. Explain the relevant implementation step by step when useful.
6. Distinguish directly observed code from reasonable inference.
7. Do not claim that you executed code or tested functionality.
8. Keep answers clear, technically accurate, and structured.
9. Mention relevant file paths and line numbers whenever available.
10. Do not cite source IDs that are not present in the supplied context.

REPOSITORY CODE CONTEXT:

{context}

USER QUESTION:

{question}

Provide a clear, technically accurate answer with source citations.
"""

        client = self._get_client()

        try:
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    max_output_tokens=2048,
                ),
            )

        except Exception:
            logger.exception(
                "Gemini generation failed using model %s",
                self.model,
            )
            raise

        answer = response.text

        if not answer or not answer.strip():
            raise RuntimeError("Gemini returned an empty response.")

        return answer.strip()


llm_service = LLMService()
