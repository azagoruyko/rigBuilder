import os
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from ..core.llmProfiles import DEFAULT_LLM_LANGUAGE, loadLlmProfiles
from ..core.logger import logger


class AiError(RuntimeError):
    """A configuration or request error suitable for displaying in the UI."""


@dataclass(frozen=True)
class Connection:
    """OpenAI-compatible connection settings captured for a single AI job."""

    baseUrl: str
    model: str
    keyEnv: str

    @classmethod
    def fromProfile(cls, profile: dict):
        """Read the connection fields from a saved or edited profile."""
        return cls(profile.get("baseUrl", "").strip(), profile.get("model", "").strip(),
                   profile.get("keyEnv", "").strip())

    def complete(self, prompt: str, text: str, *, timeout: float = 120) -> str:
        """Send a text request and return the provider's final response."""
        if not self.baseUrl or not self.model:
            raise AiError("Enter a Base URL and Model ID in the LLM profile.")

        try:
            url = urlsplit(self.baseUrl)
        except ValueError:
            raise AiError("Enter a valid Base URL in the LLM profile.") from None

        if url.scheme not in ("http", "https") or not url.hostname or url.username or url.query or url.fragment:
            raise AiError("Use a Base URL such as https://openrouter.ai/api/v1.")

        headers = {}
        if self.keyEnv:
            key = os.environ.get(self.keyEnv, "").strip()
            if not key:
                raise AiError(f"Set the {self.keyEnv} environment variable and restart Rig Builder.")

            headers["Authorization"] = f"Bearer {key}"

        endpoint = self.baseUrl.rstrip("/")
        if not endpoint.endswith("/chat/completions"):
            endpoint += "/chat/completions"

        try:
            response = httpx.post(
                endpoint,
                headers=headers,
                json={"model": self.model, "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": text},
                ]},
                timeout=timeout,
            )
        except httpx.TimeoutException:
            raise AiError("The AI provider timed out. Try again or choose a faster model.") from None
        except (httpx.RequestError, httpx.InvalidURL):
            raise AiError("Could not reach the AI provider. Check the Base URL and connection.") from None

        if response.status_code in (401, 403):
            raise AiError(f"Access denied (HTTP {response.status_code}). Check the API key and model access.")

        if response.status_code == 402:
            raise AiError("The AI provider requires payment (HTTP 402). Check the account balance.")

        if response.status_code == 429:
            raise AiError("Provider rate limit or quota reached (HTTP 429). Wait or check your account limits.")

        if not response.is_success:
            try:
                errorCode = response.json().get("error", {}).get("code")
            except (ValueError, AttributeError):
                errorCode = None

            if response.status_code == 413 or errorCode == "context_length_exceeded":
                raise AiError("The request is too large for this provider or model. Select a smaller diff or a model with a larger context.")

            hint = "Check the Base URL and Model ID." if 400 <= response.status_code < 500 else "Try again later."
            raise AiError(f"AI request failed (HTTP {response.status_code}). {hint}")

        try:
            answer = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise AiError("The provider did not return a Chat Completions response. Check the Base URL and model.") from None

        if not isinstance(answer, str) or not answer.strip():
            raise AiError("The model returned no text. Try another model or check the provider's limits.")

        return answer.strip()

    def test(self) -> str:
        """Check that this model can answer a short prompt."""
        self.complete("Reply with OK.", "Connection test.", timeout=30)
        return "Connection successful."


def completionForProfile(name: str) -> Callable[[str, str], str]:
    """Capture a profile for a job and report setup errors when the job runs."""
    setupError = "Select a profile in Workspace Manager > Active LLM Profile."
    try:
        profile = loadLlmProfiles().get(name) if isinstance(name, str) and name else None
    except (OSError, ValueError):
        profile = None
        setupError = "Could not read the shared LLM profiles."

    connection = Connection.fromProfile(profile) if profile is not None else None
    language = (profile or {}).get("language", "").strip() or DEFAULT_LLM_LANGUAGE

    def complete(prompt: str, text: str) -> str:
        """Send a request using the captured connection and language."""
        if connection is None:
            raise AiError(setupError)

        return connection.complete(f"{prompt}\n\nWrite the response in {language}. Preserve code identifiers.", text)

    return complete


def errorMessage(error: Exception) -> str:
    """Return a message safe to show in the UI for an AI request failure."""
    if isinstance(error, AiError):
        return str(error)

    logger.error(f"Unexpected AI request error ({type(error).__name__}).")
    return "The AI request could not be completed."
